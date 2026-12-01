import exampleCsv from "../../../examples/flexure/golden.csv?raw";
import exampleJson from "../../../examples/flexure/golden.json?raw";
import type { RunnerJobEnvelope } from "./runnerClient";
export { parseEntryNumber } from "./numberEntry";

export const MAX_SOURCE_BYTES = 24 * 1024 ** 2;
export const MAX_METADATA_BYTES = 128 * 1024;
export const RUN_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const SHA256 = /^[0-9a-f]{64}$/;

export type Draft = Record<string, unknown>;
export type Origin = "synthetic" | "laboratory";
export type Orientation = "flat" | "upright";
export const displacementNames = {
  direct: "Direct midspan displacement",
  corrected_crosshead: "Compliance-corrected crosshead displacement",
  force_only: "Force only",
};

export interface FlexurePoint {
  row: number;
  time_s: number | null;
  force_n: number | null;
  deflection_mm: number | null;
  direct_mm?: number | null;
  crosshead_mm?: number | null;
}

export interface FlexureMetric {
  value: number | null;
  unit: string;
  reason: string | null;
  rows: number[];
}

export interface FlexureMetadata extends Draft {
  specimen_id: string;
  configuration_id: string;
  campaign_id: string;
  print_run_id: string;
  raw_run_id: string;
  source_origin: Origin;
  orientation: Orientation;
  protocol_id: string;
  protocol_version: string;
  span_mm: number;
  width_mm: number;
  depth_mm: number;
  machine: Draft & {
    displacement_method: keyof typeof displacementNames;
    displacement_reference: string;
  };
  window: Draft & { loading_start_row: number; loading_end_row: number };
}

export interface FlexureResult {
  schema_version: 1;
  operation: "flexural";
  reducer_version?: string;
  processing_id: string;
  raw_sha256: string;
  metadata: FlexureMetadata;
  metrics: Record<string, FlexureMetric>;
  trace: FlexurePoint[];
  quality_flags: string[];
  exclusion_reason?: string | null;
  zero?: { origin_row: number; tare_row: number | null; contact_row: number };
  endpoints?: { stop_reason: string };
  conventional_target_mm?: number;
  chord_targets_mm?: [number, number];
}

export interface FlexureRun {
  id: string;
  createdAt: string;
  sourceName: string | null;
  metadataName?: string;
  jobId?: string;
  gitCommit?: string;
  imageDigest?: string;
  result: FlexureResult;
}

export interface FlexureRunSummary {
  id: string;
  created_at: string;
  status: "failed" | "succeeded";
  error?: string | null;
  source_filename?: string | null;
  specimen_id?: string | null;
  campaign_id?: string | null;
  configuration_id?: string | null;
  orientation?: Orientation | null;
  source_origin?: Origin | null;
}

export interface Preflight {
  sample_count: number;
  loading_samples: number;
  preview: FlexurePoint[];
  zero: { origin_row: number; contact_row: number };
  displacement_reason: string | null;
}

