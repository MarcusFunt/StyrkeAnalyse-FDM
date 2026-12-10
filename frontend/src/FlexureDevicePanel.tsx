import { useEffect, useRef, useState } from "react";
import "./flexure-device.css";
import {
  CALIBRATION_SAMPLES, COUNTS_PER_REVOLUTION, MAX_CAPTURE_SAMPLES, MAX_MOVE_DURATION_MS,
  GRAVITY_M_S2, MAX_MOVE_STEPS, MAX_STEP_RATE_SPS, STORAGE_KEY, captureCsv, currentKg, emptyCalibration,
  finiteNumber, isObject, parseSample, readConfig,
  type CaptureContext, type CaptureWaiter, type CapturedSample, type Channel,
  type ChannelCalibration, type DeviceSample, type DeviceConfig, type PortLike,
  type Props, type SerialNavigator,
} from "./flexureDeviceModel";

export default function FlexureDevicePanel({ download }: Props) {
  const [config, setConfig] = useState<DeviceConfig>(readConfig);
  const [connection, setConnection] = useState("Disconnected");
  const [connected, setConnected] = useState(false);
  const [firmware, setFirmware] = useState("");
  const [latest, setLatest] = useState<DeviceSample | null>(null);
  const [driverArmed, setDriverArmed] = useState(false);
  const [moving, setMoving] = useState(false);
  const [supervised, setSupervised] = useState(false);
  const [captureBusy, setCaptureBusy] = useState(false);
  const [captureMessage, setCaptureMessage] = useState("");
  const [captureActive, setCaptureActive] = useState(false);
  const [capturedCount, setCapturedCount] = useState(0);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const portRef = useRef<PortLike | null>(null);
  const readerRef = useRef<ReadableStreamDefaultReader<Uint8Array> | null>(null);
  const readerTaskRef = useRef<Promise<void> | null>(null);
  const writeQueueRef = useRef<Promise<void>>(Promise.resolve());
  const helloSeenRef = useRef(false);
  const waitersRef = useRef<CaptureWaiter[]>([]);
  const recordingRef = useRef(false);
  const capturedRowsRef = useRef<CapturedSample[]>([]);
  const rawLinesRef = useRef<string[]>([]);
  const captureContextRef = useRef<CaptureContext | null>(null);
  const latestRef = useRef<DeviceSample | null>(null);

  const serialApi = (typeof navigator !== "undefined" ? (navigator as SerialNavigator).serial : undefined);
  const secure = typeof window !== "undefined" && window.isSecureContext;

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(config)); }
    catch { /* The live controls continue to work for this tab if storage is unavailable. */ }
  }, [config]);

  useEffect(() => {
    return () => {
      const port = portRef.current;
      const reader = readerRef.current;
      const readerTask = readerTaskRef.current;
      portRef.current = null;
      readerRef.current = null;
      readerTaskRef.current = null;
      recordingRef.current = false;
      rejectPendingCaptures("The USB device panel was closed during calibration.");
      if (!port) return;
      void (async () => {
        try {
          await writeQueueRef.current;
          if (port.writable) {
            const writer = port.writable.getWriter();
            await writer.write(new TextEncoder().encode('{"cmd":"stop"}\n'));
            writer.releaseLock();
          }
        } catch { /* Best effort: jog moves are finite and firmware-capped. */ }
        try { await reader?.cancel(); } catch { /* Port may already be closed. */ }
        try { await readerTask; } catch { /* Reader loop already ended. */ }
        try { await port.setSignals({ dataTerminalReady: false }); } catch { /* Already disconnected. */ }
        try { await port.close(); } catch { /* Port may already be closed. */ }
      })();
    };
  }, []);

  function updateConfig(patch: Partial<DeviceConfig>) {
    setConfig((current) => ({ ...current, ...patch }));
  }

  function rejectPendingCaptures(reason: string) {
    for (const waiter of waitersRef.current.splice(0)) {
      window.clearTimeout(waiter.timer);
      waiter.reject(new Error(reason));
    }
  }

  const sessionZeroRef = useRef<Record<Channel, number | null>>({ left: null, right: null });
  const [sessionZero, setSessionZero] = useState<Record<Channel, number | null>>({ left: null, right: null });
  sessionZeroRef.current = sessionZero;

  function handleLine(line: string) {
    const clean = line.trim();
    if (!clean) return;
    if (recordingRef.current) {
      if (rawLinesRef.current.length < MAX_CAPTURE_SAMPLES * 2) rawLinesRef.current.push(clean);
      else {
        recordingRef.current = false;
        setCaptureActive(false);
        setCaptureMessage("Capture reached its in-memory limit and was stopped. Download the saved portion now.");
      }
    }
    let value: unknown;
    try { value = JSON.parse(clean); }
    catch { return; }
    if (!isObject(value)) return;
    if (value.type === "hello") {
      if (value.protocol !== "fdm-loadrig" || value.protocol_version !== 1) {
        setError("The connected device speaks an unsupported protocol version.");
        return;
      }
      if (!helloSeenRef.current) {
        helloSeenRef.current = true;
        setFirmware(typeof value.firmware_version === "string" ? value.firmware_version : "unknown");
        setConnection("Connected");
        setMessage("Black Pill is connected. Sensor values are raw until calibrated.");
      }
      return;
    }
    if (value.type === "ack" || value.type === "sample") {
      if (typeof value.driver_armed === "boolean") setDriverArmed(value.driver_armed);
      if (typeof value.moving === "boolean") setMoving(value.moving);
    }
    if (value.type !== "sample") {
      if (value.type === "error") setError(typeof value.message === "string" ? value.message : "Device reported an error.");
      if (value.type === "event" && value.event === "button_stop") setMessage("PB12 stopped the step pulses; the driver remains enabled.");
      return;
    }

    const sample = parseSample(value);
    if (!sample) return;
    latestRef.current = sample;
    setLatest(sample);
    if (recordingRef.current) {
      if (capturedRowsRef.current.length >= MAX_CAPTURE_SAMPLES) {
        recordingRef.current = false;
        setCaptureActive(false);
        setCaptureMessage("Capture reached 50,000 samples and was stopped. Download the saved portion now.");
      } else {
        capturedRowsRef.current.push({ sample, rawLine: clean });
        setCapturedCount(capturedRowsRef.current.length);
      }
    }

    for (let index = waitersRef.current.length - 1; index >= 0; index -= 1) {
      const waiter = waitersRef.current[index];
      const fresh = waiter.channel === "left" ? sample.left_new : sample.right_new;
      if (!fresh) continue;
      waiter.total += waiter.channel === "left" ? sample.left_raw : sample.right_raw;
      waiter.remaining -= 1;
      if (waiter.remaining === 0) {
        window.clearTimeout(waiter.timer);
        waitersRef.current.splice(index, 1);
        waiter.resolve(waiter.total / CALIBRATION_SAMPLES);
      }
    }
  }

  async function connect() {
    setError("");
    setMessage("");
    if (!secure) {
      setError("USB serial requires a secure page. Open this GUI on the USB-connected PC through localhost or HTTPS.");
      return;
    }
    if (!serialApi) {
      setError("Web Serial is unavailable here. Use desktop Chrome or Edge on the computer connected to the Black Pill.");
      return;
    }
    setConnection("Choose the Black Pill USB serial port…");
    let openedPort: PortLike | null = null;
    try {
      const port = await serialApi.requestPort();
      await port.open({ baudRate: 115200 });
      openedPort = port;
      await port.setSignals({ dataTerminalReady: true });
      if (!port.readable) throw new Error("USB serial opened without a readable stream.");
      portRef.current = port;
      setConnected(true);
      setFirmware("");
      helloSeenRef.current = false;
      setLatest(null);
      latestRef.current = null;
      setDriverArmed(false);
      setMoving(false);
      setSessionZero({ left: null, right: null });
      setConnection("Connected; waiting for firmware…");
      const reader = port.readable.getReader();
      readerRef.current = reader;
      const readerTask = (async () => {
        const decoder = new TextDecoder();
        let buffer = "";
        try {
          while (portRef.current === port) {
            const result = await reader.read();
            if (result.done) {
              buffer += decoder.decode();
              if (buffer.trim()) handleLine(buffer);
              break;
            }
            buffer += decoder.decode(result.value, { stream: true });
            let newline = buffer.indexOf("\n");
            while (newline >= 0) {
              handleLine(buffer.slice(0, newline));
              buffer = buffer.slice(newline + 1);
              newline = buffer.indexOf("\n");
            }
            if (buffer.length > 4096) buffer = "";
          }
        } catch (cause) {
          if (portRef.current === port) setError(cause instanceof Error ? `USB stream stopped: ${cause.message}` : "USB stream stopped.");
        } finally {
          try { reader.releaseLock(); } catch { /* The reader can already be released. */ }
          if (readerRef.current === reader) readerRef.current = null;
          if (portRef.current === port) {
            portRef.current = null;
            setConnected(false);
            setConnection("Disconnected");
            rejectPendingCaptures("The USB connection ended during calibration.");
            recordingRef.current = false;
            setCaptureActive(false);
            setDriverArmed(false);
            setMoving(false);
            try { await port.close(); } catch { /* Already closed by the host. */ }
          }
        }
      })();
      readerTaskRef.current = readerTask;
    } catch (cause) {
      if (openedPort && portRef.current === openedPort) {
        portRef.current = null;
        readerRef.current = null;
        readerTaskRef.current = null;
      }
      if (openedPort) {
        try { await openedPort.close(); } catch { /* Port may not have opened fully. */ }
      }
      setConnected(false);
      setConnection("Disconnected");
      setError(cause instanceof Error ? cause.message : "Could not open the selected USB serial port.");
    }
  }

  async function sendCommand(command: Record<string, string | number>) {
    const port = portRef.current;
    if (!port?.writable) throw new Error("The USB serial port is not connected.");
    const operation = writeQueueRef.current.then(async () => {
      if (portRef.current !== port || !port.writable) throw new Error("The USB serial port is not connected.");
      const writer = port.writable.getWriter();
      try {
        await writer.write(new TextEncoder().encode(JSON.stringify(command) + "\n"));
      } finally { writer.releaseLock(); }
    });
    writeQueueRef.current = operation.catch(() => undefined);
    return operation;
  }

  async function disconnect() {
    const port = portRef.current;
    const reader = readerRef.current;
    const readerTask = readerTaskRef.current;
    if (!port) return;
    setError("");
    try { await sendCommand({ cmd: "stop" }); } catch { /* Continue with close if the device has gone away. */ }
    portRef.current = null;
    readerRef.current = null;
    readerTaskRef.current = null;
    setConnected(false);
    setConnection("Disconnected");
    setDriverArmed(false);
    setMoving(false);
    recordingRef.current = false;
    setCaptureActive(false);
    rejectPendingCaptures("The USB device was disconnected during calibration.");
    try { await reader?.cancel(); } catch { /* Already ended. */ }
    try { await readerTask; } catch { /* Reader loop already ended. */ }
    try { await port.setSignals({ dataTerminalReady: false }); } catch { /* Already closed or disconnected. */ }
    try { await port.close(); } catch { /* Host already closed it. */ }
  }

  function requestAverage(channel: Channel): Promise<number> {
    if (!portRef.current) return Promise.reject(new Error("Connect to the Black Pill first."));
    return new Promise((resolve, reject) => {
      const waiter: CaptureWaiter = {
        channel, remaining: CALIBRATION_SAMPLES, total: 0, timer: 0, resolve, reject,
      };
      waiter.timer = window.setTimeout(() => {
        waitersRef.current = waitersRef.current.filter((item) => item !== waiter);
        reject(new Error(`Timed out waiting for ${channel} HX711 samples. Check its DOUT/SCK wiring and RATE setting.`));
      }, 15000);
      waitersRef.current.push(waiter);
    });
  }

  async function captureZero(channel: Channel) {
    setCaptureBusy(true);
    setError("");
    setCaptureMessage(`Collecting ${CALIBRATION_SAMPLES} fresh ${channel} readings with no reference load…`);
    try {
      const average = await requestAverage(channel);
      setConfig((current) => ({
        ...current,
        calibrations: {
          ...current.calibrations,
          [channel]: { ...emptyCalibration(), zeroRaw: average },
        },
      }));
      setSessionZero((current) => ({ ...current, [channel]: average }));
      setCaptureMessage(`${channel} calibration zero captured (${Math.round(average)} raw counts).`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not capture the zero reference.");
      setCaptureMessage("");
    } finally { setCaptureBusy(false); }
  }

  async function captureKnownLoad(channel: Channel) {
    const massKg = finiteNumber(config.referenceMassKg);
    const zeroRaw = config.calibrations[channel].zeroRaw;
    if (zeroRaw === null) {
      setError(`Capture the ${channel} zero reference first.`);
      return;
    }
    if (massKg === null || massKg <= 0) {
      setError("Enter a positive known reference mass in kilograms.");
      return;
    }
    setCaptureBusy(true);
    setError("");
    setCaptureMessage(`Collecting ${CALIBRATION_SAMPLES} ${channel} readings with the known mass on that cell only…`);
    try {
      const loadedRaw = await requestAverage(channel);
      const countsPerKg = (loadedRaw - zeroRaw) / massKg;
      if (!Number.isFinite(countsPerKg) || countsPerKg === 0) throw new Error("The reference produced no measurable change. Check load-cell wiring and reference placement.");
      const now = new Date();
      const calibration: ChannelCalibration = {
        zeroRaw, loadedRaw, referenceMassKg: massKg, countsPerKg,
        calibrationId: `draft-${now.getTime()}-${channel}`,
        createdAt: now.toISOString(),
      };
      setConfig((current) => ({ ...current, calibrations: { ...current.calibrations, [channel]: calibration } }));
      setSessionZero((current) => ({ ...current, [channel]: zeroRaw }));
      setCaptureMessage(`${channel} one-point calibration saved as a draft (${countsPerKg.toFixed(1)} counts/kg).`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not capture the known-mass reading.");
      setCaptureMessage("");
    } finally { setCaptureBusy(false); }
  }

  async function tareBoth() {
    setCaptureBusy(true);
    setError("");
    setCaptureMessage(`Capturing a live zero for both channels using ${CALIBRATION_SAMPLES} fresh readings each…`);
    try {
      const [left, right] = await Promise.all([requestAverage("left"), requestAverage("right")]);
      setSessionZero({ left, right });
      setCaptureMessage("Live tare captured. This is a session zero, not a calibration approval.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not tare both channels.");
      setCaptureMessage("");
    } finally { setCaptureBusy(false); }
  }

  async function jog(sign: 1 | -1) {
    const steps = Number(config.jogSteps);
    const rate = Number(config.jogRateSps);
    if (!Number.isInteger(steps) || steps < 1 || steps > MAX_MOVE_STEPS) {
      setError(`Jog steps must be an integer from 1 to ${MAX_MOVE_STEPS}.`);
      return;
    }
    if (!Number.isInteger(rate) || rate < 5 || rate > MAX_STEP_RATE_SPS) {
      setError(`Step rate must be an integer from 5 to ${MAX_STEP_RATE_SPS} steps/s.`);
      return;
    }
    if (steps * 1000 > rate * MAX_MOVE_DURATION_MS) {
      setError(`This jog would take longer than ${MAX_MOVE_DURATION_MS / 1000} seconds. Raise the rate or reduce the step count.`);
      return;
    }
    setError("");
    try { await sendCommand({ cmd: "move", steps: sign * steps, rate_sps: rate }); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not send the jog command."); }
  }

  async function command(name: string, body: Record<string, string | number> = { cmd: name }) {
    setError("");
    try { await sendCommand(body); }
    catch (cause) { setError(cause instanceof Error ? cause.message : `Could not send ${name}.`); }
  }

  function startCapture() {
    if (!latestRef.current) return;
    capturedRowsRef.current = [];
    rawLinesRef.current = [];
    const pitch = finiteNumber(config.screwPitchMmPerRev);
    captureContextRef.current = {
      calibrations: structuredClone(config.calibrations),
      zeroRaw: {
        left: sessionZeroRef.current.left ?? config.calibrations.left.zeroRaw,
        right: sessionZeroRef.current.right ?? config.calibrations.right.zeroRaw,
      },
      screwPitchMmPerRev: pitch !== null && pitch > 0 ? pitch : null,
      encoderSign: config.encoderSign,
    };
    recordingRef.current = true;
    setCapturedCount(0);
    setCaptureMessage("Raw USB frames and current settings are being recorded in this browser session.");
    setCaptureActive(true);
  }

  function stopCapture() {
    recordingRef.current = false;
    setCaptureActive(false);
    setCaptureMessage(`Capture stopped with ${capturedRowsRef.current.length.toLocaleString()} samples.`);
  }

  function downloadRawStream() {
    if (rawLinesRef.current.length === 0) return;
    download(`blackpill-usb-stream-${new Date().toISOString().replaceAll(":", "-")}.jsonl`, rawLinesRef.current.join("\n") + "\n", "application/x-ndjson");
  }

  function downloadCsv() {
    const context = captureContextRef.current;
    if (!context || capturedRowsRef.current.length === 0) return;
    download(`blackpill-capture-${new Date().toISOString().replaceAll(":", "-")}.csv`, captureCsv(capturedRowsRef.current, context), "text/csv");
  }

  function downloadProfile() {
    download("blackpill-device-profile.json", JSON.stringify({
      schema_version: 1,
      saved_at: new Date().toISOString(),
      status: "draft",
      ...config,
      session_zero_raw: sessionZeroRef.current,
    }, null, 2), "application/json");
  }

  const leftKg = currentKg(latest, "left", config.calibrations.left, sessionZero.left ?? config.calibrations.left.zeroRaw);
  const rightKg = currentKg(latest, "right", config.calibrations.right, sessionZero.right ?? config.calibrations.right.zeroRaw);
  const leftN = leftKg === null ? null : leftKg * GRAVITY_M_S2;
  const rightN = rightKg === null ? null : rightKg * GRAVITY_M_S2;
  const pitch = finiteNumber(config.screwPitchMmPerRev);
  const travelMm = latest?.position_valid && pitch !== null && pitch > 0
    ? latest.encoder_delta_counts * config.encoderSign * pitch / COUNTS_PER_REVOLUTION
    : null;
  const serialSupported = Boolean(serialApi);
  const deviceReady = connected && firmware !== "";

  return <section className="panel loadrig-panel" aria-labelledby="loadrig-heading">
    <div className="loadrig-heading">
      <div>
        <p className="loadrig-kicker">USB SENSOR + MOTION INTERFACE</p>
        <h2 id="loadrig-heading">Black Pill live device</h2>
        <p>Read both HX711 channels and the AS5600, capture a raw run, calibrate the force channels, and send bounded STEP/DIR jogs.</p>
      </div>
      <span className={connected ? "loadrig-status connected" : "loadrig-status"} role="status">{connection}</span>
    </div>

    {!secure && <p className="loadrig-warning">Web Serial needs a secure page. Open the GUI on the USB-connected computer through <code>localhost</code> or HTTPS.</p>}
    {secure && !serialSupported && <p className="loadrig-warning">This browser does not expose Web Serial. Use desktop Chrome or Edge on the computer connected to the Black Pill.</p>}
    {error && <p className="loadrig-error" role="alert">{error}</p>}
    {message && <p className="loadrig-note" role="status">{message}</p>}
    {captureMessage && <p className="loadrig-note" role="status">{captureMessage}</p>}

    <div className="loadrig-toolbar">
      {!connected
        ? <button className="button button-primary" type="button" disabled={!secure || !serialSupported} onClick={() => void connect()}>Connect USB device</button>
        : <button className="button button-secondary" type="button" onClick={() => void disconnect()}>Disconnect</button>}
      <span>{firmware ? `Firmware ${firmware} · protocol v1` : "Select the USB CDC port for the Black Pill."}</span>
      <button className="button button-secondary" type="button" disabled={captureBusy} onClick={downloadProfile}>Download device profile</button>
    </div>

    <div className="loadrig-readings" aria-live="polite">
      {(["left", "right"] as const).map((channel) => {
        const kg = channel === "left" ? leftKg : rightKg;
        const force = channel === "left" ? leftN : rightN;
        const raw = channel === "left" ? latest?.left_raw : latest?.right_raw;
        const age = channel === "left" ? latest?.left_age_ms : latest?.right_age_ms;
        const rawLabel = age === undefined || age >= 999999 ? "—" : Math.round(raw ?? 0).toLocaleString();
        const calibration = config.calibrations[channel];
        return <article className="loadrig-reading" key={channel}>
          <div><h3>{channel === "left" ? "Left support" : "Right support"}</h3><span>{calibration.countsPerKg === null ? "Raw only" : "Draft calibration"}</span></div>
          <strong>{kg === null ? "—" : kg.toFixed(3)} <small>kg-equivalent</small></strong>
          <p>{force === null ? "Force: not calibrated" : `Force: ${force.toFixed(2)} N`} · raw {rawLabel}</p>
          <small>Sample age: {age === undefined || age >= 999999 ? "—" : `${age} ms`}</small>
        </article>;
      })}
      <article className="loadrig-reading encoder">
        <div><h3>Screw encoder</h3><span>{latest?.position_valid ? "Relative position valid" : "Position not referenced"}</span></div>
        <strong>{travelMm === null ? "—" : travelMm.toFixed(3)} <small>mm travel estimate</small></strong>
        <p>Angle raw: {latest?.encoder_ok ? latest.encoder_raw : "—"} · relative counts: {latest?.position_valid ? latest.encoder_delta_counts : "—"}</p>
        <small>AS5600 is single-turn; zero is relative to firmware start or the last zero command.</small>
      </article>
    </div>

    <details className="loadrig-details" open>
      <summary>Force calibration and tare</summary>
      <p className="loadrig-help">For each channel, capture zero with no applied load, then place a known reference mass on that cell alone. The result is a one-point draft calibration saved in this browser. Check it with independent known loads before using it as research evidence.</p>
      <div className="loadrig-cal-grid">
        <label className="loadrig-field"><span>Known reference mass</span><div><input aria-label="Known reference mass in kilograms" type="number" min="0.01" step="0.01" value={config.referenceMassKg} onChange={(event) => updateConfig({ referenceMassKg: event.target.value })} /><small>kg</small></div></label>
        {(["left", "right"] as const).map((channel) => {
          const calibration = config.calibrations[channel];
          return <div className="loadrig-cal-card" key={channel}>
            <h3>{channel === "left" ? "Left HX711" : "Right HX711"}</h3>
            <p>Zero: {calibration.zeroRaw === null ? "not captured" : `${Math.round(calibration.zeroRaw).toLocaleString()} counts`}</p>
            <p>Sensitivity: {calibration.countsPerKg === null ? "not calibrated" : `${calibration.countsPerKg.toFixed(1)} counts/kg`}</p>
            {calibration.calibrationId && <small>{calibration.calibrationId} · draft</small>}
            <div className="loadrig-actions">
              <button className="button button-secondary" type="button" disabled={!deviceReady || captureBusy} onClick={() => void captureZero(channel)}>Capture zero</button>
              <button className="button button-secondary" type="button" disabled={!deviceReady || captureBusy || calibration.zeroRaw === null} onClick={() => void captureKnownLoad(channel)}>Capture known mass</button>
            </div>
          </div>;
        })}
      </div>
      <div className="loadrig-actions">
        <button className="button button-secondary" type="button" disabled={!deviceReady || captureBusy} onClick={() => void tareBoth()}>Tare both for this session</button>
        <span>Tare changes the live zero only; it does not change the stored sensitivity.</span>
      </div>
    </details>

    <details className="loadrig-details">
      <summary>Actuator jog controls</summary>
      <p className="loadrig-warning">No travel endstops are connected in this build. Jog only while supervising with the path clear. The button and software Stop are not a hardware emergency stop. Disabling the driver releases holding torque.</p>
      <label className="loadrig-confirm"><input type="checkbox" checked={supervised} onChange={(event) => setSupervised(event.target.checked)} /> I have checked the travel path and will supervise motion.</label>
      <div className="loadrig-control-grid">
        <label className="loadrig-field"><span>Jog size</span><div><input type="number" min="1" max={MAX_MOVE_STEPS} step="1" value={config.jogSteps} onChange={(event) => updateConfig({ jogSteps: event.target.value })} /><small>steps</small></div></label>
        <label className="loadrig-field"><span>Step rate</span><div><input type="number" min="5" max={MAX_STEP_RATE_SPS} step="1" value={config.jogRateSps} onChange={(event) => updateConfig({ jogRateSps: event.target.value })} /><small>steps/s</small></div></label>
        <label className="loadrig-field"><span>Lead screw pitch</span><div><input type="number" min="0.01" step="0.01" value={config.screwPitchMmPerRev} onChange={(event) => updateConfig({ screwPitchMmPerRev: event.target.value })} placeholder="measure first" /><small>mm/rev</small></div></label>
        <label className="loadrig-field"><span>Encoder sign</span><select value={config.encoderSign} onChange={(event) => updateConfig({ encoderSign: event.target.value === "-1" ? -1 : 1 })}><option value="1">counts = positive travel</option><option value="-1">invert travel sign</option></select></label>
      </div>
      <div className="loadrig-actions">
        <button className="button button-primary" type="button" disabled={!deviceReady || !supervised || driverArmed || moving} onClick={() => void command("arm")}>Arm driver</button>
        <button className="button button-secondary" type="button" disabled={!deviceReady || !driverArmed || moving} onClick={() => void command("zero_encoder")}>Zero relative encoder</button>
        <button className="button button-secondary" type="button" disabled={!deviceReady || !driverArmed || moving} onClick={() => void jog(-1)}>Jog −</button>
        <button className="button button-secondary" type="button" disabled={!deviceReady || !driverArmed || moving} onClick={() => void jog(1)}>Jog +</button>
        <button className="button button-danger" type="button" disabled={!deviceReady || !moving} onClick={() => void command("stop")}>Stop pulses, keep torque</button>
        <button className="button button-secondary" type="button" disabled={!deviceReady || !driverArmed} onClick={() => void command("disarm")}>Disable driver</button>
      </div>
      <p className="loadrig-help">Each jog is capped in firmware at ±{MAX_MOVE_STEPS.toLocaleString()} steps, {MAX_STEP_RATE_SPS} steps/s, and 5 seconds. Positive command sets DIR high; verify which physical direction that means before loading a specimen. Current is set with RP1.</p>
    </details>

    <details className="loadrig-details">
      <summary>Record a live capture</summary>
      <p className="loadrig-help">Capture keeps the raw USB JSON lines and raw HX711/encoder values. The CSV also contains force estimates when draft calibrations exist and screw-travel estimates when pitch is entered. It does not create approved calibration or flexure metadata.</p>
      <div className="loadrig-actions">
        {!captureActive
          ? <button className="button button-primary" type="button" disabled={!deviceReady || latest === null} onClick={startCapture}>Start capture</button>
          : <button className="button button-danger" type="button" onClick={stopCapture}>Stop capture</button>}
        <span>{captureActive ? `Recording ${capturedCount.toLocaleString()} samples…` : `${capturedCount.toLocaleString()} samples retained in this tab.`}</span>
        <button className="button button-secondary" type="button" disabled={captureActive || capturedCount === 0} onClick={downloadCsv}>Download CSV</button>
        <button className="button button-secondary" type="button" disabled={captureActive || rawLinesRef.current.length === 0} onClick={downloadRawStream}>Download raw USB JSONL</button>
      </div>
    </details>
  </section>;
}
