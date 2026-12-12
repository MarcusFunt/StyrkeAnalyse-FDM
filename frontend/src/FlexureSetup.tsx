import { draftValue, editDraft, isRecord, numberLabel, parseEntryNumber, type Draft } from "./lib/flexure";
import type { FieldIssue } from "./lib/runnerClient";

type Field = {
  path: string;
  label: string;
  kind?: "number" | "integer" | "boolean";
  choices?: readonly string[];
  optional?: boolean;
};

const field = (path: string, label: string, details?: Omit<Field, "path" | "label">): Field => ({ path, label, ...details });
const decimal = (path: string, label: string, optional = false) => field(path, label, { kind: "number", optional });
const integer = (path: string, label: string, optional = false) => field(path, label, { kind: "integer", optional });
const select = (path: string, label: string, choices: readonly string[]) => field(path, label, { choices });
const optionalSelect = (path: string, label: string, choices: readonly string[]) =>
  field(path, label, { choices, optional: true });
const optional = (path: string, label: string) => field(path, label, { optional: true });

const identity = [
  select("source_origin", "Data origin", ["laboratory", "synthetic", "published"]),
  field("campaign_id", "Campaign ID"), field("configuration_id", "Configuration ID"),
  field("specimen_id", "Specimen ID"), field("specimen_record_id", "Specimen record ID"),
  field("raw_run_id", "Native test ID"), field("print_run_id", "Production / print batch ID"),
  select("orientation", "Build orientation", ["flat", "upright", "unknown"]),
  select("profile", "Specimen profile", ["dense", "sparse", "span_diagnostic", "unknown"]),
  field("protocol_id", "Protocol ID"), field("protocol_version", "Protocol version"),
];
const geometry = [
  decimal("span_mm", "Support span (mm)"), decimal("width_mm", "Width (mm)"),
  decimal("depth_mm", "Depth (mm)"), decimal("rate_mm_min", "Test rate (mm/min)"),
];
const evidenceMetadata = [
  select("evidence_type", "Evidence type", ["raw_measurement", "digitized_trace"]),
  optional("study_id", "Study ID (defaults to campaign ID)"),
  optional("group_id", "Group ID (defaults to configuration ID)"),
  select("material_form", "Material / structure form", [
    "solid_fdm", "modified_pla", "injection_moulded", "lattice", "other", "unknown",
  ]),
  optional("material_name", "Material name"),
  optional("material_batch_id", "Material batch ID"),
  optionalSelect("geometry_basis", "Geometry basis", ["measured", "publication_reported", "inferred"]),
  optional("geometry_evidence_id", "Geometry evidence reference"),
  optional("source_location", "Source location or path"),
  optional("source_record_id", "Source record ID"),
];
const processMetadata = [
  decimal("nozzle_diameter_mm", "Nozzle diameter (mm)", true),
  decimal("layer_height_mm", "Layer height (mm)", true),
  decimal("infill_percent", "Infill (%)", true),
  optional("infill_pattern", "Infill pattern"),
  decimal("wall_count", "Wall count", true),
  decimal("top_layers", "Top layers", true),
  decimal("bottom_layers", "Bottom layers", true),
  decimal("nozzle_temperature_c", "Nozzle temperature (°C)", true),
  decimal("bed_temperature_c", "Bed temperature (°C)", true),
  decimal("print_speed_mm_s", "Print speed (mm/s)", true),
];
const conditioningMetadata = [
  optional("conditioning_id", "Conditioning protocol / batch ID"),
  decimal("conditioning_temperature_c", "Conditioning temperature (°C)", true),
  decimal("conditioning_relative_humidity_pct", "Relative humidity (%)", true),
  decimal("conditioning_duration_hours", "Conditioning duration (hours)", true),
];
const mapping = [
  select("csv.encoding", "Text encoding", ["utf-8-sig", "cp1252"]),
  select("csv.delimiter", "CSV delimiter", [",", ";", "\t"]),
  select("csv.decimal", "CSV decimal mark", [".", ","]),
  integer("csv.header_line", "Header source row"),
  integer("csv.unit_row", "Units source row", true),
  field("csv.time_column", "Time column"), select("csv.time_unit", "Time unit", ["s", "ms"]),
  field("csv.force_column", "Force column"), select("csv.force_unit", "Force unit", ["N", "kN"]),
  select("csv.compression", "Compression sign", ["positive", "negative"]),
  optional("csv.direct_column", "Direct/source displacement column"),
  optional("csv.crosshead_column", "Crosshead displacement column"),
  select("csv.displacement_unit", "Displacement unit", ["mm", "um", "cm"]),
  select("csv.downward", "Downward displacement sign", ["positive", "negative"]),
];
const windowFields = [
  integer("window.contact_row", "Contact source row"), integer("window.origin_row", "Origin source row"),
  integer("window.loading_start_row", "First loading source row"), integer("window.loading_end_row", "Last loading source row"),
  integer("window.tare_row", "Electronic tare source row", true),
  select("window.stop_reason", "Stop reason", ["break", "conventional_deflection", "operator_stop",
    "travel_limit", "force_limit", "unload", "acquisition_ended", "rig_fault"]),
  decimal("window.max_gap_s", "Maximum sample gap (s)"), decimal("window.force_drop_n", "Force drop threshold (N)"),
  decimal("window.displacement_tolerance_mm", "Displacement reversal tolerance (mm)", true),
  decimal("window.max_chord_residual_fraction", "Maximum chord residual fraction"),
  decimal("window.max_chord_error_fraction", "Maximum chord error fraction"),
  decimal("window.toe_offset_mm", "Toe correction offset (mm)", true),
  optional("window.toe_method", "Toe correction method"),
];
const instrumentation = [
  field("machine.instrument_id", "Instrument ID"), field("machine.fixture_id", "Fixture ID"),
  select("machine.displacement_method", "Displacement method", ["direct", "corrected_crosshead", "force_only", "published_export"]),
  field("machine.displacement_reference", "Displacement reference"),
  optional("machine.force_calibration_id", "Force calibration reference"),
  decimal("machine.force_min_n", "Verified minimum force (N)", true),
  decimal("machine.force_max_n", "Verified maximum force (N)", true),
  optional("machine.displacement_calibration_id", "Displacement calibration reference"),
  decimal("machine.displacement_change_accuracy_mm", "Installed displacement change accuracy (mm)", true),
  field("machine.endpoint_deflection_verified", "Endpoint deflection verified", { kind: "boolean", optional: true }),
  optional("machine.compliance_calibration_id", "Compliance calibration reference"),
  decimal("machine.compliance_mm_per_n", "Fixture compliance (mm/N)", true),
  decimal("machine.compliance_residual_mm", "Fixture compliance residual (mm)", true),
  decimal("machine.sample_rate_hz", "Sample rate (Hz)", true),
  optional("machine.filter_description", "Filter description"),
  optional("machine.sampling_evidence_id", "Sampling evidence reference"),
  optional("machine.peak_validation_sha256", "Independent comparison report SHA-256"),
  optional("machine.peak_validation_reference_instrument", "Independent reference device"),
  optional("machine.peak_validation_scope", "Validated acquisition setup and conditions"),
  optional("machine.peak_validation_reviewer", "Validation reviewer"),
  integer("machine.peak_validation_trials", "Independent comparison trials", true),
  decimal("machine.peak_validation_limit_n", "Accepted maximum peak error (N)", true),
  decimal("machine.peak_validation_max_error_n", "Measured maximum peak error (N)", true),
];
const publishedProvenance = [
  field("published_source.citation", "Publication citation"),
  field("published_source.dataset_uri", "Dataset DOI or URL"),
  field("published_source.record_id", "Source file or record ID"),
  select("published_source.license_status", "Dataset license status", ["verified", "unverified", "unknown"]),
  optional("published_source.license_identifier", "Verified license identifier"),
];
const materialEvents = (key: string) => [
  field(key + ".event_id", "Event ID"), integer(key + ".row", "Event source row"),
  field(key + ".mode", "Failure mode"), field(key + ".location", "Failure location"),
  field(key + ".evidence_id", "Evidence reference"),
];
const groups = [
  { title: "Specimen and protocol", fields: identity },
  { title: "Geometry and test rate", fields: geometry },
  { title: "Evidence, cohort and source lineage", fields: evidenceMetadata },
  { title: "Print process", fields: processMetadata },
  { title: "Conditioning", fields: conditioningMetadata },
  { title: "Map the native channels", fields: mapping },
  { title: "Declare the loading window", fields: windowFields },
  { title: "Instrument and fixture evidence", fields: instrumentation },
];

