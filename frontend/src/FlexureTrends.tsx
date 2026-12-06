import { useMemo, useState, type FormEvent } from "react";
import { submitRunAndWait, type RunJob } from "./lib/runnerClient";
import type { FlexureRunSummary } from "./lib/flexure";

type Origin = "laboratory" | "published" | "synthetic";
type EvidenceType = "raw_measurement" | "digitized_trace";
type MaterialForm = "solid_fdm" | "modified_pla" | "injection_moulded" | "lattice" | "other" | "unknown";

type TrendRequest = {
  schema_version: 1;
  title: string;
  campaign_id: string;
  source_origin: Origin;
  material_form: MaterialForm;
  evidence_type: EvidenceType;
  outcome: string;
  focal_factor: string;
  moderator_factor: string;
  covariates: string[];
  effect_step: number;
  grid_points: number;
  minimum_specimens: number;
  include_print_batch_fixed_effects: boolean;
};

type ConditionalEffect = {
  moderator_value: number;
  focal_step: number;
  percent_change: number;
  ci_low_percent: number;
  ci_high_percent: number;
};

type SurfacePoint = Record<string, number | string> & {
  predicted_geometric_mean: number;
  ci_low: number;
  ci_high: number;
  unit: string;
};

type IncludedSpecimen = Record<string, unknown> & {
  run_id: string;
  study_id: string;
  group_id: string;
  specimen_id: string;
  value: number;
  unit: string;
};

export type TrendResult = {
  schema_version: number;
  analysis_type: string;
  model: string;
  title: string;
  campaign_id: string;
  source_origin: string;
  evidence_type: string;
  material_form: string;
  outcome: string;
  unit: string;
  focal_factor: string;
  moderator_factor: string;
  effect_step: number;
  specimen_count: number;
  excluded_count: number;
  print_batch_count: number;
  included_run_ids: string[];
  included_specimens: IncludedSpecimen[];
  terms: Array<{
    term: string;
    estimate_log_scale: number;
    standard_error_robust: number;
    ci_low_log_scale: number;
    ci_high_log_scale: number;
  }>;
  fit: Record<string, unknown>;
  conditional_effects: ConditionalEffect[];
  prediction_grid: SurfacePoint[];
  warnings: string[];
};

type Factor = { key: string; label: string };
const FACTORS: Factor[] = [
  { key: "depth_mm", label: "Thickness / depth (mm)" },
  { key: "width_mm", label: "Width (mm)" },
  { key: "span_mm", label: "Support span (mm)" },
  { key: "rate_mm_min", label: "Test rate (mm/min)" },
  { key: "nozzle_diameter_mm", label: "Nozzle diameter (mm)" },
  { key: "layer_height_mm", label: "Layer height (mm)" },
  { key: "infill_percent", label: "Infill (%)" },
  { key: "wall_count", label: "Wall count" },
  { key: "top_layers", label: "Top layers" },
  { key: "bottom_layers", label: "Bottom layers" },
  { key: "nozzle_temperature_c", label: "Nozzle temperature (°C)" },
  { key: "bed_temperature_c", label: "Bed temperature (°C)" },
  { key: "print_speed_mm_s", label: "Print speed (mm/s)" },
  { key: "conditioning_temperature_c", label: "Conditioning temperature (°C)" },
  { key: "conditioning_relative_humidity_pct", label: "Conditioning humidity (%)" },
  { key: "conditioning_duration_hours", label: "Conditioning duration (hours)" },
];
const COVARIATES: Factor[] = [
  ...FACTORS,
  { key: "orientation", label: "Build orientation" },
  { key: "profile", label: "Specimen profile" },
  { key: "material_name", label: "Material name" },
  { key: "material_batch_id", label: "Material batch" },
  { key: "infill_pattern", label: "Infill pattern" },
  { key: "conditioning_id", label: "Conditioning group" },
];
const OUTCOMES = [
  ["flexural_strength_mpa", "Qualified flexural strength (MPa)"],
  ["modulus_mpa", "Apparent flexural modulus (MPa)"],
  ["peak_force_n", "Observed peak force (N)"],
  ["break_force_n", "Force at documented break (N)"],
  ["conventional_force_n", "Force at conventional deflection (N)"],
  ["peak_nominal_stress_mpa", "Peak nominal stress (MPa)"],
  ["break_stress_mpa", "Nominal stress at break (MPa)"],
  ["conventional_stress_mpa", "Stress at conventional deflection (MPa)"],
  ["slope_n_per_mm", "Chord stiffness (N/mm)"],
  ["rigidity_n_mm2", "Apparent bending rigidity (N·mm²)"],
] as const;
const FORM_LABELS: Record<MaterialForm, string> = {
  solid_fdm: "Solid FDM specimen",
  modified_pla: "Modified PLA",
  injection_moulded: "Injection-moulded polymer",
  lattice: "Lattice",
  other: "Other",
  unknown: "Unknown (not modelable)",
};
const ORIGIN_LABELS: Record<Origin, string> = {
  laboratory: "Laboratory",
  published: "Published",
  synthetic: "Synthetic",
};

