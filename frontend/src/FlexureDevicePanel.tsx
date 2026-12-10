import { useEffect, useRef, useState } from "react";
import "./flexure-device.css";
import { rigHref, rigPages, type RigPage } from "./loadRigPages";
import LoadRigForceGraph, { FORCE_PLOT_LIMIT, FORCE_PLOT_MS, type ForcePlotFrame } from "./LoadRigForceGraph";
import LoadRigHomingPreview from "./LoadRigHomingPreview";
import {
  ADC_STALE_MS, CALIBRATION_SAMPLES, COUNTS_PER_REVOLUTION, ENCODER_STALE_MS,
  HOST_STALE_MS, MAX_RIG_CAPTURE_BYTES, MAX_RX_LINE, MAX_PAIR_SKEW_MS, JsonLines,
  alignedForceTrend, alignedTrendCsv, describePeakObservability, calibrate, captureCapacity, captureFits, captureRawLineCost, strictRigCsv, captureHasKnownLoss, clockAdvance, currentForce, describe, deviceLossSince, emptyProfile, getProfile, isObject,
  parseHello, parseSample, positive, profileKey,
  type CaptureFrame, type CaptureMeta, type Channel, type DeviceSample, type PortLike, type Profile, type Props, type SerialNavigator, type Summary,
} from "./flexureDeviceModel";
import { listCaptures, loadCapture, saveCapture } from "./flexureCaptureStore";

type PortSession = {
  port: PortLike; reader: ReadableStreamDefaultReader<Uint8Array> | null; opening: boolean;
  closed: boolean; identity: ReturnType<typeof parseHello>; last: DeviceSample | null; receivedAt: number;
  handshake: number; ready: boolean;
};
type ActiveCapture = {
  meta: CaptureMeta; batch: CaptureFrame[]; last: DeviceSample | null;
  elapsed: number; nextSave: number; committed: number; pending: number;
  baseline: DeviceSample; failed: boolean; hostStarted: number; rawBytes: number;
};
type Average = {
  channel: Channel; readings: number[]; lastIndex: number | null;
  timer: number; resolve: (s: Summary)=>void; reject: (e: Error)=>void;
};
type PendingZero = { id: number; timer: number; reference?: number };
const NO_FORCE_CAL = {left:null, right:null};
const z = () => ({ left: null, right: null } as Record<Channel, number | null>);
const zz = () => ({ left: null, right: null } as Record<Channel, Summary | null>);
const errorMessage = (cause: unknown) => cause instanceof Error ? cause.message : String(cause);