export function canonicalizeDraft(draft: Draft): { metadata: Draft; issues: FieldIssue[] } {
  let metadata = draft;
  const issues: FieldIssue[] = [];
  const activeFields = [
    ...groups.flatMap((group) => group.fields),
    ...(["peak_event", "break_event"].flatMap((key) => isRecord(draft[key]) ? materialEvents(key) : [])),
  ];
  for (const spec of activeFields) {
    const raw = draftValue(draft, spec.path);
    if (typeof raw !== "string" || (spec.kind !== "number" && spec.kind !== "integer")) continue;
    if (!raw.trim() && spec.optional) {
      metadata = editDraft(metadata, spec.path, undefined);
      continue;
    }
    const value = parseEntryNumber(raw);
    if (value === undefined || spec.kind === "integer" && !Number.isSafeInteger(value)) {
      issues.push({ field: spec.path, message: spec.label + " requires a valid " + (spec.kind === "integer" ? "whole number." : "number.") });
      continue;
    }
    metadata = editDraft(metadata, spec.path, value);
  }
  return { metadata, issues };
}

export function fieldId(path: string): string {
  return "flex-" + path.replaceAll(".", "-");
}

function optionLabel(value: string) {
  return ({ "\t": "Tab", ",": "Comma (,)", ";": "Semicolon (;)", ".": "Dot (.)",
    "utf-8-sig": "UTF-8 (optional BOM)", cp1252: "Windows-1252", direct: "Direct midspan",
    corrected_crosshead: "Compliance-corrected crosshead", force_only: "Force only",
    raw_measurement: "Raw measurement / specimen record",
    digitized_trace: "Digitized specimen trace",
    solid_fdm: "Solid FDM specimen",
    modified_pla: "Modified PLA",
    injection_moulded: "Injection-moulded polymer",
  } as Record<string, string>)[value] ?? value.replaceAll("_", " ");
}

