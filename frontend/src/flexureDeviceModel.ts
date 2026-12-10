export const GRAVITY_M_S2 = 9.80665;
export const COUNTS_PER_REVOLUTION = 4096;
export const CALIBRATION_SAMPLES = 10;
export const MAX_CAPTURE_SAMPLES = 50000;
export const HOST_STALE_MS = 500;
export const ADC_STALE_MS = 350;
export const ENCODER_STALE_MS = 100;
export const MAX_RX_LINE = 1024;
export const MAX_PAIR_SKEW_MS = 25;
const UINT32_MAX = 0xffffffff;

export type Channel = "left" | "right";
export type PortLike = {
  readable: ReadableStream<Uint8Array> | null;
  writable: WritableStream<Uint8Array> | null;
  open(options: { baudRate: number }): Promise<void>;
  setSignals(signals: { dataTerminalReady?: boolean }): Promise<void>;
  close(): Promise<void>;
};
export type SerialNavigator = Navigator & { serial?: { requestPort(): Promise<PortLike> } };
export type Props = { download: (name: string, body: string, mime: string) => void };

export const unsigned = ["seq", "t_ms", "left_t_ms", "right_t_ms", "left_age_ms", "right_age_ms",
  "left_index", "right_index", "left_faults", "right_faults", "encoder_t_ms", "encoder_reference", "tx_dropped", "format_faults"] as const;
export const bools = ["left_new", "right_new", "left_valid", "right_valid", "encoder_ok", "position_valid", "stop_latched"] as const;
export type DeviceSample = Record<typeof unsigned[number], number> & Record<typeof bools[number], boolean> & {
  lower_endstop_open?: boolean; lower_endstop_stable?: boolean; lower_endstop_edges?: number;
  left_raw: number; right_raw: number; encoder_status: number; encoder_raw: number; encoder_delta_counts: number;
};
export function isObject(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null && !Array.isArray(x);
}
function integer(x: unknown, min: number, max: number): x is number {
  return typeof x === "number" && Number.isInteger(x) && x >= min && x <= max;
}
export function parseSample(value: Record<string, unknown>): DeviceSample | null {
  if (!unsigned.every(k => integer(value[k], 0, UINT32_MAX)) || !bools.every(k => typeof value[k] === "boolean")) return null;
  if (!integer(value.left_raw, -8388608, 8388607) || !integer(value.right_raw, -8388608, 8388607)
    || !integer(value.encoder_raw, 0, 4095) || !integer(value.encoder_status, -1, 255)
    || !integer(value.encoder_delta_counts, -2147483648, 2147483647)) return null;
  if (value.position_valid && !value.encoder_ok || value.encoder_ok && ((value.encoder_status & 0x38) !== 0x20)) return null;
  const limitKeys = ["lower_endstop_open", "lower_endstop_stable", "lower_endstop_edges"];
  if (limitKeys.some(key => Object.hasOwn(value, key)) &&
      (typeof value.lower_endstop_open !== "boolean" || typeof value.lower_endstop_stable !== "boolean" ||
       !integer(value.lower_endstop_edges, 0, UINT32_MAX))) return null;
  return value as unknown as DeviceSample;
}

export function parseHello(value: Record<string, unknown>) {
  if (value.protocol !== "fdm-loadrig" || value.protocol_version !== 2 || value.motion_enabled !== false ||
      typeof value.device_id !== "string" || !/^[0-9a-f]{24}$/.test(value.device_id) ||
      typeof value.firmware_version !== "string" || !/^[0-9a-z.-]{1,32}$/i.test(value.firmware_version)) return null;
  return { id: value.device_id, firmware: value.firmware_version };
}

export function clockAdvance(previous: DeviceSample, current: DeviceSample) {
  // Modulo works across genuine rollover without turning a reboot into 49 days.
  const millis = (current.t_ms - previous.t_ms) >>> 0;
  const sequence = (current.seq - previous.seq) >>> 0;
  // A larger device gap is a capture continuity break regardless of cause.
  return sequence && sequence < 0x80000000 && millis <= 10000
    ? { millis, missed: sequence - 1 } : null;
}

