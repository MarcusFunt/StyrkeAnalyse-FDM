import { isRecord, newMetadata, parseEntryNumber, type Draft } from "./flexure";

const format = "styrkeanalyse-flexure-csv-mapping";
export const MAX_MAPPING_BYTES = 16 * 1024;
const choices = {
  encoding: ["utf-8-sig", "cp1252"], delimiter: [",", ";", "\t"], decimal: [".", ","],
  time_unit: ["s", "ms"], force_unit: ["N", "kN"], compression: ["positive", "negative"],
  displacement_unit: ["mm", "um", "cm"], downward: ["positive", "negative"],
} as const;
const channelKeys = ["time_column", "force_column", "direct_column", "crosshead_column"] as const;
const rowKeys = ["header_line", "unit_row"] as const;
const known = new Set([...Object.keys(choices), ...channelKeys, ...rowKeys]);

export function mappingFromDraft(draft: Draft): Draft {
  const csv = isRecord(draft.csv) ? draft.csv : {};
  return Object.fromEntries(Object.entries(csv).filter(([key]) => known.has(key)));
}

function validateMapping(raw: Draft, allowDraftStrings = false): Draft {
  if (Object.keys(raw).some((key) => !known.has(key))) {
    throw new Error("The preset may contain CSV formatting and channel mapping only.");
  }
  const normalized: Draft = {};
  for (const [key, values] of Object.entries(choices)) {
    const value = raw[key];
    if (typeof value !== "string" || !values.some((choice) => choice === value)) {
      throw new Error("Choose a supported value for " + key.replaceAll("_", " ") + ".");
    }
    normalized[key] = value;
  }
  for (const key of rowKeys) {
    const value = raw[key];
    if (key === "unit_row" && (value == null || allowDraftStrings && value === "")) continue;
    const number = allowDraftStrings && typeof value === "string" ? parseEntryNumber(value) : value;
    if (typeof number !== "number" || !Number.isSafeInteger(number) || number < 1) {
      throw new Error("Header and units rows must be positive whole source-row numbers.");
    }
    normalized[key] = number;
  }
  if (normalized.unit_row !== undefined && normalized.unit_row !== (normalized.header_line as number) + 1) {
    throw new Error("The units row must immediately follow the header row.");
  }
  const seen = new Set<string>();
  for (const key of channelKeys) {
    const rawName = raw[key];
    const optional = key === "direct_column" || key === "crosshead_column";
    if (optional && (rawName == null || typeof rawName === "string" && !rawName.trim())) continue;
    if (typeof rawName !== "string" || !rawName.trim() || rawName.trim().length > 256) {
      throw new Error("Enter a valid " + key.replaceAll("_", " ") + " name.");
    }
    const name = rawName.trim();
    if (seen.has(name)) throw new Error("Each mapped channel must use a distinct column.");
    seen.add(name);
    normalized[key] = name;
  }
  return normalized;
}

export function exportFlexureMapping(draft: Draft): string {
  return JSON.stringify({ format, version: 1, csv: validateMapping(mappingFromDraft(draft), true) }, null, 2) + "\n";
}

export function parseFlexureMapping(text: string): Draft {
  let payload: unknown;
  try { payload = JSON.parse(text); }
  catch { throw new Error("Choose a valid CSV mapping preset JSON file."); }
  if (!isRecord(payload) || payload.format !== format || payload.version !== 1 || !isRecord(payload.csv) ||
      Object.keys(payload).some((key) => !["format", "version", "csv"].includes(key))) {
    throw new Error("Choose a version 1 flexure CSV mapping preset, not a full metadata file.");
  }
  return validateMapping(payload.csv);
}

export function withFreshFlexureEvidence(draft: Draft): Draft {
  const empty = newMetadata();
  return { ...empty, source_origin: undefined, orientation: undefined, profile: undefined, csv: { ...(empty.csv as Draft), ...mappingFromDraft(draft) } };
}

export function flexureHasAcquisitionEvidence(draft: Draft): boolean {
  const meaningful = (value: unknown) =>
    value !== null && value !== undefined && value !== false && !(typeof value === "string" && !value.trim());
  return ["specimen_id", "specimen_record_id", "raw_run_id", "campaign_id", "print_run_id",
    "span_mm", "width_mm", "depth_mm", "rate_mm_min", "geometry_evidence_id", "published_source",
    "peak_event", "break_event", "exclusion_reason"].some((key) => meaningful(draft[key])) ||
    [draft.machine, draft.window].some((section) =>
      isRecord(section) && Object.entries(section).some(([key, value]) => key !== "displacement_method" && meaningful(value)));
}
