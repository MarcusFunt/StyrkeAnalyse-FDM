import exampleCsv from "../../../examples/flexure/golden.csv?raw";
import exampleJson from "../../../examples/flexure/golden.json?raw";
import type { RunnerJobEnvelope } from "./runnerClient";
export { parseEntryNumber } from "./numberEntry";

export const MAX_SOURCE_BYTES = 24 * 1024 ** 2;
export const MAX_METADATA_BYTES = 128 * 1024;
export const RUN_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const SHA256 = /^[0-9a-f]{64}$/;

export type Draft = Record<string, unknown>;
export type Origin = "synthetic" | "laboratory" | "published";
export type Orientation = "flat" | "upright" | "unknown";
export const displacementNames = {
  direct: "Direct midspan displacement",
  corrected_crosshead: "Compliance-corrected crosshead displacement",
  force_only: "Force only",
  published_export: "Published source export displacement",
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
  window: Draft & { loading_start_row: number; loading_end_row: number; max_gap_s: number };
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
  rigCaptureSha?: string;
  metadataName?: string;
  jobId?: string;
  gitCommit?: string;
  imageDigest?: string;
  result: FlexureResult;
}

export function needsPeakWarning(result: Pick<FlexureResult, "metadata" | "quality_flags">): boolean {
  const { metadata, quality_flags: flags } = result;
  const rig = typeof metadata.source_location === "string" && metadata.source_location.startsWith("rig-capture SHA-256 ");
  return flags.includes("peak_capture_unverified") ||
    (!flags.includes("peak_capture_validation_attested") && (metadata.source_origin !== "synthetic" || rig));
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
  specimen_record_id?: string | null;
  study_id?: string | null;
  group_id?: string | null;
  evidence_type?: "raw_measurement" | "digitized_trace" | null;
  material_form?: "solid_fdm" | "modified_pla" | "injection_moulded" | "lattice" | "other" | "unknown" | null;
  geometry_basis?: string | null;
  width_mm?: number | null;
  depth_mm?: number | null;
  span_mm?: number | null;
  rate_mm_min?: number | null;
  print_run_id?: string | null;
  nozzle_diameter_mm?: number | null;
  layer_height_mm?: number | null;
  infill_percent?: number | null;
  infill_pattern?: string | null;
  wall_count?: number | null;
  top_layers?: number | null;
  bottom_layers?: number | null;
  nozzle_temperature_c?: number | null;
  bed_temperature_c?: number | null;
  print_speed_mm_s?: number | null;
  conditioning_id?: string | null;
  conditioning_temperature_c?: number | null;
  conditioning_relative_humidity_pct?: number | null;
  conditioning_duration_hours?: number | null;
  source_location?: string | null;
  source_record_id?: string | null;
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
  return origin === "synthetic" ? "Synthetic test data"
    : origin === "laboratory" ? "Laboratory data"
      : origin === "published" ? "Published reference data" : "Origin unavailable";
}

