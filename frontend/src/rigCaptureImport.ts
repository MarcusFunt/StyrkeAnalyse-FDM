import { captureCsv, clockAdvance, deviceLossSince, isObject, MAX_PAIR_SKEW_MS, pairedForces, parseHello, parseSample,
  type CaptureContext, type CaptureFrame, type DeviceSample } from "./flexureDeviceModel";
import { editDraft, MAX_SOURCE_BYTES, newMetadata, type Draft } from "./lib/flexure";

export const RIG_CAPTURE_MEDIA_TYPE = "application/vnd.styrkeanalyse.rig-capture+json";
export const MAX_RIG_CAPTURE_BYTES = 20 * 1024 * 1024;
const lossKeys = ["missed", "malformed", "tx_drops", "format_faults", "storage_failures"] as const;
const nonnegative = (x: unknown) => typeof x === "number" && Number.isSafeInteger(x) && x >= 0;
const finite = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);

export type RigImport = {
  original: File; source: File; sha: string; rawSha: string; captureId: string; deviceId: string;
  total: number; pairs: number; incomplete: boolean; reason: string;
  frozen: Array<{side: "left" | "right"; sensor: string; calibration: string; countsPerKg: number | null; tare: number | null}>;
  loss: Record<(typeof lossKeys)[number], number>;
};

export async function inspectRigCapture(file: File, hash: (bytes: ArrayBuffer) => Promise<string>): Promise<RigImport> {
  if (!file.size || file.size > MAX_RIG_CAPTURE_BYTES) throw Error("Choose a non-empty rig capture JSON up to 20 MiB.");
  const bytes = await file.arrayBuffer();
  const sha = await hash(bytes);
  const bundle: unknown = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(bytes));
  if (!isObject(bundle) || bundle.schema_version !== 2 || bundle.experimental_status !== "draft_raw_capture"
      || (bundle.status !== "completed" && bundle.status !== "incomplete") || typeof bundle.raw_jsonl !== "string"
      || typeof bundle.csv !== "string" || !nonnegative(bundle.frames_committed) || !nonnegative(bundle.frames)
      || typeof bundle.stored_indices_contiguous !== "boolean" || lossKeys.some(key => !nonnegative(bundle[key] ?? 0)))
    throw Error("Not a finished protocol-2 Black Pill rig capture bundle.");
  const rawSha = await hash(new TextEncoder().encode(bundle.raw_jsonl).buffer);
  if (rawSha !== bundle.raw_jsonl_sha256) throw Error("Original rig capture JSONL does not match its stored SHA-256.");
  const c = bundle.context;
  if (!isObject(c) || typeof c.id !== "string" || !/^[a-zA-Z0-9._-]{1,128}$/.test(c.id)
      || typeof c.deviceId !== "string" || !/^[0-9a-f]{24}$/.test(c.deviceId)
      || !nonnegative(c.pairSkewMs) || Number(c.pairSkewMs) > MAX_PAIR_SKEW_MS || !isObject(c.zero)
      || !isObject(c.profile) || !isObject(c.profile.calibrations) || typeof c.profile.mmPerEncoderRev !== "string"
      || ![1,-1].includes(c.profile.sign as number))
    throw Error("Capture context is missing or does not declare valid strict pairing.");
  const zero = c.zero;
  const calibrations = c.profile.calibrations;
  for (const side of ["left","right"] as const) {
    const cal = calibrations[side];
    if ((zero[side] !== null && !finite(zero[side])) || (cal !== null &&
        (!isObject(cal) || !finite(cal.countsPerKg) || cal.countsPerKg === 0)))
      throw Error("Capture has invalid frozen force calibration or tare.");
  }
  const context = c as unknown as CaptureContext;
  const frames: CaptureFrame[] = [];
  let previous: DeviceSample | null = null;
  let elapsed = 0, pairs = 0, total = 0, observedLoss = false;
  const lines = bundle.raw_jsonl ? bundle.raw_jsonl.replace(/\n$/, "").split("\n") : [];
  if (lines.length !== bundle.frames_committed) throw Error("Committed frame count does not match the retained JSONL.");
  for (const line of lines) {
    let candidate: unknown;
    try { candidate = JSON.parse(line); } catch { candidate = null; }
    const sample = isObject(candidate) && candidate.type === "sample" ? parseSample(candidate) : null;
    if (!sample) {
      const hello = isObject(candidate) && candidate.type === "hello" ? parseHello(candidate) : null;
      if (!hello || hello.id !== context.deviceId || hello.firmware !== context.firmware) observedLoss = true;
      frames.push({line, sample:null, elapsedMs:null});
      continue;
    }
    if (previous) {
      const advance = clockAdvance(previous, sample);
      if (!advance || !advance.millis || previous.encoder_reference !== sample.encoder_reference)
        throw Error("Capture timing/reference is interrupted. Keep the original bundle; this timeline cannot be reduced safely.");
      const loss = deviceLossSince(previous, sample);
      observedLoss ||= Boolean(advance.missed || loss.tx_drops || loss.format_faults);
      elapsed += advance.millis;
    }
    previous = sample;
    frames.push({line, sample, elapsedMs:elapsed});
    ++total;
    const {total:force} = pairedForces(sample,context.profile.calibrations,context.zero,context.pairSkewMs);
    if (finite(force)) ++pairs;
  }
  const csv = captureCsv(frames, context);
  if (csv !== bundle.csv) throw Error("The recorded CSV disagrees with the strict trace rebuilt from the retained frames.");
  const source = new File([csv], `loadrig-${context.id}-strict.csv`,{type:"text/csv"});
  if (source.size > MAX_SOURCE_BYTES) throw Error("The derived strict CSV exceeds the 24 MiB analysis limit.");
  return {original:file, source, sha, rawSha, captureId:context.id, deviceId:context.deviceId, pairs, total,
    incomplete:bundle.status === "incomplete" || bundle.frames !== bundle.frames_committed || !bundle.stored_indices_contiguous
      || observedLoss || lossKeys.some(key => Boolean(bundle[key])),
    reason:typeof bundle.reason === "string" ? bundle.reason : "",
    frozen:(["left","right"] as const).map(side => {
      const sensor = context.profile.sensorIds?.[side];
      const calibration = context.profile.calibrations[side];
      return {side, sensor:typeof sensor === "string" ? sensor : "",
        calibration:typeof calibration?.id === "string" ? calibration.id : "",
        countsPerKg:calibration?.countsPerKg ?? null, tare:context.zero[side]};
    }),
    loss:{missed:Number(bundle.missed ?? 0),malformed:Number(bundle.malformed ?? 0),tx_drops:Number(bundle.tx_drops ?? 0),
      format_faults:Number(bundle.format_faults ?? 0),storage_failures:Number(bundle.storage_failures ?? 0)}};

}

