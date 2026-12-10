export const STORAGE_KEY = "styrkeanalyse-blackpill-profile-v1";
export const CALIBRATION_SAMPLES = 10;
export const MAX_CAPTURE_SAMPLES = 50000;
export const MAX_MOVE_STEPS = 2000;
export const MAX_STEP_RATE_SPS = 300;
export const MAX_MOVE_DURATION_MS = 5000;
export const COUNTS_PER_REVOLUTION = 4096;
export const GRAVITY_M_S2 = 9.80665;

export type Channel = "left" | "right";
export type PortLike = {
  readable: ReadableStream<Uint8Array> | null;
  writable: WritableStream<Uint8Array> | null;
  open(options: { baudRate: number }): Promise<void>;
  setSignals(signals: { dataTerminalReady?: boolean }): Promise<void>;
  close(): Promise<void>;
};
export type SerialApi = { requestPort(): Promise<PortLike> };
export type SerialNavigator = Navigator & { serial?: SerialApi };

export interface ChannelCalibration {
  zeroRaw: number | null;
  loadedRaw: number | null;
  referenceMassKg: number | null;
  countsPerKg: number | null;
  calibrationId: string | null;
  createdAt: string | null;
}

export interface DeviceConfig {
  calibrations: Record<Channel, ChannelCalibration>;
  referenceMassKg: string;
  screwPitchMmPerRev: string;
  encoderSign: 1 | -1;
  jogSteps: string;
  jogRateSps: string;
}

export interface DeviceSample {
  seq: number;
  t_ms: number;
  left_t_ms: number;
  right_t_ms: number;
  left_new: boolean;
  right_new: boolean;
  left_age_ms: number;
  right_age_ms: number;
  left_raw: number;
  right_raw: number;
  encoder_ok: boolean;
  position_valid: boolean;
  encoder_raw: number;
  encoder_delta_counts: number;
  driver_armed: boolean;
  moving: boolean;
  remaining_steps: number;
}

export interface CaptureContext {
  calibrations: Record<Channel, ChannelCalibration>;
  zeroRaw: Record<Channel, number | null>;
  screwPitchMmPerRev: number | null;
  encoderSign: 1 | -1;
}

export interface CapturedSample {
  sample: DeviceSample;
  rawLine: string;
}

export interface CaptureWaiter {
  channel: Channel;
  remaining: number;
  total: number;
  timer: number;
  resolve: (average: number) => void;
  reject: (error: Error) => void;
}

export interface Props {
  download: (name: string, body: string, mime: string) => void;
}

export function emptyCalibration(): ChannelCalibration {
  return { zeroRaw: null, loadedRaw: null, referenceMassKg: null, countsPerKg: null, calibrationId: null, createdAt: null };
}

export function defaultConfig(): DeviceConfig {
  return {
    calibrations: { left: emptyCalibration(), right: emptyCalibration() },
    referenceMassKg: "1.000",
    screwPitchMmPerRev: "",
    encoderSign: 1,
    jogSteps: "100",
    jogRateSps: "100",
  };
}

export function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function storedCalibration(value: unknown): ChannelCalibration {
  const result = emptyCalibration();
  if (!isObject(value)) return result;
  const finite = (key: string) => typeof value[key] === "number" && Number.isFinite(value[key]) ? value[key] as number : null;
  return {
    zeroRaw: finite("zeroRaw"),
    loadedRaw: finite("loadedRaw"),
    referenceMassKg: finite("referenceMassKg"),
    countsPerKg: finite("countsPerKg"),
    calibrationId: typeof value.calibrationId === "string" ? value.calibrationId : null,
    createdAt: typeof value.createdAt === "string" ? value.createdAt : null,
  };
}

export function readConfig(): DeviceConfig {
  const fallback = defaultConfig();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return fallback;
    const value: unknown = JSON.parse(raw);
    if (!isObject(value)) return fallback;
    const calibrations = isObject(value.calibrations) ? value.calibrations : {};
    const text = (key: string, defaultValue: string) => typeof value[key] === "string" ? value[key] as string : defaultValue;
    return {
      calibrations: { left: storedCalibration(calibrations.left), right: storedCalibration(calibrations.right) },
      referenceMassKg: text("referenceMassKg", fallback.referenceMassKg),
      screwPitchMmPerRev: text("screwPitchMmPerRev", fallback.screwPitchMmPerRev),
      encoderSign: value.encoderSign === -1 ? -1 : 1,
      jogSteps: text("jogSteps", fallback.jogSteps),
      jogRateSps: text("jogRateSps", fallback.jogRateSps),
    };
  } catch {
    return fallback;
  }
}

export function finiteNumber(value: string): number | null {
  const parsed = Number(value);
  return value.trim() !== "" && Number.isFinite(parsed) ? parsed : null;
}