export function sourceTone(origin?: Origin | null): string {
  return origin === "synthetic" ? "origin-synthetic"
    : origin === "published" ? "origin-published" : "origin-laboratory";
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
  const rigCapture = record.input_artifacts?.find(item => item.media_type === "application/vnd.styrkeanalyse.rig-capture+json");
  return {
    id: record.id,
    rigCaptureSha: rigCapture && SHA256.test(rigCapture.sha256) ? rigCapture.sha256 : undefined,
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
  peak_capture_unverified: "Observed samples only: peak capture has not been validated. This value is withheld from qualified comparisons.",
  peak_capture_validation_attested: "Peak validation is operator-attested; review the independent report and its applicability. The software has not verified the report.",
  material_peak_not_confirmed: "The peak lacks the documented break or force-drop evidence required by the protocol.",
  missing_displacement_calibration: "The displacement calibration reference is missing.",
  missing_force_calibration: "The force calibration reference is missing.",
  missing_fixture_compliance_evidence: "Crosshead correction lacks the applicable fixture compliance evidence.",
  missing_deflection_origin: "The declared displacement origin has no usable displacement or force.",
  missing_installed_displacement_accuracy: "The installed displacement accuracy has no recorded value. Supply the verified change accuracy to evaluate this chord.",
  installed_displacement_error_exceeds_chord_budget: "The recorded displacement error exceeds the allowed chord error. Inspect the installed calibration and displacement reference.",
  chord_not_covered: "The loading trace did not cover both required chord deflections.",
  missing_or_interrupted_chord_samples: "Missing samples or irregular timing interrupt the chord. Inspect the source rows and gap limit.",
  displacement_reversal_in_chord: "The deflection reverses within the chord. Review the source loading window and displacement reference.",
  nonpositive_chord: "The chord has zero or negative measured stiffness. Review mapped signs and the declared window.",
  chord_force_outside_verified_range: "A chord sample lies outside the verified force interval. Review the force calibration and sampled chord rows.",
  insufficient_independent_chord_samples: "Too few independent samples lie within the chord. Inspect the recorded sample rate and time series.",
  chord_nonlinear_or_unstable: "Chord samples exceed the accepted residual limit. Check contact, seating and displacement noise.",
  incomplete_peak_force_or_deflection: "A gap in the force or deflection trace prevents qualification of the peak.",
  peak_outside_verified_deflection_limit: "The peak occurs beyond the verified conventional deflection limit.",
  peak_force_outside_verified_range: "The peak lies outside the verified force interval. Inspect the force calibration and peak row.",
  missing_peak_or_force_outside_verified_range: "The declared peak lacks a usable sample inside the verified force interval.",
  observed_samples_only_incomplete_loading: "The reported peak is the maximum of the available samples. The loading record has gaps.",
  endpoint_deflection_unverified: "Endpoint deflection has no verification record for this measurement method.",
  conventional_force_outside_verified_range: "The force at conventional deflection lies outside the verified interval.",
  missing_or_interrupted_conventional_samples: "The conventional deflection crossing is missing a continuous force and deflection bracket.",
  force_only: "The declared measurement method supports force and time only.",
  sparse_gross_section_nominal_stress: "Stress uses the gross specimen section and is a nominal response for this sparse print.",
  published_reference_not_project_validation: "External data checks the import and reduction workflow. It does not validate this project's own material or machine.",
  published_displacement_not_project_calibrated: "The published displacement column has not been independently calibrated or confirmed as a support-relative midspan measurement.",
  published_license_unverified: "The dataset license has not been verified. Keep the source file out of public packages until its terms are confirmed.",
  published_geometry_reported: "Dimensions were reported by the cited publication; they were not measured in this project.",
  published_geometry_inferred: "At least one geometry value was inferred rather than measured or explicitly reported.",
  published_orientation_unknown: "The source does not establish a project-compatible flat or upright orientation.",
  published_profile_unknown: "The source does not establish a project-compatible specimen profile.",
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
    campaign_id: "", configuration_id: "", specimen_id: "", specimen_record_id: "",
    raw_run_id: "", print_run_id: "", protocol_id: "", protocol_version: "",
    orientation: "flat",
    profile: "dense",
    evidence_type: "raw_measurement",
    study_id: "", group_id: "",
    material_form: "unknown", material_name: "", material_batch_id: "",
    geometry_basis: null, geometry_evidence_id: "",
    source_location: "", source_record_id: "",
    nozzle_diameter_mm: null, layer_height_mm: null, infill_percent: null, infill_pattern: "",
    wall_count: null, top_layers: null, bottom_layers: null,
    nozzle_temperature_c: null, bed_temperature_c: null, print_speed_mm_s: null,
    conditioning_id: "", conditioning_temperature_c: null,
    conditioning_relative_humidity_pct: null, conditioning_duration_hours: null,
    span_mm: null, width_mm: null, depth_mm: null, rate_mm_min: null,
    csv: { encoding: "utf-8-sig", delimiter: ",", decimal: ".", header_line: 1, time_unit: "s",
      force_unit: "N", compression: "positive", displacement_unit: "mm", downward: "positive",
      time_column: "", force_column: "", direct_column: "" },
    machine: { instrument_id: "", fixture_id: "", displacement_reference: "", displacement_method: "direct" },
    window: { contact_row: null, origin_row: null, loading_start_row: null, loading_end_row: null,
      stop_reason: "", max_gap_s: null, force_drop_n: null,
      max_chord_residual_fraction: null, max_chord_error_fraction: null },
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