export const rigSourceLocation = (capture: RigImport) => `rig-capture SHA-256 ${capture.sha}; raw JSONL SHA-256 ${capture.rawSha}`;
const lockedFields = (capture: RigImport): Record<string, unknown> => ({
  "source_location":rigSourceLocation(capture), "source_record_id":capture.captureId, "evidence_type":"raw_measurement",
  "machine.instrument_id":capture.deviceId, "machine.displacement_method":"force_only",
  "machine.displacement_reference":"Force only; shaft travel is not specimen deflection",
  "csv.encoding":"utf-8-sig", "csv.delimiter":",", "csv.decimal":".", "csv.header_line":1, "csv.unit_row":null,
  "csv.time_column":"time_s", "csv.time_unit":"s", "csv.force_column":"force_total_n_estimate", "csv.force_unit":"N",
  "csv.direct_column":null, "csv.crosshead_column":null,
  ...(capture.incomplete ? {exclusion_reason:"incomplete_rig_capture"} : {}),
});
export function isRigFieldLocked(capture: RigImport, key: string) { return Object.hasOwn(lockedFields(capture), key); }
export function applyRigMetadata(draft: Draft, capture: RigImport) {
  return Object.entries(lockedFields(capture)).reduce((updated,[key,value]) => editDraft(updated,key,value),draft);
}
export function newRigMetadata(capture: RigImport) {
  return applyRigMetadata({...newMetadata(), source_origin:"", orientation:"", profile:""},capture);
}