export class JsonLines {
  private text = "";
  private discard = false;
  push(chunk: string) {
    const lines: string[] = [];
    let dropped = 0;
    for (const c of chunk) {
      if (c === "\n") {
        if (this.discard) ++dropped;
        else if (this.text.trim()) lines.push(this.text.replace(/\r$/, ""));
        this.text = "";
        this.discard = false;
      } else if (!this.discard) {
        if (this.text.length === MAX_RX_LINE) { this.text = ""; this.discard = true; }
        else this.text += c;
      }
    }
    return { lines, dropped };
  }
  unfinished() { return this.discard || this.text.length > 0; }
}
export type Summary = { mean: number; sd: number; min: number; max: number; count: number };
export function describe(raw: number[]): Summary {
  if (raw.length < 2) throw new Error("At least two independent conversions are required.");
  const mean = raw.reduce((a, b) => a + b, 0) / raw.length;
  return { mean, sd: Math.sqrt(raw.reduce((a, b) => a + (b - mean) ** 2, 0) / (raw.length - 1)),
    min: Math.min(...raw), max: Math.max(...raw), count: raw.length };
}
export type Calibration = {
  zero: Summary; loaded: Summary; referenceMassKg: number; countsPerKg: number; id: string; createdAt: string;
};
export function calibrate(zero: Summary, loaded: Summary, kg: number): Calibration {
  const change = loaded.mean - zero.mean;
  if (!Number.isFinite(kg) || kg <= 0 || !Number.isFinite(change / kg) ||
      Math.abs(change) <= 10 * Math.max(1, zero.sd, loaded.sd))
    throw new Error("Reference change is too small relative to noise. Check the bridge, loading and settling.");
  return { zero, loaded, referenceMassKg: kg, countsPerKg: change / kg, id: crypto.randomUUID(), createdAt: new Date().toISOString() };
}
export type Profile = {
  sensorIds: Record<Channel, string>; calibrations: Record<Channel, Calibration | null>;
  mmPerEncoderRev: string; sign: 1 | -1;
};
export function emptyProfile(): Profile {
  return { sensorIds: { left: "", right: "" }, calibrations: { left: null, right: null }, mmPerEncoderRev: "", sign: 1 };
}
export function profileKey(id: string) { return "styrkeanalyse-loadrig-v2-" + id; }
export function getProfile(id: string): Profile {
  const fallback = emptyProfile();
  try {
    const v: unknown = JSON.parse(localStorage.getItem(profileKey(id)) ?? "null");
    if (!isObject(v) || !isObject(v.sensorIds) || !isObject(v.calibrations)) return fallback;
    for (const side of ["left", "right"] as const) {
      if (typeof v.sensorIds[side] === "string") fallback.sensorIds[side] = v.sensorIds[side].slice(0, 64);
      const c = v.calibrations[side];
      if (isObject(c) && isObject(c.zero) && isObject(c.loaded) &&
          typeof c.zero.mean === "number" && Number.isFinite(c.zero.mean) &&
          typeof c.countsPerKg === "number" && Number.isFinite(c.countsPerKg) && c.countsPerKg !== 0)
        fallback.calibrations[side] = c as Calibration;
    }
    if (typeof v.mmPerEncoderRev === "string") fallback.mmPerEncoderRev = v.mmPerEncoderRev;
    fallback.sign = v.sign === -1 ? -1 : 1;
    return fallback;
  } catch { return fallback; }
}
export function positive(value: string) {
  const x = Number(value);
  return x > 0 && Number.isFinite(x) ? x : null;
}
export function currentForce(sample: DeviceSample, channel: Channel, calibration: Calibration | null, zeroRaw: number | null) {
  if (!sample[`${channel}_valid`] || sample[`${channel}_age_ms`] > ADC_STALE_MS || !calibration || zeroRaw === null) return null;
  const force = (sample[`${channel}_raw`] - zeroRaw) / calibration.countsPerKg * GRAVITY_M_S2;
  return Number.isFinite(force) ? force : null;
}
export function pairedForces(
  sample: DeviceSample, calibrations: Profile["calibrations"], zero: Record<Channel, number | null>, maxSkewMs: number,
) {
  const left = currentForce(sample, "left", calibrations.left, zero.left);
  const right = currentForce(sample, "right", calibrations.right, zero.right);
  // Ages remain comparable even when the device millisecond clock wraps.
  const skew = Math.abs(sample.left_age_ms - sample.right_age_ms);
  const total = left !== null && right !== null && skew <= maxSkewMs && (sample.left_new || sample.right_new)
    ? left + right : null;
  return {left, right, total};
}
export interface CaptureContext {
  id: string; deviceId: string; firmware: string; startedAt: string;
  profile: Profile; zero: Record<Channel, number | null>; pairSkewMs: number;
}
export type CaptureFrame = { line: string; elapsedMs: number | null; sample: DeviceSample | null };
export type CaptureMeta = {
  context: CaptureContext; status: "recording" | "completed" | "incomplete";
  reason: string; frames: number; malformed: number; missed: number;
  // Optional for captures already stored by the earlier protocol-2 browser.
  tx_drops?: number; format_faults?: number; storage_failures?: number;
};

