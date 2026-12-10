export const GRAVITY_M_S2 = 9.80665;
export const COUNTS_PER_REVOLUTION = 4096;
export const CALIBRATION_SAMPLES = 10;
export const MAX_CAPTURE_SAMPLES = 50_000;
// Raw JSONL as UTF-8 once JSON-escaped. Bundle capacity reserves space for
// metadata, aligned diagnostic CSV and recovered frame indices.
export const MAX_CAPTURE_RAW_BYTES = 31 * 1024 * 1024;
export const MAX_RIG_CAPTURE_BYTES = 40 * 1024 * 1024;
export const MAX_RIG_TRACE_BYTES = 6 * 1024 * 1024;
const captureEncoder = new TextEncoder();
export const captureRawLineCost = (line: string) => captureEncoder.encode(JSON.stringify(line)).byteLength;
export function captureCapacity(frames: number, rawBytes: number) {
  return Math.max(frames / MAX_CAPTURE_SAMPLES, rawBytes / MAX_CAPTURE_RAW_BYTES);
}
export function captureFits(frames: number, rawBytes: number) {
  return frames <= MAX_CAPTURE_SAMPLES && rawBytes <= MAX_CAPTURE_RAW_BYTES;
}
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
export type CaptureFrame = { line: string; elapsedMs: number | null; sample: DeviceSample | null; hostElapsedMs?: number };
export type CaptureMeta = {
  context: CaptureContext; status: "recording" | "completed" | "incomplete";
  reason: string; frames: number; malformed: number; missed: number;
  // Optional for captures already stored by the earlier protocol-2 browser.
  tx_drops?: number; format_faults?: number; storage_failures?: number; hostDurationMs?: number;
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

// Keep each sample in acquisition order, including ties on the millisecond
// clock. raw_frame_index is zero-based in the retained JSONL (not CSV row).
export const strictRigColumns = ["time_s","device_time_ms","sequence","raw_frame_index","force_total_n_estimate"];
export function strictRigCsv(rows: readonly CaptureFrame[], c: CaptureContext) {
  const output = [strictRigColumns.map(csvCell).join(",")];
  rows.forEach((row, i) => {
    if (!row.sample || row.elapsedMs === null) return;
    const {total} = pairedForces(row.sample,c.profile.calibrations,c.zero,c.pairSkewMs);
    output.push([row.elapsedMs/1000,row.sample.t_ms,row.sample.seq,i,total].map(csvCell).join(","));
  });
  return output.join("\r\n") + "\r\n";
}

// A bounded, delayed display estimate, not a reconstruction of missed peaks.
// The raw/strict-pair CSV is never changed by this analysis.
const TREND_MAX_RIGHT_BRACKET_MS = 125;
type AlignmentFrame = {sample:DeviceSample|null; elapsedMs:number|null; breakBefore?:boolean; line?:string};
type ForceKnot = {t:number; force:number; index:number};
export type AlignedForce = {
  elapsedMs:number; forceN:number; rightBracketMs:number; segment:number;
  leftIndex:number; rightBeforeIndex:number; rightAfterIndex:number;
};
export function alignedForceTrend(
  frames: readonly AlignmentFrame[], calibrations: Profile["calibrations"], zero: Record<Channel,number|null>,
) {
  const points: AlignedForce[] = [];
  let left:ForceKnot[] = [], right:ForceKnot[] = [];
  let prior:DeviceSample|null = null;
  let segment=0;
  let lastTime:number|null = null;

  function flush() {
    let j=0;
    for (const l of left) {
      while (j+1<right.length && right[j+1].t<l.t) ++j;
      const a=right[j], b=right[j+1];
      if (!a || !b || a.t>l.t || b.t<l.t || ((b.index-a.index)>>>0)!==1) continue;
      const dt=b.t-a.t;
      if (dt<=0 || dt>TREND_MAX_RIGHT_BRACKET_MS) continue;
      const forceN=l.force + a.force + (b.force-a.force)*(l.t-a.t)/dt;
      if (Number.isFinite(forceN)) points.push({elapsedMs:l.t,forceN,rightBracketMs:dt,segment,
        leftIndex:l.index,rightBeforeIndex:a.index,rightAfterIndex:b.index});
    }
    left=[]; right=[];
  }
  function cut(){ flush(); ++segment; prior=null; lastTime=null; }

  for (const frame of frames) {
    const s=frame.sample, t=frame.elapsedMs;
    if (!s || t===null) {
      // The firmware repeats the valid identity hello during healthy capture.
      try {
        const candidate:unknown=frame.line && JSON.parse(frame.line);
        if (!frame.breakBefore && isObject(candidate) && candidate.type==="hello" && parseHello(candidate)) continue;
      } catch { /* malformed input breaks the bracket */ }
      cut(); continue;
    }
    const l=currentForce(s,"left",calibrations.left,zero.left);
    const r=currentForce(s,"right",calibrations.right,zero.right);
    if (l===null || r===null) { cut(); continue; }
    if (frame.breakBefore || (prior && (
      clockAdvance(prior,s)?.missed!==0 ||
      s.left_faults!==prior.left_faults || s.right_faults!==prior.right_faults ||
      s.tx_dropped!==prior.tx_dropped || s.format_faults!==prior.format_faults ||
      ((s.left_index-prior.left_index)>>>0)>1 || ((s.right_index-prior.right_index)>>>0)>1
    ))) cut();
    if (s.left_new && left.at(-1)?.index!==s.left_index)
      left.push({t:t-s.left_age_ms,force:l,index:s.left_index});
    if (s.right_new && right.at(-1)?.index!==s.right_index)
      right.push({t:t-s.right_age_ms,force:r,index:s.right_index});
    prior=s; lastTime=t;
  }
  flush();
  const end=points.at(-1);
  const latest=end && lastTime!==null && end.segment===segment && lastTime-end.elapsedMs<=TREND_MAX_RIGHT_BRACKET_MS
    ? end : null;
  return {points,latest};
}

export function alignedTrendCsv(points: readonly AlignedForce[]) {
  return ["time_s,force_aligned_trend_n,right_bracket_ms,segment,left_index,right_before_index,right_after_index",
    ...points.map(p=>[p.elapsedMs/1000,p.forceN,p.rightBracketMs,p.segment,p.leftIndex,p.rightBeforeIndex,p.rightAfterIndex].join(",")),
  ].join("\r\n")+"\r\n";
}

function pairingWindow(start: number, end: number, pairs: readonly number[]) {
  const first = pairs[0], last = pairs.at(-1);
  const leading = first === undefined ? null : first - start;
  const trailing = last === undefined ? null : end - last;
  let between: number | null = null;
  for (let i=1;i<pairs.length;i++) between = Math.max(between ?? 0, pairs[i]-pairs[i-1]);
  return {leading,trailing,between,longest:leading === null || trailing === null
    ? end-start : Math.max(leading,trailing,between ?? 0)};
}

export function describePeakObservability(rows: readonly CaptureFrame[], c: CaptureContext, durationMs?: number) {
  let firstSample: number | null=null, lastSample: number | null=null;
  let observed_paired_max_n: number | null=null, eligible_frames=0;
  const devicePairs: number[] = [], receiptPairs: number[] = [];
  for (const {sample,elapsedMs,hostElapsedMs} of rows) {
    if (!sample || elapsedMs===null || !Number.isFinite(elapsedMs)) continue;
    firstSample=Math.min(firstSample ?? elapsedMs,elapsedMs);
    lastSample=Math.max(lastSample ?? elapsedMs,elapsedMs);
    if (sample.left_new || sample.right_new) ++eligible_frames;
    const {total}=pairedForces(sample,c.profile.calibrations,c.zero,c.pairSkewMs);
    if (total===null) continue;
    devicePairs.push(elapsedMs);
    if (hostElapsedMs !== undefined) receiptPairs.push(hostElapsedMs);
    observed_paired_max_n=observed_paired_max_n===null ? total : Math.max(observed_paired_max_n,total);
  }
  const device = firstSample===null || lastSample===null ? null
    : pairingWindow(firstSample,lastSample,devicePairs.sort((a,b)=>a-b));
  const hostDuration = durationMs!==undefined && Number.isFinite(durationMs) && durationMs>=0 ? durationMs : null;
  const host = hostDuration!==null && receiptPairs.length===devicePairs.length &&
    receiptPairs.every(t=>Number.isFinite(t) && t>=0 && t<=hostDuration)
    ? pairingWindow(0,hostDuration,receiptPairs.sort((a,b)=>a-b)) : null;
  return {peak_verified:false, eligible_frames, paired_samples:devicePairs.length, observed_paired_max_n,
    sample_span_ms:firstSample!==null && lastSample!==null ? lastSample-firstSample : null,
    max_paired_interval_ms:device?.between ?? null,
    leading_unpaired_ms:device?.leading ?? null, trailing_unpaired_ms:device?.trailing ?? null,
    max_uncovered_interval_ms:device?.longest ?? null,
    host_recording_duration_ms:hostDuration, host_time_to_first_pair_ms:host?.leading ?? null,
    host_time_after_last_pair_ms:host?.trailing ?? null, host_max_uncovered_interval_ms:host?.longest ?? null,
    note:"Sample span uses the device clock; recording edges use browser receipt time (not sensor time). Even short gaps or skew can hide the true peak."};
}