export function factorLabel(key: string): string {
  return FACTORS.find((factor) => factor.key === key)?.label
    ?? COVARIATES.find((factor) => factor.key === key)?.label
    ?? key;
}

function format(value: number, digits = 3): string {
  return Number.isFinite(value)
    ? value.toLocaleString("en-GB", { maximumSignificantDigits: digits })
    : "—";
}

function csvCell(value: unknown): string {
  const text = value == null ? "" : Array.isArray(value) ? value.join("; ") : String(value);
  return '"' + text.replaceAll('"', '""') + '"';
}

function conditionalCsv(result: TrendResult): string {
  const columns = ["moderator_value", "focal_step", "percent_change", "ci_low_percent", "ci_high_percent"];
  return [columns.join(","), ...result.conditional_effects.map((row) =>
    columns.map((key) => csvCell(row[key as keyof ConditionalEffect])).join(","),
  )].join("\n");
}

function specimensCsv(result: TrendResult): string {
  const columns = [
    "run_id", "study_id", "group_id", "specimen_id", "source_origin", "evidence_type",
    "material_form", "width_mm", "depth_mm", "span_mm", "orientation", "rate_mm_min",
    "print_run_id", "infill_percent", "layer_height_mm", "conditioning_id", "outcome", "value",
    "unit", "raw_sha256", "result_artifact_sha256", "source_location",
  ];
  return [columns.join(","), ...result.included_specimens.map((row) =>
    columns.map((key) => csvCell(row[key])).join(","),
  )].join("\n");
}