export function isRecord(value: unknown): value is Draft {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function sourceLabel(origin?: Origin | null): string {
  return origin === "synthetic" ? "Synthetic test data" : origin === "laboratory" ? "Laboratory data" : "Origin unavailable";
}

export function numberLabel(value: number | null | undefined): string {
  return value == null ? "—" : value.toLocaleString("en-GB", { maximumSignificantDigits: 6 });
}

export function formatDate(timestamp?: string | null): string {
  return timestamp ? new Date(timestamp).toLocaleString("en-GB") : "—";
}

export function decodeRun(payload: RunnerJobEnvelope): FlexureRun {
  const record = payload.run;
  const result = payload.result;
  if (!record || !RUN_ID.test(record.id) || !result ||
      result.operation !== "flexural" || result.schema_version !== 1 ||
      typeof result.raw_sha256 !== "string" || !SHA256.test(result.raw_sha256) ||
      typeof result.processing_id !== "string" || !SHA256.test(result.processing_id) ||
      !isRecord(result.metadata) || !isRecord(result.metadata.window) ||
      !isRecord(result.metadata.machine) || !isRecord(result.metrics) ||
      !Array.isArray(result.trace) || !Array.isArray(result.quality_flags)) {
    throw new Error("This run has no readable flexure result. Check the run ID or runner storage.");
  }
  const storedSource = record.input_artifacts?.[0]?.sha256;
  if (storedSource && storedSource !== result.raw_sha256) {
    throw new Error("The result source hash does not match the immutable run.");
  }
  return {
    id: record.id,
    createdAt: record.created_at,
    sourceName: payload.source_filename ?? null,
    jobId: payload.job?.id,
    gitCommit: record.stages?.[0]?.git_commit,
    imageDigest: record.stages?.[0]?.image_digest,
    result: result as unknown as FlexureResult,
  };
}

export const metricLabels: Record<string, string> = {
  peak_force_n: "Observed peak force",
  peak_moment_n_mm: "Observed peak moment",
  peak_nominal_stress_mpa: "Observed peak nominal stress",
  break_force_n: "Force at documented break",
  break_moment_n_mm: "Moment at documented break",
  break_stress_mpa: "Nominal stress at break",
  conventional_force_n: "Force at conventional deflection",
  conventional_moment_n_mm: "Moment at conventional deflection",
  conventional_stress_mpa: "Nominal stress at conventional deflection",
  flexural_strength_mpa: "Qualified flexural strength (nominal)",
  slope_n_per_mm: "Chord stiffness",
  rigidity_n_mm2: "Apparent bending rigidity",
  modulus_mpa: "Apparent flexural modulus",
};

const reasons: Record<string, string> = {
  endpoint_not_observed: "This endpoint was unavailable in the declared loading window.",
  peak_capture_unverified: "Sampling evidence for capture of the force peak is missing. Add the applicable sampling record before qualifying a laboratory peak.",
  material_peak_not_confirmed: "The peak lacks the documented break or force-drop evidence required by the protocol.",
  missing_displacement_calibration: "The displacement calibration reference is missing.",
  missing_force_calibration: "The force calibration reference is missing.",
  missing_fixture_compliance_evidence: "Crosshead correction lacks the applicable fixture compliance evidence.",
  missing_deflection_origin: "The declared displacement origin has no usable displacement or force.",
  force_only: "The declared measurement method supports force and time only.",
  sparse_gross_section_nominal_stress: "Stress uses the gross specimen section and is a nominal response for this sparse print.",
  rig_fault: "The run was excluded because of a rig fault.",
  excluded: "The run was excluded by its metadata.",
};

export function explainReason(code: string | null | undefined): string {
  if (!code) return "Available";
  return reasons[code] ?? (code.replaceAll("_", " ") + ".");
}

export function newMetadata(): Draft {
  return {
    schema_version: 1,
    test_type: "flexural",
    source_origin: "laboratory",
    orientation: "flat",
    profile: "dense",
    csv: { encoding: "utf-8-sig", delimiter: ",", decimal: ".", header_line: 1, time_unit: "s",
      force_unit: "N", compression: "positive", displacement_unit: "mm", downward: "positive" },
    machine: { displacement_method: "direct" },
    window: {},
  };
}

export function syntheticExample(): { source: File; metadata: Draft; metadataName: string } {
  return {
    source: new File([exampleCsv], "golden.csv", { type: "text/csv" }),
    metadata: parseMetadata(exampleJson),
    metadataName: "golden.json",
  };
}

export function parseMetadata(text: string): Draft {
  let value: unknown;
  try { value = JSON.parse(text); }
  catch { throw new Error("Choose a valid JSON metadata file or edit the metadata below."); }
  if (!isRecord(value) || value.test_type !== "flexural" || value.schema_version !== 1) {
    throw new Error("The metadata must declare a flexural test and schema version 1.");
  }
  return value;
}

export function draftValue(draft: Draft, path: string): unknown {
  const [parent, key] = path.split(".");
  if (!key) return draft[parent];
  const section = draft[parent];
  return isRecord(section) ? section[key] : undefined;
}

export function editDraft(draft: Draft, path: string, value: unknown): Draft {
  const [parent, key] = path.split(".");
  if (!key) return { ...draft, [parent]: value };
  const section = draft[parent];
  return { ...draft, [parent]: { ...(isRecord(section) ? section : {}), [key]: value } };
}

export function csvCell(value: unknown): string {
  return '"' + String(value ?? "").replaceAll('"', '""') + '"';
}