function FieldList({ specs, draft, issues, onEdit, locked }: {
  specs: Field[]; draft: Draft; issues: FieldIssue[]; locked?: (path: string) => boolean; onEdit: (path: string, value: unknown) => void;
}) {
  return <div className="flex-field-grid">{specs.map(({ path, label, kind, choices, optional: allowEmpty }) => {
    const id = fieldId(path);
    const problem = issues.find((item) => item.field === path);
    const value = draftValue(draft, path);
    const state = { id, disabled:locked?.(path), "aria-invalid": problem ? true : undefined, "aria-describedby": problem ? id + "-error" : undefined };
    const text = typeof value === "number" || typeof value === "string" ? String(value) : "";
    return <label className="field" key={path} htmlFor={id}>
      <span>{label}{allowEmpty ? <small> optional</small> : null}</span>
      {choices ? <select {...state} value={text} onChange={(event) =>
        onEdit(path, allowEmpty && !event.target.value ? null : event.target.value)}>
        {!text && <option value="">Choose…</option>}
        {text && !choices.includes(text) && <option value={text}>{text}</option>}
        {choices.map((choice) => <option key={choice} value={choice}>{optionLabel(choice)}</option>)}
      </select> : kind === "boolean" ? <input {...state} type="checkbox" checked={value === true}
        onChange={(event) => onEdit(path, event.target.checked)} />
        : <input {...state} value={text} inputMode={kind === "number" ? "decimal" : kind === "integer" ? "numeric" : undefined}
          onChange={(event) => onEdit(path, allowEmpty && !event.target.value && !kind ? null : event.target.value)} />}
      {problem && <small className="flex-field-error" id={id + "-error"}>{problem.message}</small>}
    </label>;
  })}</div>;
}