export function ConditionalEffectChart({ result }: { result: TrendResult }) {
  const rows = result.conditional_effects;
  if (!rows.length) return <p>No conditional effects fell inside the observed common-support region.</p>;
  const width = 620;
  const height = 300;
  const pad = { left: 76, right: 24, top: 20, bottom: 58 };
  const plotWidth = width - pad.left - pad.right;
  const plotHeight = height - pad.top - pad.bottom;
  const xs = rows.map((row) => row.moderator_value);
  const ys = rows.flatMap((row) => [row.ci_low_percent, row.ci_high_percent]);
  const xMin = Math.min(...xs);
  const xMax = Math.max(...xs);
  const yMinRaw = Math.min(0, ...ys);
  const yMaxRaw = Math.max(0, ...ys);
  const yPad = Math.max((yMaxRaw - yMinRaw) * 0.08, 1);
  const yMin = yMinRaw - yPad;
  const yMax = yMaxRaw + yPad;
  const x = (value: number) => pad.left + (value - xMin) / (xMax - xMin || 1) * plotWidth;
  const y = (value: number) => pad.top + (yMax - value) / (yMax - yMin || 1) * plotHeight;
  const line = rows.map((row) => `${x(row.moderator_value)},${y(row.percent_change)}`).join(" ");
  const ticks = Array.from({ length: 5 }, (_, index) => yMin + (yMax - yMin) * index / 4);

  return <figure className="trend-chart">
    <svg viewBox={`0 0 ${width} ${height}`} role="img"
      aria-label={`Conditional percentage change in ${result.outcome} for each ${result.effect_step} unit increase in ${factorLabel(result.focal_factor)}, by ${factorLabel(result.moderator_factor)}; bars show 95 percent confidence intervals.`}>
      {ticks.map((tick) => <g key={tick}>
        <line x1={pad.left} x2={width - pad.right} y1={y(tick)} y2={y(tick)} stroke="#d8e2e4" />
        <text x={pad.left - 10} y={y(tick) + 4} textAnchor="end" fontSize="11" fill="#435a61">{format(tick, 3)}%</text>
      </g>)}
      <line x1={pad.left} x2={width - pad.right} y1={y(0)} y2={y(0)} stroke="#687e85" strokeDasharray="4 4" />
      <line x1={pad.left} x2={pad.left} y1={pad.top} y2={height - pad.bottom} stroke="#536970" />
      <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} stroke="#536970" />
      <polyline points={line} fill="none" stroke="#146d72" strokeWidth="3" />
      {rows.map((row) => <g key={row.moderator_value}>
        <line x1={x(row.moderator_value)} x2={x(row.moderator_value)}
          y1={y(row.ci_low_percent)} y2={y(row.ci_high_percent)} stroke="#146d72" strokeWidth="2" />
        <line x1={x(row.moderator_value) - 5} x2={x(row.moderator_value) + 5}
          y1={y(row.ci_low_percent)} y2={y(row.ci_low_percent)} stroke="#146d72" />
        <line x1={x(row.moderator_value) - 5} x2={x(row.moderator_value) + 5}
          y1={y(row.ci_high_percent)} y2={y(row.ci_high_percent)} stroke="#146d72" />
        <circle cx={x(row.moderator_value)} cy={y(row.percent_change)} r="5" fill="#e88a42" stroke="#fff" strokeWidth="2">
          <title>{`${factorLabel(result.moderator_factor)} ${format(row.moderator_value)}: ${format(row.percent_change)}% (95% CI ${format(row.ci_low_percent)} to ${format(row.ci_high_percent)}%)`}</title>
        </circle>
      </g>)}
      <text x={width / 2} y={height - 13} textAnchor="middle" fontSize="12" fill="#243b42">
        {factorLabel(result.moderator_factor)}
      </text>
      <text transform={`translate(18 ${height / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="#243b42">
        Change per declared step (%)
      </text>
    </svg>
    <figcaption>Each interval is a model-based 95% confidence interval for the conditional mean contrast; it is not a prediction interval for a future specimen.</figcaption>
  </figure>;
}

export function ResponseSurfaceChart({ result }: { result: TrendResult }) {
  const points = result.prediction_grid;
  if (!points.length) return <p>No supported response-surface points are available.</p>;
  const xKey = result.focal_factor;
  const yKey = result.moderator_factor;
  const xValues = [...new Set(points.map((point) => Number(point[xKey])))].sort((a, b) => a - b);
  const yValues = [...new Set(points.map((point) => Number(point[yKey])))].sort((a, b) => a - b);
  const values = points.map((point) => point.predicted_geometric_mean);
  const valueMin = Math.min(...values);
  const valueMax = Math.max(...values);
  const pad = { left: 82, right: 24, top: 20, bottom: 58 };
  const width = 620;
  const height = 330;
  const plotWidth = width - pad.left - pad.right;
  const plotHeight = height - pad.top - pad.bottom;
  const color = (value: number) => {
    const t = (value - valueMin) / (valueMax - valueMin || 1);
    const red = Math.round(30 + 200 * t);
    const green = Math.round(95 + 85 * (1 - Math.abs(t - 0.5) * 2));
    const blue = Math.round(170 - 120 * t);
    return `rgb(${red}, ${green}, ${blue})`;
  };
  const cellWidth = plotWidth / Math.max(1, xValues.length);
  const cellHeight = plotHeight / Math.max(1, yValues.length);

  return <figure className="trend-chart">
    <svg viewBox={`0 0 ${width} ${height}`} role="img"
      aria-label={`Supported response surface for ${result.outcome}; fill color represents predicted geometric mean in ${result.unit}. Unsupported factor combinations are omitted.`}>
      {points.map((point) => {
        const xi = xValues.indexOf(Number(point[xKey]));
        const yi = yValues.indexOf(Number(point[yKey]));
        const x = pad.left + xi * cellWidth + 1;
        const y = pad.top + (yValues.length - yi - 1) * cellHeight + 1;
        return <rect key={`${point[xKey]}-${point[yKey]}`}
          x={x} y={y} width={Math.max(1, cellWidth - 2)} height={Math.max(1, cellHeight - 2)}
          fill={color(point.predicted_geometric_mean)} stroke="white">
          <title>{`${factorLabel(xKey)} ${format(Number(point[xKey]))}; ${factorLabel(yKey)} ${format(Number(point[yKey]))}; predicted geometric mean ${format(point.predicted_geometric_mean)} ${point.unit}; 95% CI ${format(point.ci_low)} to ${format(point.ci_high)}`}</title>
        </rect>;
      })}
      <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} stroke="#536970" />
      <line x1={pad.left} x2={pad.left} y1={pad.top} y2={height - pad.bottom} stroke="#536970" />
      <text x={width / 2} y={height - 13} textAnchor="middle" fontSize="12" fill="#243b42">{factorLabel(xKey)}</text>
      <text transform={`translate(18 ${height / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="#243b42">{factorLabel(yKey)}</text>
      <text x={pad.left} y={height - pad.bottom + 18} fontSize="10" fill="#435a61">{format(Math.min(...xValues))}</text>
      <text x={width - pad.right} y={height - pad.bottom + 18} textAnchor="end" fontSize="10" fill="#435a61">{format(Math.max(...xValues))}</text>
      <text x={pad.left - 8} y={pad.top + 10} textAnchor="end" fontSize="10" fill="#435a61">{format(Math.max(...yValues))}</text>
      <text x={pad.left - 8} y={height - pad.bottom} textAnchor="end" fontSize="10" fill="#435a61">{format(Math.min(...yValues))}</text>
    </svg>
    <figcaption>Color shows the fitted geometric mean at the declared reference covariates. Cells outside observed focal/moderator support are omitted; uncertainty is available in the table.</figcaption>
  </figure>;
}

export default function FlexureTrends({ runs, busy, apiReady, hash, base64, download }: {
  runs: FlexureRunSummary[];
  busy: boolean;
  apiReady: boolean;
  hash: (buffer: ArrayBuffer) => Promise<string>;
  base64: (buffer: ArrayBuffer) => string;
  download: (name: string, body: string, mime: string) => void;
}) {
  const [origin, setOrigin] = useState<Origin>("laboratory");
  const [campaign, setCampaign] = useState("");
  const [materialForm, setMaterialForm] = useState<MaterialForm | "">("");
  const [evidenceType, setEvidenceType] = useState<EvidenceType>("raw_measurement");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [title, setTitle] = useState("Conditional flexure response");
  const [outcome, setOutcome] = useState("flexural_strength_mpa");
  const [focalFactor, setFocalFactor] = useState("depth_mm");
  const [moderatorFactor, setModeratorFactor] = useState("infill_percent");
  const [effectStep, setEffectStep] = useState("1");
  const [minimumSpecimens, setMinimumSpecimens] = useState("12");
  const [covariates, setCovariates] = useState<string[]>([]);
  const [includeBatchEffects, setIncludeBatchEffects] = useState(true);
  const [status, setStatus] = useState<RunJob["status"] | "idle">("idle");
  const [jobId, setJobId] = useState("");
  const [result, setResult] = useState<{ runId: string; report: TrendResult } | null>(null);
  const [error, setError] = useState("");

  const successful = runs.filter((run) => run.status === "succeeded");
  const campaigns = useMemo(() => [...new Set(successful
    .filter((run) => run.source_origin === origin)
    .map((run) => run.campaign_id).filter((value): value is string => Boolean(value)))].sort(),
  [successful, origin]);
  const campaignRuns = successful.filter((run) =>
    run.source_origin === origin && run.campaign_id === campaign);
  const materialForms = [...new Set(campaignRuns
    .map((run) => run.material_form).filter((value): value is MaterialForm => Boolean(value)))].sort();
  const evidenceTypes = [...new Set(campaignRuns
    .filter((run) => run.material_form === materialForm)
    .map((run) => run.evidence_type).filter((value): value is EvidenceType => Boolean(value)))].sort();
  const candidates = campaignRuns.filter((run) =>
    run.material_form === materialForm && run.evidence_type === evidenceType);
  const visibleCandidateIds = candidates.map((run) => run.id);
  const displayRuns = candidates.filter((run) => selectedIds.includes(run.id));

  function resetResult() {
    setResult(null);
    setError("");
  }

  function resetCohort() {
    setSelectedIds([]);
    resetResult();
  }

  function toggleRun(id: string, selected: boolean) {
    resetResult();
    setSelectedIds((current) => selected
      ? current.includes(id) ? current : [...current, id]
      : current.filter((value) => value !== id));
  }

  async function analyze(event: FormEvent) {
    event.preventDefault();
    resetResult();
    if (selectedIds.length < Number(minimumSpecimens)) {
      setError("Select at least the declared minimum number of specimen runs.");
      return;
    }
    const step = Number(effectStep);
    if (!Number.isFinite(step) || step <= 0) {
      setError("The focal-factor step must be a positive number in that factor's units.");
      return;
    }
    if (selectedIds.length > 250) {
      setError("A trend analysis can include at most 250 specimen runs.");
      return;
    }
    const request: TrendRequest = {
      schema_version: 1,
      title: title.trim() || "Conditional flexure response",
      campaign_id: campaign,
      source_origin: origin,
      material_form: materialForm as MaterialForm,
      evidence_type: evidenceType,
      outcome,
      focal_factor: focalFactor,
      moderator_factor: moderatorFactor,
      covariates,
      effect_step: step,
      grid_points: 5,
      minimum_specimens: Number(minimumSpecimens),
      include_print_batch_fixed_effects: includeBatchEffects,
    };
    setStatus("queued");
    setError("");
    try {
      const encoded = new TextEncoder().encode(JSON.stringify(request));
      const buffer = encoded.buffer.slice(encoded.byteOffset, encoded.byteOffset + encoded.byteLength);
      const envelope = await submitRunAndWait({
        operation: "flexure-trends",
        input_file: {
          filename: "flexure-trends-request.json",
          media_type: "application/vnd.styrkeanalyse.flexure-trends+json",
          sha256: await hash(buffer),
          content_base64: base64(buffer),
        },
        parameters: request,
        upstream_run_ids: selectedIds,
      }, "Could not estimate the conditional flexure response.", setStatus, (job) => setJobId(job.id));
      const runId = envelope.run?.id;
      if (!runId || !envelope.result) throw new Error("The completed trend run omitted its immutable result.");
      const report = envelope.result as unknown as TrendResult;
      if (report.analysis_type !== "conditional_response_surface" || !Array.isArray(report.conditional_effects)) {
        throw new Error("The completed run returned an unsupported trend result.");
      }
      setResult({ runId, report });
      setStatus("succeeded");
    } catch (cause) {
      setStatus(cause instanceof Error && cause.message.toLowerCase().includes("cancelled") ? "cancelled" : "failed");
      setError(cause instanceof Error ? cause.message : "Could not estimate the conditional flexure response.");
    }
  }

  function changeCohort<T extends string>(setter: (value: T) => void, value: T) {
    setter(value);
    resetCohort();
  }

  const modelBusy = status === "queued" || status === "running";
  const canSubmit = apiReady && !busy && !modelBusy && campaign && materialForm &&
    materialForm !== "unknown" && selectedIds.length >= Number(minimumSpecimens) &&
    focalFactor !== moderatorFactor && selectedIds.length <= 250;

  return <details className="flex-section flexure-trends">
    <summary>Conditional response and factor influence</summary>
    <p>Fits an exploratory, first-order log-response interaction to one row per physical specimen. It estimates how the selected focal-factor contrast changes across the moderator, within observed support.</p>
    {!apiReady && <p role="status">The experimental-reduction runner is unavailable. Check the service status before starting a model.</p>}
    <form className="flex-trend-form" onSubmit={(event) => void analyze(event)} onChange={resetResult}>
      <fieldset disabled={busy || modelBusy}>
        <legend>Choose one evidence cohort</legend>
        <label className="field"><span>Origin</span><select value={origin}
          onChange={(event) => changeCohort(setOrigin, event.target.value as Origin)}>
          {(Object.keys(ORIGIN_LABELS) as Origin[]).map((value) => <option key={value} value={value}>{ORIGIN_LABELS[value]}</option>)}
        </select></label>
        <label className="field"><span>Campaign</span><select value={campaign}
          onChange={(event) => { setCampaign(event.target.value); setMaterialForm(""); setEvidenceType("raw_measurement"); resetCohort(); }}>
          <option value="">Select a campaign</option>
          {campaigns.map((value) => <option key={value} value={value}>{value}</option>)}
        </select></label>
        <label className="field"><span>Material / structure form</span><select value={materialForm}
          onChange={(event) => { setMaterialForm(event.target.value as MaterialForm | ""); setEvidenceType("raw_measurement"); resetCohort(); }}>
          <option value="">Select a form</option>
          {materialForms.map((value) => <option key={value} value={value}>{FORM_LABELS[value]}</option>)}
        </select></label>
        <label className="field"><span>Evidence type</span><select value={evidenceType}
          onChange={(event) => changeCohort(setEvidenceType, event.target.value as EvidenceType)}>
          {evidenceTypes.map((value) => <option key={value} value={value}>{value === "raw_measurement" ? "Raw measurement" : "Digitized specimen trace"}</option>)}
        </select></label>
        <label className="field"><span>Analysis title</span><input value={title} maxLength={160} onChange={(event) => setTitle(event.target.value)} /></label>
        <label className="field"><span>Outcome</span><select value={outcome} onChange={(event) => setOutcome(event.target.value)}>
          {OUTCOMES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label className="field"><span>Focal factor</span><select value={focalFactor} onChange={(event) => setFocalFactor(event.target.value)}>
          {FACTORS.map((factor) => <option key={factor.key} value={factor.key}>{factor.label}</option>)}
        </select></label>
        <label className="field"><span>Moderator</span><select value={moderatorFactor} onChange={(event) => setModeratorFactor(event.target.value)}>
          {FACTORS.map((factor) => <option key={factor.key} value={factor.key}>{factor.label}</option>)}
        </select></label>
        <label className="field"><span>Focal-factor step</span><input type="number" step="any" min="0.000001" value={effectStep}
          onChange={(event) => setEffectStep(event.target.value)} /></label>
        <label className="field"><span>Minimum specimen count</span><input type="number" min="8" max="10000" step="1" value={minimumSpecimens}
          onChange={(event) => setMinimumSpecimens(event.target.value)} /></label>
        <label className="field flex-trend-covariates"><span>Adjustment covariates</span><select multiple size={5}
          value={covariates} onChange={(event) => setCovariates(Array.from(event.currentTarget.selectedOptions, (option) => option.value))}>
          {COVARIATES.filter((factor) => factor.key !== focalFactor && factor.key !== moderatorFactor)
            .map((factor) => <option key={factor.key} value={factor.key}>{factor.label}</option>)}
        </select><small>Hold Ctrl or Command to select more than one. Missing covariates exclude only rows that lack them.</small></label>
        <label className="flex-trend-toggle"><input type="checkbox" checked={includeBatchEffects}
          onChange={(event) => setIncludeBatchEffects(event.target.checked)} />
          Include production-batch fixed effects when identifiable</label>
      </fieldset>
      <div className="flex-trend-selection">
        <div><h4>Specimen runs in this cohort</h4>
          <p>{candidates.length} successful specimen run{candidates.length === 1 ? "" : "s"} on this library page; {selectedIds.length} selected across pages. Select the same specimen cohort, then choose one reduction per physical coupon.</p>
        </div>
        <div className="flex-actions">
          <button type="button" className="button button-secondary" disabled={!visibleCandidateIds.length || busy || modelBusy}
            onClick={() => setSelectedIds((current) => [...new Set([...current, ...visibleCandidateIds])])}>Select visible cohort</button>
          <button type="button" className="text-button" disabled={!selectedIds.length || busy || modelBusy}
            onClick={() => setSelectedIds([])}>Clear selected runs</button>
        </div>
        {displayRuns.length > 0 && <ul className="flex-trend-run-list">{displayRuns.map((run) =>
          <li key={run.id}><span>{run.specimen_id || "Unnamed specimen"} · {run.print_run_id || "Batch missing"} · {run.source_filename || run.id}</span>
            <button type="button" className="text-button" onClick={() => toggleRun(run.id, false)}>Remove</button></li>)}</ul>}
      </div>
      <div className="flex-actions">
        <button className="button button-primary" disabled={!canSubmit}>
          {modelBusy ? "Estimating response…" : "Run conditional response analysis"}
        </button>
        {status !== "idle" && <span role="status">{status}{jobId ? ` · attempt ${jobId}` : ""}</span>}
      </div>
      {error && <p role="alert" className="flex-trend-error">{error}</p>}
    </form>
    {result && <>
      <div className="flex-trend-result-heading">
        <div><h3>{result.report.title}</h3>
          <p>Saved immutable analysis Run <code>{result.runId}</code></p></div>
        <div className="flex-actions">
          <button className="button button-secondary" onClick={() => download(
            `flexure-trend-${result.runId}.json`, JSON.stringify(result.report, null, 2), "application/json",
          )}>Download result JSON</button>
          <button className="button button-secondary" onClick={() => download(
            `flexure-trend-${result.runId}-conditional-effects.csv`, conditionalCsv(result.report), "text/csv;charset=utf-8",
          )}>Conditional effects CSV</button>
          <button className="button button-secondary" onClick={() => download(
            `flexure-trend-${result.runId}-specimens.csv`, specimensCsv(result.report), "text/csv;charset=utf-8",
          )}>Included specimens CSV</button>
        </div>
      </div>
      <div className="flex-trend-summary">
        <p><strong>{result.report.specimen_count}</strong> specimens from <strong>{result.report.print_batch_count}</strong> production batches · {result.report.outcome} in {result.report.unit}</p>
        <p>{result.report.source_origin} · {result.report.material_form} · {result.report.evidence_type} · {result.report.excluded_count} excluded rows</p>
        <p>Estimated change for each {format(result.report.effect_step)} {factorLabel(result.report.focal_factor)} increase, by {factorLabel(result.report.moderator_factor)}.</p>
      </div>
      <h4>Conditional effect with 95% confidence interval</h4>
      <ConditionalEffectChart result={result.report} />
      <h4>Supported fitted response surface</h4>
      <ResponseSurfaceChart result={result.report} />
      <details className="flex-section" open>
        <summary>Conditional effects table</summary>
        <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Conditional effect estimates">
          <table><thead><tr><th scope="col">{factorLabel(result.report.moderator_factor)}</th>
            <th scope="col">Change per {format(result.report.effect_step)} {factorLabel(result.report.focal_factor)}</th>
            <th scope="col">95% confidence interval</th></tr></thead>
            <tbody>{result.report.conditional_effects.map((row) => <tr key={row.moderator_value}>
              <th scope="row">{format(row.moderator_value)}</th><td>{format(row.percent_change)}%</td>
              <td>{format(row.ci_low_percent)}% to {format(row.ci_high_percent)}%</td></tr>)}</tbody>
          </table>
        </div>
      </details>
      <details className="flex-section">
        <summary>Model terms and diagnostics</summary>
        <p>{String(result.report.fit.uncertainty ?? "Uncertainty details unavailable")}. The chart shows fitted mean-response intervals; it does not show prediction intervals.</p>
        <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Response model coefficient estimates">
          <table><thead><tr><th scope="col">Model term</th><th scope="col">Log-scale estimate</th><th scope="col">Robust standard error</th><th scope="col">95% interval</th></tr></thead>
            <tbody>{result.report.terms.map((term) => <tr key={term.term}><th scope="row">{term.term}</th>
              <td>{format(term.estimate_log_scale)}</td><td>{format(term.standard_error_robust)}</td>
              <td>{format(term.ci_low_log_scale)} to {format(term.ci_high_log_scale)}</td></tr>)}</tbody>
          </table>
        </div>
        {result.report.warnings.map((warning, index) => <p role="note" key={index}>{warning}</p>)}
      </details>
    </>}
  </details>;
}