export default function FlexureDevicePanel({download, page, prepareForAnalysis}: Props & {page: RigPage; prepareForAnalysis?: (name: string, load: ()=>Promise<File>)=>Promise<void>}) {
  const [profile, setProfile] = useState(emptyProfile);
  const [device, setDevice] = useState<ReturnType<typeof parseHello>>(null);
  const [state, setState] = useState("Disconnected");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [fresh, setFresh] = useState(false);
  const [plotFrames, setPlotFrames] = useState<ForcePlotFrame[]>([]);
  const plotBuffer = useRef<ForcePlotFrame[]>([]);
  const plotGap = useRef(false);
  const [confirmed, setConfirmed] = useState(false);
  const [latest, setLatest] = useState<DeviceSample | null>(null);
  const [sessionZero, setSessionZero] = useState(z);
  const [zeroes, setZeroes] = useState(zz);
  const [referenceMass, setReferenceMass] = useState<Record<Channel,string>>({left:"", right:""});
  const [recording, setRecording] = useState(false);
  const [saving, setSaving] = useState(false);
  const [frameCount, setFrameCount] = useState(0);
  const [capacity, setCapacity] = useState(0);
  const [saved, setSaved] = useState<CaptureMeta[]>([]);
  const [selected, setSelected] = useState("");
  const [storageReady, setStorageReady] = useState(false);
  const [zeroBusy, setZeroBusy] = useState(false);
  const lifetime = useRef(0);
  const connecting = useRef(false);
  const serial = useRef<PortSession | null>(null);
  const active = useRef<ActiveCapture | null>(null);
  const finalizing = useRef<ActiveCapture | null>(null);
  const storageQueue = useRef<Promise<void>>(Promise.resolve());
  const average = useRef<Average | null>(null);
  const pendingZero = useRef<PendingZero | null>(null);
  const commandId = useRef(0);
  const displayedAt = useRef(0);
  const api = typeof navigator === "undefined" ? undefined : (navigator as SerialNavigator).serial;
  const secure = typeof window !== "undefined" && window.isSecureContext;

  function clearPlot() { plotBuffer.current = []; plotGap.current=false; setPlotFrames([]); }

  function rejectAverage(reason: string) {
    const work = average.current;
    if (!work) return;
    average.current = null;
    window.clearTimeout(work.timer);
    work.reject(new Error(reason));
  }
  function forgetZero() {
    if (pendingZero.current) window.clearTimeout(pendingZero.current.timer);
    pendingZero.current = null;
    setZeroBusy(false);
  }
  function refreshCaptures(token = lifetime.current) {
    return listCaptures().then(items => {
      if (token !== lifetime.current) return;
      setSaved(items);
      setSelected(current => items.some(item => item.context.id === current) ? current : (items[0]?.context.id ?? ""));
      setStorageReady(true);
    }).catch(cause => {
      if (token === lifetime.current) { setStorageReady(false); setError(`Capture storage unavailable: ${errorMessage(cause)}`); }
    });
  }
  function setFinalizing(c: ActiveCapture | null, token: number) {
    finalizing.current = c;
    if (token === lifetime.current) setSaving(Boolean(c));
  }
  function flush(c: ActiveCapture) {
    const batch = c.batch.splice(0, c.batch.length);
    const first = c.nextSave;
    c.nextSave += batch.length;
    const metadata = structuredClone(c.meta);
    const token = lifetime.current;
    ++c.pending;
    storageQueue.current = storageQueue.current.then(async () => {
      if (c.failed) return;
      try {
        if (first !== c.committed) throw new Error("Noncontiguous capture write.");
        await saveCapture(metadata, batch, first);
        c.committed += batch.length;
      } catch (cause) {
        // Never allow a later queued batch or stop marker to land after this gap.
        c.failed = true;
        const wasActive = active.current === c;
        if (wasActive) {
          active.current = null;
          setFinalizing(c, token);
        }
        c.meta.status = "incomplete";
        c.meta.hostDurationMs ??= performance.now()-c.hostStarted;
        c.meta.storage_failures = 1;
        c.meta.reason = "Capture storage failed. Only the earlier committed portion is recoverable.";
        if (token === lifetime.current) {
          setError(`${c.meta.reason} ${errorMessage(cause)}`);
          setRecording(false);
        }
        try {
          // No data after the first failed transaction is written. If even this
          // update fails, the previous recording marker still recovers as incomplete.
          await saveCapture(structuredClone(c.meta), [], c.committed);
        } catch { /* Prior recording marker remains incomplete on recovery. */ }
        if (wasActive) {
          await refreshCaptures(token);
          if (finalizing.current === c) setFinalizing(null, token);
        }
      }
    }).finally(() => { --c.pending; });
    return storageQueue.current;
  }
  function finishCapture(reason: string, operatorStopped = false, notify = true) {
    const c = active.current;
    if (!c) return;
    active.current = null;
    c.meta.hostDurationMs=performance.now()-c.hostStarted;
    const token = lifetime.current;
    setFinalizing(c, notify ? token : -1);
    const hasLoss = captureHasKnownLoss(c.meta);
    c.meta.status = operatorStopped && !hasLoss && c.last ? "completed" : "incomplete";
    c.meta.reason = operatorStopped && hasLoss ? "Operator stopped; known data loss. Do not rely on the trace for peak force."
      : operatorStopped && !c.last ? "Operator stopped before receiving a sample." : reason;
    if (notify) { setRecording(false); setMessage(c.meta.reason); }
    void flush(c).then(async () => {
      if (notify) await refreshCaptures(token);
      if (finalizing.current === c) setFinalizing(null, notify ? token : -1);
    });
  }
  function append(c: ActiveCapture, frame: CaptureFrame) {
    c.batch.push({...frame,hostElapsedMs:performance.now()-c.hostStarted});
    ++c.meta.frames;
    c.rawBytes += captureRawLineCost(frame.line);
    // Reserve room for one worst-case line, so the final received frame is
    // kept instead of silently clipped by an export size check.
    if (!captureFits(c.meta.frames + 1,c.rawBytes + 6*MAX_RX_LINE + 2)) {
      finishCapture("Capture stopped at its recording limit; original frames are preserved. Treat this partial test as incomplete."); return;
    }
    if (c.pending >= 12) { finishCapture("Storage fell behind; recording stopped rather than dropping frames."); return; }
    if (c.batch.length >= 32) void flush(c);
  }

  async function closeSession(s: PortSession, reason: string, notify = true) {
    if (s.closed) return;
    s.closed = true;
    if (serial.current === s) serial.current = null;
    window.clearTimeout(s.handshake);
    finishCapture(reason, false, notify);
    rejectAverage(reason);
    if (notify) {
      forgetZero();
      clearPlot();
      setFresh(false); setLatest(null); setDevice(null); setConfirmed(false); setState("Disconnected");
    } else {
      if (pendingZero.current) window.clearTimeout(pendingZero.current.timer);
      pendingZero.current = null;
    }
    try { await s.reader?.cancel(); } catch { /* Port already removed. */ }
    if (!s.opening) {
      try { await s.port.setSignals({dataTerminalReady:false}); } catch { /* Port already removed. */ }
      try { await s.port.close(); } catch { /* Reader finally also attempts close. */ }
    }
  }

  useEffect(() => {
    const token = ++lifetime.current;
    void refreshCaptures(token);
    const watch = window.setInterval(() => {
      const session = serial.current;
      if (session?.ready && session.receivedAt && performance.now() - session.receivedAt > HOST_STALE_MS) {
        setFresh(false);
        setLatest(null);
        setState("Stale: no sensor frames");
        finishCapture("Capture interrupted: USB sensor frames stopped.");
        rejectAverage("No fresh USB sensor frames.");
      }
      const c = active.current;
      if (c?.batch.length) void flush(c);
    }, 250);
    function onPageHide() {
      finishCapture("Page closed while recording.", false, false);
    }
    window.addEventListener("pagehide", onPageHide);
    return () => {
      ++lifetime.current;
      window.clearInterval(watch);
      window.removeEventListener("pagehide", onPageHide);
      const s = serial.current;
      if (s) void closeSession(s, "Acquisition panel closed.", false);
    };
  }, []);

  function updateProfile(update: Profile) {
    clearPlot();
    setProfile(update);
    if (!device) return;
    try { localStorage.setItem(profileKey(device.id), JSON.stringify(update)); }
    catch (cause) { setError(`Draft profile could not be saved: ${errorMessage(cause)}`); }
  }
  function handleLine(line: string, session: PortSession) {
    let candidate: unknown;
    try { candidate = JSON.parse(line); } catch { /* Mark malformed below. */ }
    const c = active.current;
    if (!isObject(candidate)) {
      plotGap.current=true;
      if (c) { ++c.meta.malformed; append(c, {line, sample:null, elapsedMs:null}); }
      return;
    }
    if (candidate.type === "hello") {
      const identity = parseHello(candidate);
      if (!identity || (session.identity && (session.identity.id !== identity.id || session.identity.firmware !== identity.firmware))) {
        setError(candidate.protocol === "fdm-loadrig-bench" && candidate.protocol_version === 3
          ? "Bench motor firmware detected. This page accepts only sensor-only firmware. No motion controls are available here."
          : "Wrong firmware or device changed. This page accepts only the matching USB sensor-only firmware.");
        void closeSession(session, "Device identity or protocol mismatch.");
        return;
      }
      if (!session.ready) {
        session.ready = true;
        session.identity = identity;
        window.clearTimeout(session.handshake);
        setState("Connected; waiting for samples");
        setDevice(identity);
        setProfile(getProfile(identity.id));
      }
      if (c) append(c, {line, sample:null, elapsedMs:null});
      return;
    }
    if (!session.ready) return;
    if (candidate.type === "ack" && candidate.cmd === "ZERO" && pendingZero.current &&
        candidate.id === pendingZero.current.id && typeof candidate.ok === "boolean" && typeof candidate.reason === "string") {
      if (candidate.ok && typeof candidate.encoder_reference === "number") pendingZero.current.reference = candidate.encoder_reference;
      else { forgetZero(); setError(`Encoder reference rejected: ${candidate.reason}`); }
      return;
    }
    const sample = candidate.type === "sample" ? parseSample(candidate) : null;
    if (!sample) {
      plotGap.current=true;
      if (c) { ++c.meta.malformed; append(c, {line, sample:null, elapsedMs:null}); }
      return;
    }
    if (pendingZero.current?.reference !== undefined && sample.encoder_reference === pendingZero.current.reference) {
      forgetZero();
      setMessage(sample.position_valid ? "Encoder reference accepted by the Black Pill." : "Reference set, but the encoder no longer has a valid position.");
    }
    const previous = session.last;
    const plotAdvance = previous && clockAdvance(previous, sample);
    if (previous && !plotAdvance) {
      clearPlot();
      finishCapture("Device reset or sequence/time discontinuity; start a new capture.");
      rejectAverage("Calibration interrupted by a device reset or stream discontinuity.");
      setSessionZero(z());
      setZeroes(zz());
      setConfirmed(false);
    }
    const now = performance.now();
    const buffer = plotBuffer.current;
    const tail = buffer.at(-1);
    const hostGap = Boolean(tail && now - session.receivedAt > HOST_STALE_MS);
    const elapsedMs = tail ? tail.elapsedMs + (plotAdvance ? plotAdvance.millis : 0) : 0;
    buffer.push({elapsedMs, sample, breakBefore:hostGap || plotGap.current || Boolean(plotAdvance && plotAdvance.missed)});
    plotGap.current=false;
    while (buffer[0].elapsedMs < elapsedMs-FORCE_PLOT_MS || buffer.length > FORCE_PLOT_LIMIT) buffer.shift();
    session.last = sample;
    session.receivedAt = now;
    // Fast stream to storage; live React updates no more than 20 Hz.
    if (session.receivedAt - displayedAt.current >= 50 || !previous) {
      displayedAt.current = session.receivedAt;
      setLatest(sample);
      setPlotFrames(buffer.slice());
      setFresh(true);
      setState("Connected");
      setFrameCount(active.current?.meta.frames ?? 0);
      if (active.current) setCapacity(captureCapacity(active.current.meta.frames,active.current.rawBytes));
    }
    const current = active.current;
    if (current) {
      const advance = current.last && clockAdvance(current.last, sample);
      if (current.last && (!advance || current.last.encoder_reference !== sample.encoder_reference)) {
        finishCapture("Device time or encoder reference changed; capture ended.");
      } else {
        current.elapsed += advance ? advance.millis : 0;
        const continuity = advance || clockAdvance(current.baseline, sample);
        current.meta.missed += continuity ? continuity.missed : 0;
        const loss = deviceLossSince(current.last ?? current.baseline, sample);
        current.meta.tx_drops = (current.meta.tx_drops ?? 0) + loss.tx_drops;
        current.meta.format_faults = (current.meta.format_faults ?? 0) + loss.format_faults;
        current.last = sample;
        append(current, {line, sample, elapsedMs:current.elapsed});
      }
    }

    const a = average.current;
    if (!a) return;
    const side = a.channel;
    if (sample[`${side}_new`] && sample[`${side}_valid`] && sample[`${side}_age_ms`] <= ADC_STALE_MS &&
        sample[`${side}_index`] !== a.lastIndex) {
      a.lastIndex = sample[`${side}_index`];
      a.readings.push(sample[`${side}_raw`]);
      if (a.readings.length === CALIBRATION_SAMPLES) {
        window.clearTimeout(a.timer);
        average.current = null;
        a.resolve(describe(a.readings));
      }
    }
  }

  async function connect() {
    if (!api || !secure || connecting.current || serial.current) return;
    connecting.current = true;
    const token = lifetime.current;
    setError(""); setMessage(""); setState("Choose USB port…"); setFresh(false);
    setLatest(null); setDevice(null); setConfirmed(false); setSessionZero(z()); setZeroes(zz());
    setReferenceMass({left:"", right:""});
    let session: PortSession | null = null;
    try {
      const port = await api.requestPort();
      if (token !== lifetime.current) return;
      session = {port, reader:null, opening:true, closed:false, identity:null, last:null, receivedAt:0, handshake:0, ready:false};
      serial.current = session;
      await port.open({baudRate:115200});
      session.opening = false;
      if (session.closed || token !== lifetime.current) return;
      await port.setSignals({dataTerminalReady:true});
      if (session.closed || token !== lifetime.current) return;
      if (!port.readable) throw new Error("USB port has no readable stream.");
      const reader = port.readable.getReader();
      session.reader = reader;
      setState("Handshaking…");
      session.handshake = window.setTimeout(() => {
        if (session && !session.ready) { setError("No compatible sensor-only hello received."); void closeSession(session, "Handshake timed out."); }
      }, 3500);
      const decoder = new TextDecoder(), parser = new JsonLines();
      try {
        while (!session.closed) {
          const item = await reader.read();
          if (item.done || session.closed) break;
          const {lines, dropped} = parser.push(decoder.decode(item.value, {stream:true}));
          if (dropped) plotGap.current=true;
          if (active.current) active.current.meta.malformed += dropped;
          for (const line of lines) {
            if (session.closed) break;
            handleLine(line, session);
          }
        }
        if (parser.unfinished() && active.current) ++active.current.meta.malformed;
      } finally { reader.releaseLock(); }
    } catch (cause) {
      if (token === lifetime.current && !session?.closed) setError(errorMessage(cause));
    } finally {
      connecting.current = false;
      if (session) {
        session.opening = false;
        session.reader = null;
        if (!session.closed) await closeSession(session, "USB session ended.", token === lifetime.current);
        else { try { await session.port.close(); } catch { /* already closed */ } }
      } else if (token === lifetime.current) setState("Disconnected");
    }
  }

  async function zeroEncoder() {
    const s = serial.current;
    if (!s?.ready || !s.port.writable || !fresh || !latest?.encoder_ok || active.current || pendingZero.current) return;
    const token = lifetime.current;
    const id = (commandId.current % 999999999) + 1;
    commandId.current = id;
    const timer = window.setTimeout(() => {
      if (pendingZero.current?.id === id) {
        setError("Encoder zero or its new reference was not confirmed. Reconnect before using position.");
        void closeSession(s, "Encoder reference timed out.");
      }
    }, 1500);
    pendingZero.current = {id, timer};
    setError(""); setZeroBusy(true);
    try {
      const writer = s.port.writable.getWriter();
      try { await writer.write(new TextEncoder().encode(`ZERO ${id}\n`)); }
      finally { writer.releaseLock(); }
    } catch (cause) {
      if (token === lifetime.current && pendingZero.current?.id === id) { forgetZero(); setError(errorMessage(cause)); }
    }
  }

  async function reference(side: Channel, mode: "zero" | "load" | "tare") {
    const s = serial.current;
    if (!s?.ready || !fresh || !confirmed || active.current || average.current) return;
    const token = lifetime.current;
    const kg = positive(referenceMass[side]);
    const ref = zeroes[side];
    if (mode === "load" && (!kg || !ref)) { setError("Capture unloaded zero and enter a known positive mass first."); return; }
    setBusy(true); setError(""); setMessage(`Collecting ${CALIBRATION_SAMPLES} distinct ${side} readings…`);
    try {
      const result = await new Promise<Summary>((resolve, reject) => {
        const timer = window.setTimeout(() => rejectAverage("Timed out waiting for distinct valid conversions."), 15000);
        average.current = {channel:side, readings:[], lastIndex:s.last?.[`${side}_index`] ?? null, timer, resolve, reject};
      });
      if (token !== lifetime.current || s !== serial.current) return;
      if (mode === "zero") setZeroes(v => ({...v, [side]:result}));
      if (mode === "tare") { clearPlot(); setSessionZero(v => ({...v, [side]:result.mean})); }
      if (mode === "load" && kg && ref) {
        const fit = calibrate(ref, result, kg);
        updateProfile({...profile, calibrations:{...profile.calibrations,[side]:fit}});
        setSessionZero(v => ({...v,[side]:ref.mean}));
      }
      setMessage(`${side} ${mode}: ${result.mean.toFixed(1)} counts (SD ${result.sd.toFixed(1)}, n=${result.count}). Draft only.`);
    } catch (cause) {
      if (token === lifetime.current) { setError(errorMessage(cause)); setMessage(""); }
    } finally { if (token === lifetime.current) setBusy(false); }
  }

  function start() {
    const baseline = serial.current?.last;
    if (!storageReady || !device || !fresh || active.current || finalizing.current || pendingZero.current || average.current || !baseline) return;
    const id = crypto.randomUUID();
    const snapshot = structuredClone(profile);
    if (!confirmed) snapshot.calibrations = {left:null, right:null};
    if (new TextEncoder().encode(JSON.stringify(snapshot)).length > 128*1024) {
      setError("The capture profile exceeds 128 KiB. Shorten its labels or settings before recording."); return;
    }
    const c: ActiveCapture = {
      meta: {context:{id, deviceId:device.id, firmware:device.firmware, startedAt:new Date().toISOString(),
        profile:snapshot, zero:{left:sessionZero.left ?? snapshot.calibrations.left?.zero.mean ?? null,
        right:sessionZero.right ?? snapshot.calibrations.right?.zero.mean ?? null}, pairSkewMs:MAX_PAIR_SKEW_MS},
        status:"recording", reason:"If recovered without a stop marker, treat this capture as incomplete.", frames:0, malformed:0, missed:0, tx_drops:0, format_faults:0, storage_failures:0},
      batch:[], last:null, elapsed:0, nextSave:0, committed:0, pending:0, baseline, failed:false, hostStarted:performance.now(), rawBytes:0,
    };
    active.current = c;
    setError(""); setMessage(""); setFrameCount(0); setCapacity(0); setSelected(id); setRecording(true);
    void flush(c);
  }
  async function assembleCapture(action: "bundle" | "csv"): Promise<string> {
    if (!saved.some(v => v.context.id === selected) || active.current || finalizing.current) throw Error("The selected capture is not available.");
    const {meta, frames, indices} = await loadCapture(selected);
    const contiguous = indices.every((index, i) => index === i);
    const storageIntact = contiguous && meta.frames === frames.length;
    let previous: DeviceSample | null = null;
    let tx_drops = 0, format_faults = 0;
    for (const {sample} of frames) {
      if (!sample) continue;
      if (previous && clockAdvance(previous, sample)) {
        const loss = deviceLossSince(previous, sample);
        tx_drops += loss.tx_drops;
        format_faults += loss.format_faults;
      }
      previous = sample;
    }
    const result = {...meta};
    if (meta.tx_drops !== undefined || tx_drops) result.tx_drops = Math.max(meta.tx_drops ?? 0,tx_drops);
    if (meta.format_faults !== undefined || format_faults) result.format_faults = Math.max(meta.format_faults ?? 0,format_faults);
    const lostSummary = [result.missed,result.malformed,result.tx_drops,result.format_faults,result.storage_failures]
      .some(value => value === undefined);
    if (action === "csv") {
      return strictRigCsv(frames,meta.context);
    }
    if (!storageIntact) {
      result.status = "incomplete";
      if (!result.storage_failures) result.reason = "Stored frame indices or count disagree with the capture record.";
    } else if (result.status === "recording" || lostSummary || captureHasKnownLoss(result) || !previous) {
      if (result.status === "completed") result.reason = lostSummary ? "Older capture: some loss counters were not recorded." : "Stored capture has known data loss or no sample.";
      result.status = "incomplete";
    }
    if (!storageIntact || result.status !== meta.status) {
      setError(result.reason);
      setSaved(items => items.map(item => item.context.id === result.context.id ? result : item));
    }
    const raw = frames.map(v => v.line).join("\n") + (frames.length ? "\n" : "");
    const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw)))]
      .map(n => n.toString(16).padStart(2, "0")).join("");
    // Do not align a storage-damaged or known-loss capture. Keep the
    // measured rows and their explicit evidence status available.
    const trend = storageIntact && !captureHasKnownLoss(result) && result.status==="completed"
      ? alignedForceTrend(frames,meta.context.profile.calibrations,meta.context.zero).points : [];
    const bundle = {schema_version:lostSummary ? 2 : 3, experimental_status:"draft_raw_capture", ...result,
      force_peak_observability:describePeakObservability(frames,meta.context,meta.hostDurationMs),
      ...(trend.length ? {aligned_force_trend_csv:alignedTrendCsv(trend)} : {}),
      frames_committed:frames.length, stored_indices_contiguous:contiguous,
      ...(!contiguous ? {committed_frame_indices:indices} : {}),
      raw_jsonl_sha256:hash, raw_jsonl:raw};
    return JSON.stringify(bundle);
  }
  async function exportCapture(action: "bundle" | "prepare" | "csv" = "bundle") {
    const filename = `loadrig-${selected}.json`;
    try {
      if (action === "prepare" && prepareForAnalysis) {
        await prepareForAnalysis(filename,async ()=>{
          const file = new File([await assembleCapture("bundle")],filename,{type:"application/json"});
          if (file.size > MAX_RIG_CAPTURE_BYTES) throw Error("This older capture exceeds 40 MiB; download the original for archival use.");
          return file;
        });
      } else if (action === "csv") {
        download(`loadrig-${selected}-strict.csv`,await assembleCapture("csv"),"text/csv");
      } else download(filename,await assembleCapture("bundle"),"application/json");
    } catch (cause) { setError(`${action === "prepare" ? "Capture preparation" : "Export"} failed: ${errorMessage(cause)}`); }
  }
  const encoderAge = latest ? (latest.t_ms - latest.encoder_t_ms) >>> 0 : Infinity;
  const scale = positive(profile.mmPerEncoderRev);
  const travel = fresh && latest?.position_valid && encoderAge <= ENCODER_STALE_MS && scale !== null
    ? latest.encoder_delta_counts * scale * profile.sign / COUNTS_PER_REVOLUTION : null;
  const locked = busy || recording || saving;
  const forceGraph = <LoadRigForceGraph frames={plotFrames} fresh={fresh}
    calibrations={confirmed ? profile.calibrations : NO_FORCE_CAL}
    zero={{left:sessionZero.left ?? profile.calibrations.left?.zero.mean ?? null,
      right:sessionZero.right ?? profile.calibrations.right?.zero.mean ?? null}} />;
  const selectedCapture = saved.find(item => item.context.id === selected);
  const currentPage = rigPages.find(entry => entry.id === page)!;
  const pageHeading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { pageHeading.current?.focus({preventScroll:true}); }, [page]);
  return <section className="panel loadrig-panel" aria-labelledby="loadrig-heading">
    <header className="loadrig-heading">
      <div><p className="loadrig-kicker">THREE-POINT BENDING / USB RIG</p><h2 id="loadrig-heading">Black Pill live device</h2>
      <p>Monitor the rig, check calibration and save raw sensor data.</p></div>
      <div className="loadrig-status-group">
        <span className={fresh ? "loadrig-status connected" : "loadrig-status"} role="status">{state}</span>
        <span className="loadrig-status loadrig-disabled">Motion commands unavailable</span>
      </div>
    </header>
    <nav className="loadrig-nav" aria-label="Black Pill rig pages">
      {rigPages.map((entry, index) => <a key={entry.id} href={rigHref(entry.id)} aria-current={page === entry.id ? "page" : undefined}>
        <span aria-hidden="true">0{index + 1}</span>{entry.title}
      </a>)}
    </nav>
    <div className="loadrig-page-body">
    <div className="loadrig-page-title">
      <h3 ref={pageHeading} tabIndex={-1}>{currentPage.heading}</h3>
      <p>{currentPage.hint}</p>
    </div>
    {recording && page !== "capture" && <div className="loadrig-note loadrig-actions">
      <span role="status">Recording · {frameCount.toLocaleString()} frames</span>
      <button className="button button-danger" type="button" onClick={()=>finishCapture("Operator ended capture.",true)}>Stop capture</button>
    </div>}
    {!secure && <p className="loadrig-warning">Open this page via localhost or HTTPS on the USB-connected PC.</p>}
    {secure && !api && <p className="loadrig-warning">Web Serial needs a supported desktop browser such as Chrome or Edge.</p>}
    {saving && <p className="loadrig-note" role="status">Saving capture…</p>}
    {error && <p className="loadrig-error" role="alert">{error}</p>}
    {message && <p className="loadrig-note" role="status">{message}</p>}
    {page === "setup" && <>
    <p className="loadrig-warning">This app does not verify physical motor-driver state. Keep motor power disconnected during USB setup.</p>
    <div className="loadrig-toolbar">
      <button className="button button-primary" type="button" disabled={!secure || !api || state !== "Disconnected"} onClick={() => void connect()}>Connect USB device</button>
      <button className="button button-secondary" type="button" disabled={state === "Disconnected" || state === "Choose USB port…"}
        onClick={() => { const s = serial.current; if (s) void closeSession(s,"USB disconnected."); }}>Disconnect</button>
      {device && <small>Firmware {device.firmware} · protocol 2 · board {device.id} · <span>Firmware reports sensor-only mode</span></small>}
    </div>
    <div className="loadrig-readings">
      {(["left","right"] as const).map(side => {
        const valid = fresh && latest?.[`${side}_valid`] && latest[`${side}_age_ms`] <= ADC_STALE_MS;
        const cal = profile.calibrations[side];
        const force = valid && confirmed && latest ? currentForce(latest,side,cal,sessionZero[side] ?? cal?.zero.mean ?? null) : null;
        return <article className="loadrig-reading" key={side}>
          <div><h3>{side === "left" ? "Left support" : "Right support"}</h3><span>{valid ? "Fresh" : "No valid reading"}</span></div>
          <strong>{force === null ? "—" : force.toFixed(2)} <small>N (draft)</small></strong>
          <p>Raw: {valid ? latest?.[`${side}_raw`] : "—"} counts</p>
        </article>;
      })}
      <article className="loadrig-reading encoder"><div><h3>Encoder</h3><span>{fresh && latest?.encoder_ok ? "Magnet valid" : "Not valid"}</span></div>
        <strong>{travel?.toFixed(3) ?? "—"} <small>mm travel estimate</small></strong>
        <p>Raw: {fresh && latest?.encoder_ok ? latest.encoder_raw : "—"} · {fresh && latest?.position_valid ? "Referenced" : "Needs zero"}</p>
        <button className="button button-secondary" type="button" disabled={locked || zeroBusy || !fresh || !latest?.encoder_ok}
          onClick={() => void zeroEncoder()}>Zero relative encoder</button>
      </article>
    <article className="loadrig-reading" aria-label="Lower endstop input">
      <div><h3>Lower endstop · PB1</h3></div>
      <p>{!fresh || latest?.lower_endstop_open === undefined ? "No current switch reading" :
      !latest.lower_endstop_stable ? (latest.lower_endstop_open ? "Open: input changing" : "Closing: input changing") :
      latest.lower_endstop_open ? "Open: tripped or disconnected" : "Closed: clear"}</p>
      <small>Continuity indication only; it does not establish a home position or enable motion.</small>
    </article>
    </div>
    {forceGraph}
    </>}
    {page === "homing" && <LoadRigHomingPreview />}
    {page === "calibrate" && <div className="loadrig-details">
      {!device && <p className="loadrig-warning">Connect the Black Pill on <a href={rigHref("setup")}>Setup</a> to calibrate.</p>}
      <div className="loadrig-cal-identify">
        <h4>Identify the two installed cells</h4>
        <div className="loadrig-control-grid">
          {(["left","right"] as const).map(side => <label key={side}>{side} sensor ID <input value={profile.sensorIds[side]} maxLength={64} disabled={!device || locked} onChange={e => {
            const id = e.target.value;
            setConfirmed(false); setZeroes(zz()); setSessionZero(z());
            setReferenceMass(values => ({...values,[side]:""}));
            updateProfile({...profile, sensorIds:{...profile.sensorIds,[side]:id},calibrations:{...profile.calibrations,[side]:null}});
          }} /></label>)}
        </div>
        <label className="loadrig-confirm"><input type="checkbox" checked={confirmed} disabled={!device || locked || !profile.sensorIds.left.trim() || !profile.sensorIds.right.trim() || profile.sensorIds.left.trim()===profile.sensorIds.right.trim()}
          onChange={e => { clearPlot(); setConfirmed(e.target.checked); if (!e.target.checked) { setSessionZero(z()); setZeroes(zz()); } }} />
          I verified these sensor IDs and channels against the actual rig.</label>
      </div>
      <p>Calibrate one support at a time. Apply the full known weight to that support only, not across the span. Remove it before starting the other support.</p>
      <div className="loadrig-cal-grid">
        {(["left","right"] as const).map(side => {
          const label = side === "left" ? "Left" : "Right";
          const fit = profile.calibrations[side];
          const zero = zeroes[side];
          const canRead = !locked && fresh && confirmed;
          return <section className="loadrig-cal-card" aria-labelledby={`cal-cell-${side}`} key={side}>
            <h4 id={`cal-cell-${side}`}>{label} load cell</h4>
            <ol className="loadrig-cal-steps">
              <li>
                <strong>Unloaded zero</strong>
                <p>Keep the fixture installed and the loading nose clear. Remove the reference weight.</p>
                <button className="button button-secondary" type="button" disabled={!canRead} onClick={() => void reference(side,"zero")}>Capture unloaded zero</button>
                {zero && <p>Zero captured: {zero.mean.toFixed(1)} counts ({zero.count} readings).</p>}
              </li>
              <li>
                <strong>Apply a known weight</strong>
                <p>Enter the mass, place it on the {side} support and let the reading settle.</p>
                <label>{label} known mass (kg) <input type="number" min="0" step="any" placeholder="e.g. 0.5"
                  value={referenceMass[side]} disabled={!device || locked || !confirmed}
                  onChange={e=>setReferenceMass(values=>({...values,[side]:e.target.value}))}/></label>
                <button className="button button-secondary" type="button" disabled={!canRead || !zero || !positive(referenceMass[side])}
                  onClick={() => void reference(side,"load")}>Capture known mass</button>
              </li>
              <li>
                <strong>Check the result</strong>
                {fit ? <><p>Draft calibration: {fit.referenceMassKg} kg reference · {Number(fit.countsPerKg.toPrecision(6))} counts/kg</p>
                  <p>Remove the weight and verify against a different known load before using results.</p></> : <p>Not calibrated</p>}
              </li>
            </ol>
            <div className="loadrig-cal-tare">
              <strong>Session tare</strong>
              <p>With the fixture unloaded, reset this cell's zero without changing its calibration.</p>
              <button className="button button-secondary" type="button" disabled={!canRead || !fit} onClick={() => void reference(side,"tare")}>Tare for this session</button>
            </div>
          </section>;
        })}
      </div>
      <h4>Encoder travel</h4>
      <div className="loadrig-control-grid">
        <label>Measured mm per encoder revolution <input type="number" min="0.0001" step="any" value={profile.mmPerEncoderRev} disabled={locked || !device}
          onChange={e=>updateProfile({...profile,mmPerEncoderRev:e.target.value})}/></label>
        <label>Encoder sign <select value={profile.sign} disabled={locked || !device} onChange={e=>updateProfile({...profile,sign:e.target.value==="-1" ? -1 : 1})}>
          <option value="1">Positive</option><option value="-1">Invert</option></select></label>
      </div>
    </div>}
    {page === "capture" && <div className="loadrig-details">
      {!fresh && <p className="loadrig-note">Start on <a href={rigHref("setup")}>Setup</a> to record live data. You can recover earlier captures without USB.</p>}
      <p>Capture keeps running between rig pages. Leaving the Black Pill workspace ends it as incomplete. Download the bundle before clearing browser data. The strict CSV leaves unpaired force cells blank. The bundle preserves native JSONL without duplicating it in the CSV; aligned trend is not fracture-peak evidence.</p>
      <p className="loadrig-note">For analysis, use “Prepare capture for analysis” or import the capture bundle JSON in Three-point bending. The strict CSV is for inspection; it does not carry the capture integrity evidence and cannot be analyzed on its own.</p>
      <div className="loadrig-actions">
        {recording ? <button className="button button-danger" type="button" onClick={()=>finishCapture("Operator ended capture.",true)}>Stop capture</button>
          : <button className="button button-primary" type="button" disabled={!storageReady || !fresh || zeroBusy || busy || saving} onClick={start}>Start capture</button>}
        {recording && <span>{frameCount.toLocaleString()} frames · {Math.min(100,Math.floor(capacity*100))}% of capture limit</span>}
        {recording && capacity >= 0.8 && <span className="loadrig-warning" role="status">Approaching the capture limit. At the limit the recording will stop and be marked incomplete.</span>}
        <label>Saved capture <select value={selected} disabled={!saved.length || recording || saving} onChange={e=>setSelected(e.target.value)}>
          {!saved.length && <option value="">None</option>}
          {saved.map(item=><option value={item.context.id} key={item.context.id}>{item.context.startedAt} · {item.status==="recording" ? "incomplete or active elsewhere" : captureHasKnownLoss(item) ? "incomplete" : item.status}</option>)}
        </select></label>
        <button className="button button-secondary" type="button" disabled={!selectedCapture || recording || saving} onClick={()=>void exportCapture()}>Download capture bundle</button>
        <button className="button button-secondary" type="button" disabled={!selectedCapture || recording || saving} onClick={()=>void exportCapture("csv")}>Download strict data CSV</button>
        {prepareForAnalysis && <button className="button button-secondary" type="button" disabled={!selectedCapture || recording || saving} onClick={()=>void exportCapture("prepare")}>Prepare capture for analysis</button>}
      </div>
      {forceGraph}
      {selectedCapture && !recording && !saving && <p className={captureHasKnownLoss(selectedCapture) ? "loadrig-warning" : "loadrig-note"}>
        {selectedCapture.missed} missing sample frames · {selectedCapture.malformed} malformed lines ·{" "}
        {selectedCapture.tx_drops ?? "unrecorded"} device transmit drops ·{" "}
        {selectedCapture.format_faults ?? "unrecorded"} device format faults ·{" "}
        {selectedCapture.storage_failures ?? "unrecorded"} storage failures
        {captureHasKnownLoss(selectedCapture) && ". Incomplete: do not rely on the trace for peak force."}
        {selectedCapture.tx_drops === undefined && ". Older capture: device counters will be checked against the available frames on export."}
      </p>}
    </div>}
    </div>
  </section>;
}