export function GeometryReview({ draft }: { draft: Draft }) {
  const dimension = (key: string) => {
    const value = draft[key];
    return numberLabel(typeof value === "number" ? value : typeof value === "string" ? parseEntryNumber(value) : null);
  };
  return <figure className="flex-geometry">
    <svg viewBox="0 0 360 122" role="img" aria-label="Three-point bending setup with two supports, a centered load and support-relative midspan displacement">
      <path d="M37 54h286v12H37z" fill="#dbe9eb" stroke="#146269" strokeWidth="2" />
      <path d="M70 69l-12 20h24zM290 69l-12 20h24z" fill="#365760" />
      <path d="M180 15v31m-6-8 6 8 6-8" fill="none" stroke="#146269" strokeWidth="3" />
      <path d="M70 99v13m0-7h220m0-6v13" stroke="#516976" />
      <text x="192" y="23">Load / midspan</text>
      <text x="123" y="98">Support span</text>
    </svg>
    <figcaption>Span {dimension("span_mm")} mm · Width {dimension("width_mm")} mm · Depth {dimension("depth_mm")} mm
      {typeof draftValue(draft, "machine.displacement_reference") === "string" && <span>Displacement reference · {String(draftValue(draft, "machine.displacement_reference"))}</span>}
      {typeof draft.geometry_basis === "string" && <span>Geometry basis · {draft.geometry_basis === "publication_reported" ? "reported by publication" : draft.geometry_basis === "inferred" ? "inferred" : "measured"}</span>}
    </figcaption>
  </figure>;
}

export function EvidenceReview({ draft }: { draft: Draft }) {
  const items = [
    ["Instrument", "machine.instrument_id"], ["Fixture", "machine.fixture_id"],
    ["Force calibration", "machine.force_calibration_id"], ["Displacement calibration", "machine.displacement_calibration_id"],
    ["Compliance calibration", "machine.compliance_calibration_id"], ["Sampling", "machine.sampling_evidence_id"],
  ];
  if (draft.source_origin === "published") items.push(
    ["Publication", "published_source.citation"], ["Dataset", "published_source.dataset_uri"],
    ["Source record", "published_source.record_id"], ["Dataset license status", "published_source.license_status"],
    ["Geometry evidence", "geometry_evidence_id"],
  );
  return <dl className="flex-evidence">{items.map(([label, path]) => {
    const value = draftValue(draft, path);
    return <div key={path}><dt>{label}</dt><dd>{typeof value === "string" && value.trim() ? value : "No reference supplied"}</dd></div>;
  })}</dl>;
}

export default function FlexureSetup({ draft, issues, disabled, onEdit, locked }: {
  draft: Draft; issues: FieldIssue[]; disabled: boolean; locked?: (path: string) => boolean; onEdit: (path: string, value: unknown) => void;
}) {
  return <fieldset className="flex-setup-fields" disabled={disabled}>
    <legend>Configure the test metadata</legend>
    {groups.map(({ title, fields }) => <details key={title} open={fields === identity || undefined}>
      <summary>{title}</summary>
      {fields === geometry && <GeometryReview draft={draft} />}
      {fields === mapping && <p>Use the exact headings and signs in your machine export. Source rows start at 1 and include the header and any preamble. If a separate units row follows the header, declare its source row so the importer can check and skip it.</p>}
      {fields === instrumentation && <p>Peak qualification requires a reviewed independent dynamic comparison for this setup. Fill all peak-validation fields only from that report; a sampling reference alone is insufficient. The software records your declaration but cannot verify the report or physical instrument.</p>}
      <FieldList specs={fields} draft={draft} issues={issues} onEdit={onEdit} locked={locked} />
    </details>)}
    {draft.source_origin === "published" && <details open>
      <summary>Published source and geometry evidence</summary>
      <p>Use this for external measurements. Keep the publication, dataset record, license status and geometry source visible. Published records stay separate from your laboratory data.</p>
      <FieldList specs={publishedProvenance} draft={draft} issues={issues} onEdit={onEdit} locked={locked} />
    </details>}
    <details>
      <summary>Documented events and exclusions</summary>
      <p>Record the source row and evidence only for events documented during the test.</p>
      {(["peak_event", "break_event"] as const).map((key) => <div key={key} className="flex-event">
        <label><input type="checkbox" checked={isRecord(draft[key])} onChange={(event) => onEdit(key, event.target.checked ? {} : null)} /> {key === "peak_event" ? "Documented material peak" : "Documented break"}</label>
        {isRecord(draft[key]) && <FieldList specs={materialEvents(key)} draft={draft} issues={issues} onEdit={onEdit} locked={locked} />}
      </div>)}
      <FieldList specs={[optional("exclusion_reason", "Exclusion reason")]} draft={draft} issues={issues} onEdit={onEdit} locked={locked} />
    </details>
  </fieldset>;
}
