import { useRef, useState, type FormEvent } from "react";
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
  focal_start?: number;
  focal_end?: number;
  support_kind?: string;
  mechanics_fixed_direct_change_percent?: number | null;
};

type SurfacePoint = Record<string, number | string> & {
  predicted_geometric_mean: number;
  ci_low: number;
  ci_high: number;
  unit: string;
  observed_specimen_count?: number;
  support_kind?: string;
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
  excluded_runs?: { run_id: string; reason: string }[];
  covariates?: string[];
  reference_settings?: {
    covariates: Record<string, unknown>;
    print_batch_id: string | null;
    specimen_count: number;
    support_policy: string;
    run_ids?: string[];
  } | null;
  observed_cells?: Array<{
    focal_value: number;
    moderator_value: number;
    specimen_count: number;
    in_reference_stratum: boolean;
    reference_specimen_count?: number;
  }>;
  mechanics_note?: {
    message: string;
    dependencies: Record<string, number>;
    selected_dependencies: string[];
    recommended_outcome: string;
    focal_power_at_fixed_direct_outcome?: number | null;
  } | null;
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
  const raw = value == null ? "" : typeof value === "object" ? JSON.stringify(value) : String(value);
  // Opening a source-name column in spreadsheet software must not execute it as a formula.
  const text = typeof value === "string" && /^[\s]*[=+@-]|^[\t\r\n]/.test(raw) ? "'" + raw : raw;
  return '"' + text.replaceAll('"', '""') + '"';
}

function csvRows(columns: string[], rows: Record<string, unknown>[]): string {
  return [columns.map(csvCell).join(","), ...rows.map((row) =>
    columns.map((key) => csvCell(row[key])).join(","),
  )].join("\r\n") + "\r\n";
}

function conditionalCsv(result: TrendResult, runId: string): string {
  const columns = ["analysis_run_id", "outcome", "outcome_unit", "focal_factor", "moderator_factor",
    "moderator_value", "focal_step", "focal_start", "focal_end", "support_kind",
    "percent_change", "ci_low_percent", "ci_high_percent", "mechanics_fixed_direct_change_percent", "uncertainty_method"];
  return csvRows(columns, result.conditional_effects.map((row) => ({
    ...row, analysis_run_id: runId, outcome: result.outcome, outcome_unit: result.unit,
    focal_factor: result.focal_factor, moderator_factor: result.moderator_factor,
    uncertainty_method: result.fit.uncertainty,
  })));
}

function surfaceCsv(result: TrendResult, runId: string): string {
  const columns = ["analysis_run_id", "outcome", result.focal_factor, result.moderator_factor,
    "predicted_geometric_mean", "ci_low", "ci_high", "unit", "observed_specimen_count", "support_kind",
    "reference_settings", "uncertainty_method"];
  return csvRows(columns, result.prediction_grid.map((row) => ({
    ...row, analysis_run_id: runId, outcome: result.outcome, reference_settings: result.reference_settings,
    uncertainty_method: result.fit.uncertainty,
  })));
}

function specimensCsv(result: TrendResult, runId: string): string {
  const columns = ["analysis_run_id", "run_id", "study_id", "group_id", "specimen_id", "source_origin",
    "evidence_type", "material_form", result.focal_factor, result.moderator_factor,
    ...(result.covariates ?? []), "outcome", "value", "unit"];
  const extra = result.included_specimens.flatMap((row) => Object.keys(row));
  return csvRows([...new Set([...columns, ...extra.sort()])], result.included_specimens.map((row) => ({
    ...row, analysis_run_id: runId,
  })));
}