export function captureHasKnownLoss(meta: CaptureMeta) {
  return Boolean(meta.missed || meta.malformed || meta.tx_drops || meta.format_faults || meta.storage_failures);
}

export function deviceLossSince(previous: DeviceSample, current: DeviceSample) {
  return { tx_drops:(current.tx_dropped - previous.tx_dropped) >>> 0,
    format_faults:(current.format_faults - previous.format_faults) >>> 0 };
}

function csvCell(x: unknown) { return '"' + String(x ?? "").replaceAll('"', '""') + '"'; }
export const captureColumns = [
  "time_s","device_time_ms","sequence","left_raw","right_raw","left_t_ms","right_t_ms","left_valid","right_valid",
  "left_new","right_new","left_force_n","right_force_n","pair_skew_ms","force_total_n_estimate",
  "encoder_raw","encoder_t_ms","position_valid","encoder_reference","encoder_delta_counts","crosshead_position_mm_estimate",
  "lower_endstop_open","lower_endstop_stable","lower_endstop_edges",
  "left_index","right_index","tx_dropped","format_faults","raw_json",
];
export function captureCsv(rows: CaptureFrame[], c: CaptureContext) {
  const output = [captureColumns.map(csvCell).join(",")];
  const mm = positive(c.profile.mmPerEncoderRev);
  for (const row of rows) {
    if (!row.sample || row.elapsedMs === null) continue;
    const s = row.sample;
    const {left:l, right:r, total:paired} = pairedForces(s, c.profile.calibrations, c.zero, c.pairSkewMs);
    const skew = Math.abs(s.left_age_ms - s.right_age_ms);
    const travel = mm !== null && s.position_valid && ((s.t_ms - s.encoder_t_ms) >>> 0) <= ENCODER_STALE_MS
      ? s.encoder_delta_counts * c.profile.sign * mm / COUNTS_PER_REVOLUTION : null;
    output.push([row.elapsedMs / 1000,s.t_ms,s.seq,s.left_raw,s.right_raw,s.left_t_ms,s.right_t_ms,s.left_valid,s.right_valid,
      s.left_new,s.right_new,l,r,skew,paired,s.encoder_raw,s.encoder_t_ms,s.position_valid,s.encoder_reference,
      s.encoder_delta_counts,travel,s.lower_endstop_open,s.lower_endstop_stable,s.lower_endstop_edges,s.left_index,s.right_index,s.tx_dropped,s.format_faults,row.line].map(csvCell).join(","));
  }
  return output.join("\r\n") + "\r\n";
}