export function csvCell(value: unknown): string {
  return `"${String(value ?? "").replaceAll('"', '""')}"`;
}

export function parseSample(value: Record<string, unknown>): DeviceSample | null {
  const numericFields = ["seq", "t_ms", "left_t_ms", "right_t_ms", "left_age_ms", "right_age_ms", "left_raw", "right_raw", "encoder_raw", "encoder_delta_counts", "remaining_steps"];
  if (numericFields.some((key) => typeof value[key] !== "number" || !Number.isFinite(value[key]))) return null;
  return {
    seq: value.seq as number,
    t_ms: value.t_ms as number,
    left_t_ms: value.left_t_ms as number,
    right_t_ms: value.right_t_ms as number,
    left_new: value.left_new === true,
    right_new: value.right_new === true,
    left_age_ms: value.left_age_ms as number,
    right_age_ms: value.right_age_ms as number,
    left_raw: value.left_raw as number,
    right_raw: value.right_raw as number,
    encoder_ok: value.encoder_ok === true,
    position_valid: value.position_valid === true,
    encoder_raw: value.encoder_raw as number,
    encoder_delta_counts: value.encoder_delta_counts as number,
    driver_armed: value.driver_armed === true,
    moving: value.moving === true,
    remaining_steps: value.remaining_steps as number,
  };
}

export function currentKg(sample: DeviceSample | null, channel: Channel, calibration: ChannelCalibration, zeroRaw: number | null): number | null {
  if (!sample || calibration.countsPerKg === null || calibration.countsPerKg === 0 || zeroRaw === null) return null;
  const age = channel === "left" ? sample.left_age_ms : sample.right_age_ms;
  if (age > 250) return null;
  const raw = channel === "left" ? sample.left_raw : sample.right_raw;
  return (raw - zeroRaw) / calibration.countsPerKg;
}

export function captureCsv(rows: CapturedSample[], context: CaptureContext): string {
  const header = [
    "time_s", "device_time_ms", "sequence", "left_raw", "right_raw", "left_new", "right_new",
    "left_age_ms", "right_age_ms", "left_force_n", "right_force_n", "force_total_n",
    "encoder_ok", "encoder_position_valid", "encoder_raw", "encoder_delta_counts",
    "crosshead_position_mm", "driver_armed", "moving", "remaining_steps",
    "left_session_zero_raw", "right_session_zero_raw",
    "left_calibration_zero_raw", "right_calibration_zero_raw",
    "left_loaded_raw", "right_loaded_raw", "left_reference_mass_kg", "right_reference_mass_kg",
    "left_counts_per_kg", "right_counts_per_kg", "left_calibration_id", "right_calibration_id",
    "left_calibration_created_at", "right_calibration_created_at", "screw_pitch_mm_per_rev", "encoder_sign", "raw_json",
  ];
  const originMs = rows[0]?.sample.t_ms ?? 0;
  const data = rows.map(({ sample, rawLine }) => {
    const leftKg = currentKg(sample, "left", context.calibrations.left, context.zeroRaw.left);
    const rightKg = currentKg(sample, "right", context.calibrations.right, context.zeroRaw.right);
    const leftForce = leftKg === null ? null : leftKg * GRAVITY_M_S2;
    const rightForce = rightKg === null ? null : rightKg * GRAVITY_M_S2;
    const totalForce = leftForce === null || rightForce === null ? null : leftForce + rightForce;
    const crosshead = context.screwPitchMmPerRev === null || !sample.position_valid
      ? null
      : sample.encoder_delta_counts * context.encoderSign * context.screwPitchMmPerRev / COUNTS_PER_REVOLUTION;
    const cells: unknown[] = [
      ((sample.t_ms - originMs) >>> 0) / 1000, sample.t_ms, sample.seq, sample.left_raw, sample.right_raw,
      sample.left_new, sample.right_new, sample.left_age_ms, sample.right_age_ms,
      leftForce, rightForce, totalForce, sample.encoder_ok, sample.position_valid, sample.encoder_raw,
      sample.encoder_delta_counts, crosshead, sample.driver_armed, sample.moving, sample.remaining_steps,
      context.zeroRaw.left, context.zeroRaw.right,
      context.calibrations.left.zeroRaw, context.calibrations.right.zeroRaw,
      context.calibrations.left.loadedRaw, context.calibrations.right.loadedRaw,
      context.calibrations.left.referenceMassKg, context.calibrations.right.referenceMassKg,
      context.calibrations.left.countsPerKg, context.calibrations.right.countsPerKg,
      context.calibrations.left.calibrationId, context.calibrations.right.calibrationId,
      context.calibrations.left.createdAt, context.calibrations.right.createdAt,
      context.screwPitchMmPerRev, context.encoderSign, rawLine,
    ];
    return cells.map(csvCell).join(",");
  });
  return [header.map(csvCell).join(","), ...data].join("\r\n") + "\r\n";
}