function saveDownload(name: string, body: string, mime: string) {
  const url = URL.createObjectURL(new Blob([body], { type: mime }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  // Give the browser time to consume the URL before revoking it.
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function outcomeLabel(key: string) {
  return OUTCOMES.find(([value]) => value === key)?.[1] ?? key.replaceAll("_", " ");
}

function supportLabel(value?: string) {
  return value ? value.replaceAll("_", " ") : "Not classified in saved run";
}

function metadataValue(value: unknown) {
  if (value == null || value === "") return "Not recorded";
  if (typeof value === "number") return format(value, 6);
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function ConditionalEffectChart({ result, connectPoints = false }: { result: TrendResult; connectPoints?: boolean }) {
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
  const x = (value: number) => pad.left + (xMax === xMin ? 0.5 : (value - xMin) / (xMax - xMin)) * plotWidth;
  const y = (value: number) => pad.top + (yMax - value) / (yMax - yMin || 1) * plotHeight;
  const line = rows.map((row) => `${x(row.moderator_value)},${y(row.percent_change)}`).join(" ");
  const ticks = Array.from({ length: 5 }, (_, index) => yMin + (yMax - yMin) * index / 4);
  const moderatorTicks = [...new Set([xMin, xMax])];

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
      {connectPoints && <polyline points={line} fill="none" stroke="#146d72" strokeWidth="2" strokeDasharray="4 4" />}
      {rows.map((row) => <g key={row.moderator_value}>
        <line x1={x(row.moderator_value)} x2={x(row.moderator_value)}
          y1={y(row.ci_low_percent)} y2={y(row.ci_high_percent)} stroke="#146d72" strokeWidth="2" />
        <line x1={x(row.moderator_value) - 5} x2={x(row.moderator_value) + 5}
          y1={y(row.ci_low_percent)} y2={y(row.ci_low_percent)} stroke="#146d72" />
        <line x1={x(row.moderator_value) - 5} x2={x(row.moderator_value) + 5}
          y1={y(row.ci_high_percent)} y2={y(row.ci_high_percent)} stroke="#146d72" />
        <circle cx={x(row.moderator_value)} cy={y(row.percent_change)} r="5" fill={row.support_kind?.includes("interpolat") ? "white" : "#b4551c"} stroke="#146d72" strokeWidth="2">
          <title>{`${factorLabel(result.moderator_factor)} ${format(row.moderator_value)}: ${format(row.percent_change)}% (95% CI ${format(row.ci_low_percent)} to ${format(row.ci_high_percent)}%) · ${supportLabel(row.support_kind)}`}</title>
        </circle>
      </g>)}
      {moderatorTicks.map((tick) => <text key={tick} x={x(tick)} y={height - pad.bottom + 18}
        textAnchor="middle" fontSize="10" fill="#435a61">{format(tick, 5)}</text>)}
      <text x={width / 2} y={height - 13} textAnchor="middle" fontSize="12" fill="#243b42">
        {factorLabel(result.moderator_factor)}
      </text>
      <text transform={`translate(18 ${height / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="#243b42">
        Change per declared step (%)
      </text>
    </svg>
    <figcaption>Bars are pointwise 95% confidence intervals for fitted mean contrasts, not future-specimen prediction intervals. Hollow markers denote modeled interpolation.</figcaption>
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
  const xMin = xValues[0], xMax = xValues[xValues.length - 1];
  const yMin = yValues[0], yMax = yValues[yValues.length - 1];
  // Numeric predictors can have irregularly spaced observed levels. Preserve their actual coordinates,
  // rather than using evenly spaced category slots (which visually stretches narrow gaps).
  const normalized = (value: number, min: number, max: number) => max === min ? 0.5 : (value - min) / (max - min);
  const x = (value: number) => pad.left + 12 + normalized(value, xMin, xMax) * (plotWidth - 24);
  const y = (value: number) => pad.top + 10 + (1 - normalized(value, yMin, yMax)) * (plotHeight - 20);
  const minSpacing = (values: number[], coordinate: (value: number) => number) => {
    const gaps = values.slice(1).map((value, i) => Math.abs(coordinate(value) - coordinate(values[i])));
    return gaps.length ? Math.min(...gaps) : 30;
  };
  const cellWidth = Math.max(2, Math.min(20, minSpacing(xValues, x) * 0.88));
  const cellHeight = Math.max(2, Math.min(18, minSpacing(yValues, y) * 0.88));

  return <figure className="trend-chart">
    <svg viewBox={`0 0 ${width} ${height}`} role="img"
      aria-label={`Supported response surface for ${result.outcome}; fill color represents predicted geometric mean in ${result.unit}. Unsupported factor combinations are omitted.`}>
      {points.map((point) => {
        return <rect key={`${point[xKey]}-${point[yKey]}`}
          x={x(Number(point[xKey])) - cellWidth / 2} y={y(Number(point[yKey])) - cellHeight / 2}
          width={cellWidth} height={cellHeight}
          fill={color(point.predicted_geometric_mean)} stroke={point.observed_specimen_count ? "#243b42" : "white"}>
          <title>{`${factorLabel(xKey)} ${format(Number(point[xKey]))}; ${factorLabel(yKey)} ${format(Number(point[yKey]))}; predicted geometric mean ${format(point.predicted_geometric_mean)} ${point.unit}; 95% CI ${format(point.ci_low)} to ${format(point.ci_high)}; ${supportLabel(point.support_kind)}`}</title>
        </rect>;
      })}
      <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} stroke="#536970" />
      <line x1={pad.left} x2={pad.left} y1={pad.top} y2={height - pad.bottom} stroke="#536970" />
      <text x={width / 2} y={height - 13} textAnchor="middle" fontSize="12" fill="#243b42">{factorLabel(xKey)}</text>
      <text transform={`translate(18 ${height / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="#243b42">{factorLabel(yKey)}</text>
      {[...new Set([xMin, xMax])].map((tick) => <text key={tick} x={x(tick)} y={height - pad.bottom + 18}
        textAnchor="middle" fontSize="10" fill="#435a61">{format(tick, 5)}</text>)}
      {[...new Set([yMin, yMax])].map((tick) => <text key={tick} x={pad.left - 8} y={y(tick) + 4}
        textAnchor="end" fontSize="10" fill="#435a61">{format(tick, 5)}</text>)}
    </svg>
    <figcaption>Color shows the fitted geometric mean, from {format(valueMin, 5)} to {format(valueMax, 5)} {result.unit}. Outlined cells have observations at the displayed settings. See the table for exact values, reference support and confidence intervals.</figcaption>
  </figure>;
}

export function TrendReportView({ result, runId, download = saveDownload, historical = false }: {
  result: TrendResult;
  runId: string;
  download?: (name: string, body: string, mime: string) => void;
  historical?: boolean;
}) {
  const [connectPoints, setConnectPoints] = useState(false);
  const [observedOnly, setObservedOnly] = useState(false);
  const showObservedControl = result.prediction_grid.some((point) => point.observed_specimen_count !== undefined);
  const showConnectControl = result.conditional_effects.some((point) => point.support_kind === "interpolated");
  const chart = observedOnly ? {
    ...result,
    conditional_effects: result.conditional_effects.filter((row) => row.support_kind === "observed"),
    prediction_grid: result.prediction_grid.filter((row) => Number(row.observed_specimen_count) > 0),
  } : result;
  const evidence = result.reference_settings;
  const excluded = result.excluded_runs ?? [];
  function save(extension: string, body: string, mime: string) {
    download(`flexure-trend-${runId}${extension}`, body, mime);
  }
  return <section className="flex-trend-report">
    <div className="flex-trend-result-heading">
      <div>{historical ? <><h4>Conditional response results</h4><p>{result.title}</p></> : <h3>{result.title}</h3>}
        <p>Saved immutable analysis Run <code>{runId}</code></p></div>
      <div className="flex-actions">
        <button type="button" className="button button-secondary" onClick={() =>
          save(".json", JSON.stringify(result, null, 2), "application/json")}>Download result JSON</button>
        <button type="button" className="button button-secondary" onClick={() =>
          save("-conditional-effects.csv", conditionalCsv(result, runId), "text/csv;charset=utf-8")}>Conditional effects CSV</button>
        <button type="button" className="button button-secondary" onClick={() =>
          save("-surface.csv", surfaceCsv(result, runId), "text/csv;charset=utf-8")}>Response surface CSV</button>
        <button type="button" className="button button-secondary" onClick={() =>
          save("-specimens.csv", specimensCsv(result, runId), "text/csv;charset=utf-8")}>Included specimens CSV</button>
      </div>
    </div>
    <div className="flex-trend-summary">
      <p><strong>{result.specimen_count}</strong> specimens from <strong>{result.print_batch_count}</strong> production {result.print_batch_count === 1 ? "batch" : "batches"} · {outcomeLabel(result.outcome)}</p>
      <p>{result.source_origin} · {result.material_form} · {result.evidence_type} · {result.excluded_count} excluded rows</p>
      <p>Estimated change for each {format(result.effect_step)} increase in {factorLabel(result.focal_factor)}, by {factorLabel(result.moderator_factor)}.</p>
    </div>
    <div className="flex-trend-evidence">
      <h4>Evidence and interpretation</h4>
      <p>Exploratory association, not evidence that changing a factor caused the result. Keep the matched flat/upright comparison separate.</p>
      <p><strong>Uncertainty:</strong> {metadataValue(result.fit.uncertainty)}. These are fitted mean intervals, not future-specimen intervals.</p>
      {result.fit.batch_uncertainty != null && <p><strong>Between-batch uncertainty:</strong> {metadataValue(result.fit.batch_uncertainty)}.</p>}
      {result.mechanics_note && <p role="note"><strong>Geometry-derived outcome:</strong> {result.mechanics_note.message}
        {" "}For as-tested performance, compare {outcomeLabel(result.mechanics_note.recommended_outcome)}.</p>}
      {result.warnings.map((warning, index) => <p role="note" key={index}>{warning}</p>)}
      <p><strong>Fit:</strong> rank {metadataValue(result.fit.design_rank)} of {metadataValue(result.fit.design_columns)} design columns
        {" · "}residual degrees of freedom {metadataValue(result.fit.residual_degrees_of_freedom)}
        {" · "}condition number {metadataValue(result.fit.condition_number)}
        {" · "}adjusted log-scale R² {metadataValue(result.fit.adjusted_r_squared_log_scale)}.</p>
      {evidence ? <>
        <p><strong>Reference for predictions:</strong> {metadataValue(evidence.specimen_count)} specimens
          {evidence.print_batch_id ? ` · print batch ${evidence.print_batch_id}` : ""}.</p>
        <p>{evidence.support_policy}</p>
        {Object.keys(evidence.covariates).length > 0 && <dl className="flex-trend-reference">{Object.entries(evidence.covariates).map(([field, value]) =>
          <div key={field}><dt>{factorLabel(field)}</dt><dd>{metadataValue(value)}</dd></div>)}</dl>}
      </> : <p role="note">This saved run does not record reference settings or classify prediction support. Treat its charts as historical output, not report-ready evidence.</p>}
      {Boolean(result.observed_cells?.length) && <details>
        <summary>Observed factor settings and specimen counts</summary>
        <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Observed factor settings">
          <table><thead><tr><th scope="col">{factorLabel(result.focal_factor)}</th><th scope="col">{factorLabel(result.moderator_factor)}</th>
            <th scope="col">Specimens</th><th scope="col">Within reference</th></tr></thead>
          <tbody>{result.observed_cells?.map((row, i) => <tr key={i}>
            <td>{format(row.focal_value, 6)}</td><td>{format(row.moderator_value, 6)}</td>
            <td>{row.specimen_count}</td><td>{row.reference_specimen_count ?? (row.in_reference_stratum ? "Yes" : "No")}</td></tr>)}</tbody></table>
        </div>
      </details>}
      <details>
        <summary>Included specimens ({result.specimen_count})</summary>
        <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Included trend specimens">
          <table><thead><tr><th scope="col">Specimen</th><th scope="col">Study / group</th><th scope="col">Batch</th>
            <th scope="col">{factorLabel(result.focal_factor)}</th><th scope="col">{factorLabel(result.moderator_factor)}</th>
            <th scope="col">Loading stop</th><th scope="col">Outcome</th><th scope="col">Immutable Run ID</th></tr></thead>
          <tbody>{result.included_specimens.map((row) => <tr key={row.run_id}>
            <th scope="row">{row.specimen_id}</th><td>{row.study_id} / {row.group_id}</td>
            <td>{metadataValue(row.print_run_id)}</td><td>{metadataValue(row[result.focal_factor])}</td>
            <td>{metadataValue(row[result.moderator_factor])}</td><td>{metadataValue(row.loading_stop_reason)}</td><td>{format(row.value, 5)} {row.unit}</td><td><code>{row.run_id}</code></td>
          </tr>)}</tbody></table>
        </div>
      </details>
      <details open={Boolean(excluded.length)}>
        <summary>Excluded specimens ({result.excluded_count})</summary>
        {excluded.length ? <ul>{excluded.map((row) => <li key={row.run_id}><code>{row.run_id}</code> · {row.reason.replaceAll("_", " ")}</li>)}</ul>
          : <p>{result.excluded_count ? "Reasons were not recorded in this saved result." : "No specimen runs were excluded."}</p>}
      </details>
      <details>
        <summary>Model terms and diagnostics</summary>
        <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Response model coefficient estimates">
          <table><thead><tr><th scope="col">Model term</th><th scope="col">Log-scale estimate</th>
            <th scope="col">Robust standard error</th><th scope="col">95% interval</th></tr></thead>
          <tbody>{result.terms.map((term) => <tr key={term.term}><th scope="row">{term.term}</th>
            <td>{format(term.estimate_log_scale)}</td><td>{format(term.standard_error_robust)}</td>
            <td>{format(term.ci_low_log_scale)} to {format(term.ci_high_log_scale)}</td></tr>)}</tbody></table>
        </div>
      </details>
    </div>
    <div className="flex-actions flex-trend-plot-controls">
      {showObservedControl && <label><input type="checkbox" checked={observedOnly} onChange={(event) =>
        setObservedOnly(event.target.checked)} /> Show observed settings only</label>}
      {showConnectControl && !observedOnly && <label><input type="checkbox" checked={connectPoints} onChange={(event) =>
        setConnectPoints(event.target.checked)} /> Connect the fitted contrast points (visual guide only)</label>}
    </div>
    <h4>Conditional effect with 95% confidence interval</h4>
    <ConditionalEffectChart result={chart} connectPoints={showConnectControl && !observedOnly && connectPoints} />
    <h4>Fitted response surface</h4>
    {observedOnly && !chart.prediction_grid.length
      ? <p>No surface points were measured at the reference settings. Turn off “Show observed settings only” to see interpolation.</p>
      : <ResponseSurfaceChart result={chart} />}
    <details className="flex-section" open>
      <summary>Conditional effects table</summary>
      <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Conditional effect estimates">
        <table><thead><tr><th scope="col">{factorLabel(result.moderator_factor)}</th>
          <th scope="col">Focal interval</th><th scope="col">Estimated change</th>
          <th scope="col">95% confidence interval</th><th scope="col">Support</th>
          {result.mechanics_note && <th scope="col">Geometry-only change at fixed direct outcome</th>}</tr></thead>
          <tbody>{chart.conditional_effects.map((row) => <tr key={row.moderator_value}>
            <th scope="row">{format(row.moderator_value)}</th><td>{row.focal_start !== undefined && row.focal_end !== undefined
              ? `${format(row.focal_start, 5)} to ${format(row.focal_end, 5)}` : `Step ${format(row.focal_step)}`}</td>
            <td>{format(row.percent_change)}%</td><td>{format(row.ci_low_percent)}% to {format(row.ci_high_percent)}%</td>
            <td>{supportLabel(row.support_kind)}</td>{result.mechanics_note && <td>{row.mechanics_fixed_direct_change_percent == null ? "—" : `${format(row.mechanics_fixed_direct_change_percent)}%`}</td>}</tr>)}</tbody></table>
      </div>
    </details>
    <details className="flex-section">
      <summary>Response surface table</summary>
      <div className="table-scroll flex-scroller" tabIndex={0} role="region" aria-label="Response surface estimates">
        <table><thead><tr><th scope="col">{factorLabel(result.focal_factor)}</th><th scope="col">{factorLabel(result.moderator_factor)}</th>
          <th scope="col">Fitted geometric mean</th><th scope="col">95% confidence interval</th><th scope="col">Support</th></tr></thead>
        <tbody>{chart.prediction_grid.map((row) => <tr key={`${row[result.focal_factor]}-${row[result.moderator_factor]}`}>
          <td>{metadataValue(row[result.focal_factor])}</td><td>{metadataValue(row[result.moderator_factor])}</td>
          <td>{format(row.predicted_geometric_mean, 5)} {row.unit}</td><td>{format(row.ci_low, 5)} to {format(row.ci_high, 5)} {row.unit}</td>
          <td>{supportLabel(row.support_kind)}</td></tr>)}</tbody></table>
      </div>
    </details>
    <p>Keep the result JSON with the CSV extracts. It contains the immutable source links, full model settings and evidence limitations.</p>
  </section>;
}

export default function FlexureTrends({ runs, pageLoading, busy, apiReady, runnerDetail, hash, base64, download }: {
  runs: FlexureRunSummary[];
  pageLoading: boolean;
  busy: boolean;
  apiReady: boolean;
  runnerDetail: string;
  hash: (buffer: ArrayBuffer) => Promise<string>;
  base64: (buffer: ArrayBuffer) => string;
  download: (name: string, body: string, mime: string) => void;
}) {
  const [origin, setOrigin] = useState<Origin>("laboratory");
  const [campaign, setCampaign] = useState("");
  const [materialForm, setMaterialForm] = useState<MaterialForm | "">("");
  const [evidenceType, setEvidenceType] = useState<EvidenceType | "">("");
  const [selectedRuns, setSelectedRuns] = useState<FlexureRunSummary[]>([]);
  const [title, setTitle] = useState("Conditional flexure response");
  const [outcome, setOutcome] = useState("peak_force_n");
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

  const inFlight = useRef(false);
  const successful = runs.filter((run) => run.status === "succeeded");
  const selectedIds = selectedRuns.map((run) => run.id);
  const selectedIdSet = new Set(selectedIds);
  const campaigns = [...new Set([campaign, ...successful
    .filter((run) => run.source_origin === origin)
    .map((run) => run.campaign_id)].filter((value): value is string => Boolean(value)))].sort();
  const campaignRuns = successful.filter((run) =>
    run.source_origin === origin && run.campaign_id === campaign);
  const materialForms = [...new Set([materialForm, ...campaignRuns
    .map((run) => run.material_form)].filter((value): value is MaterialForm => Boolean(value)))].sort();
  const evidenceTypes = [...new Set([evidenceType, ...campaignRuns
    .filter((run) => run.material_form === materialForm)
    .map((run) => run.evidence_type)].filter((value): value is EvidenceType => Boolean(value)))].sort();
  // Keep the explicitly chosen cohort stable even on empty/off-cohort pages.
  const effectiveEvidence = evidenceType || (evidenceTypes.length === 1 ? evidenceTypes[0] : "");
  const candidates = campaignRuns.filter((run) =>
    run.material_form === materialForm && (run.evidence_type === effectiveEvidence));
  const visibleCandidateIds = new Set(candidates.map((run) => run.id));
  const noRoom = selectedRuns.length >= 250;
  const tooManyVisible = new Set([...selectedIds, ...visibleCandidateIds]).size > 250;
  const minimum = Number(minimumSpecimens);
  const selectionReady = Number.isInteger(minimum) && minimum >= 8 && minimum <= 250 &&
    selectedIds.length >= minimum && selectedIds.length <= 250;

  function resetResult() {
    setResult(null);
    setError("");
  }

  function resetCohort() {
    setSelectedRuns([]);
    resetResult();
  }

  function toggleRun(run: FlexureRunSummary, selected: boolean) {
    if (busy || inFlight.current) return;
    if (selected) setEvidenceType(effectiveEvidence);
    resetResult();
    setSelectedRuns((current) => selected
      ? current.some((item) => item.id === run.id) || current.length >= 250 ? current : [...current, run]
      : current.filter((value) => value.id !== run.id));
  }

  async function analyze(event: FormEvent) {
    event.preventDefault();
    if (!apiReady || busy || inFlight.current || !campaign || !materialForm || materialForm === "unknown" || !effectiveEvidence || focalFactor === moderatorFactor) return;
    resetResult();
    if (!selectionReady) {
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
      evidence_type: effectiveEvidence,
      outcome,
      focal_factor: focalFactor,
      moderator_factor: moderatorFactor,
      covariates,
      effect_step: step,
      grid_points: 5,
      minimum_specimens: minimum,
      include_print_batch_fixed_effects: includeBatchEffects,
    };
    inFlight.current = true;
    setJobId("");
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
    } finally {
      inFlight.current = false;
    }
  }

  function changeCohort<T extends string>(setter: (value: T) => void, value: T) {
    setter(value);
    resetCohort();
  }

  function changeMaterial(value: MaterialForm | "") {
    const choices = [...new Set(campaignRuns.filter((run) => run.material_form === value)
      .map((run) => run.evidence_type).filter((type): type is EvidenceType => Boolean(type)))];
    setMaterialForm(value);
    setEvidenceType(choices.length === 1 ? choices[0] : "");
    resetCohort();
  }

  const modelBusy = status === "queued" || status === "running";
  const canSubmit = apiReady && !busy && !modelBusy && campaign && materialForm &&
    materialForm !== "unknown" && Boolean(effectiveEvidence) && selectionReady && focalFactor !== moderatorFactor;

  return <details className="flex-section flexure-trends">
    <summary>Conditional response and factor influence</summary>
    <p>Fits an exploratory, first-order log-response interaction to one row per physical specimen. It estimates how the selected focal-factor contrast changes across the moderator, within observed support.</p>
    {!apiReady && <p role="status">{runnerDetail}</p>}
    <form className="flex-trend-form" onSubmit={(event) => void analyze(event)} onChange={resetResult}>
      <fieldset disabled={busy || modelBusy}>
        <legend>Choose one evidence cohort</legend>
        <label className="field"><span>Origin</span><select value={origin}
          onChange={(event) => { setOrigin(event.target.value as Origin); setCampaign(""); setMaterialForm(""); setEvidenceType(""); resetCohort(); }}>
          {(Object.keys(ORIGIN_LABELS) as Origin[]).map((value) => <option key={value} value={value}>{ORIGIN_LABELS[value]}</option>)}
        </select></label>
        <label className="field"><span>Campaign</span><select value={campaign}
          onChange={(event) => { setCampaign(event.target.value); setMaterialForm(""); setEvidenceType(""); resetCohort(); }}>
          <option value="">Select a campaign</option>
          {campaigns.map((value) => <option key={value} value={value}>{value}</option>)}
        </select></label>
        <label className="field"><span>Material / structure form</span><select value={materialForm}
          onChange={(event) => changeMaterial(event.target.value as MaterialForm | "")}>
          <option value="">Select a form</option>
          {materialForms.map((value) => <option key={value} value={value}>{FORM_LABELS[value]}</option>)}
        </select></label>
        <label className="field"><span>Evidence type</span><select value={effectiveEvidence}
          onChange={(event) => changeCohort(setEvidenceType, event.target.value as EvidenceType | "")}>
          <option value="">Select an evidence type</option>
          {evidenceTypes.map((value) => <option key={value} value={value}>{value === "raw_measurement" ? "Raw measurement" : "Digitized specimen trace"}</option>)}
        </select></label>
        <label className="field"><span>Analysis title</span><input value={title} maxLength={160} onChange={(event) => setTitle(event.target.value)} /></label>
        <label className="field"><span>Outcome</span><select value={outcome} onChange={(event) => setOutcome(event.target.value)}>
          {OUTCOMES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label className="field"><span>Focal factor</span><select value={focalFactor} onChange={(event) => { const factor = event.target.value; setFocalFactor(factor); setCovariates((current) => current.filter((key) => key !== factor)); }}>
          {FACTORS.map((factor) => <option key={factor.key} value={factor.key}>{factor.label}</option>)}
        </select></label>
        <label className="field"><span>Moderator</span><select value={moderatorFactor} onChange={(event) => { const factor = event.target.value; setModeratorFactor(factor); setCovariates((current) => current.filter((key) => key !== factor)); }}>
          {FACTORS.map((factor) => <option key={factor.key} value={factor.key}>{factor.label}</option>)}
        </select></label>
        <label className="field"><span>Focal-factor step</span><input type="number" step="any" min="0.000001" value={effectStep}
          onChange={(event) => setEffectStep(event.target.value)} /></label>
        <label className="field"><span>Minimum specimen count</span><input type="number" min="8" max="250" step="1" value={minimumSpecimens}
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
        {pageLoading && <p role="status">Loading this library page. Your selection is kept.</p>}
        <div className="flex-actions">
          <button type="button" className="button button-secondary"
            disabled={!visibleCandidateIds.size || busy || modelBusy || tooManyVisible}
            onClick={() => {
              if (inFlight.current) return;
              resetResult();
              setEvidenceType(effectiveEvidence);
              setSelectedRuns((current) => {
                const known = new Set(current.map((run) => run.id));
                const merged = [...current, ...candidates.filter((run) => !known.has(run.id))];
                return merged.length <= 250 ? merged : current;
              });
            }}>Select visible cohort</button>
          <button type="button" className="text-button" disabled={!selectedIds.length || busy || modelBusy}
            onClick={() => { resetResult(); setSelectedRuns([]); }}>Clear selected runs</button>
        </div>
        {tooManyVisible && <p>Select individually to stay below the 250-run limit.</p>}
        {candidates.length > 0 && <fieldset className="flex-trend-candidates" disabled={busy || modelBusy}>
          <legend>Choose specimens on this page</legend>
          <ul className="flex-trend-run-list">{candidates.map((run) => <li key={run.id}><label>
            <input type="checkbox" checked={selectedIdSet.has(run.id)}
              disabled={noRoom && !selectedIdSet.has(run.id)}
              onChange={(event) => toggleRun(run, event.target.checked)} />
            <span>{run.specimen_id || "Unnamed specimen"} · {run.print_run_id || "Batch missing"} · {run.source_filename || run.id}</span>
          </label></li>)}</ul>
        </fieldset>}
        {selectedRuns.length > 0 && <details>
          <summary>Review or remove selected runs ({selectedRuns.length})</summary>
          <ul className="flex-trend-run-list">{selectedRuns.map((run) => <li key={run.id}>
            <span>{run.specimen_id || "Unnamed specimen"} · {run.print_run_id || "Batch missing"} · {run.source_filename || run.id}
              {!visibleCandidateIds.has(run.id) ? " · Not on this page" : ""}</span>
            <button type="button" className="text-button" disabled={busy || modelBusy}
              aria-label={`Remove ${run.specimen_id || run.id} from selection`}
              onClick={() => toggleRun(run, false)}>Remove</button>
          </li>)}</ul>
        </details>}
      </div>
      <div className="flex-actions">
        <button className="button button-primary" disabled={!canSubmit}>
          {modelBusy ? "Estimating response…" : "Run conditional response analysis"}
        </button>
        {status !== "idle" && <span role="status">{status}{jobId ? ` · attempt ${jobId}` : ""}</span>}
      </div>
      {error && <p role="alert" className="flex-trend-error">{error}</p>}
    </form>
    {result && <TrendReportView key={result.runId} result={result.report} runId={result.runId} download={download} />}
  </details>;
}
