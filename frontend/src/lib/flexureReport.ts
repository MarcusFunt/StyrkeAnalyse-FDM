import { explainReason, isRecord, metricLabels, sourceLabel, type FlexureRun, type Origin } from "./flexure";

export function flexureMetricLabel(key: string, origin: Origin): string {
  if (key === "flexural_strength_mpa") {
    if (origin === "synthetic") return "Synthetic flexural strength (rule outcome)";
    if (origin === "published") return "Project-qualified flexural strength";
  }
  return metricLabels[key] ?? key.replaceAll("_", " ");
}

function cell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "Not recorded";
  return String(value).replace(/[\r\n\t]+/g, " ").replace(/[\\|`\[\]<>*_]/g, "\\$&");
}

const equationNumber = new Intl.NumberFormat("en-GB", { useGrouping: false, maximumSignificantDigits: 8 });

function workedCalculations(result: FlexureRun["result"]): string[] {
  const { span_mm: length, width_mm: width, depth_mm: depth } = result.metadata;
  if (![length, width, depth].every((n) => Number.isFinite(n) && n > 0)) return [];
  const text = (value: number) => equationNumber.format(value);
  const [l, b, h] = [length, width, depth].map(text);
  const metric = (key: string) => {
    const value = result.metrics[key]?.value;
    return typeof value === "number" && Number.isFinite(value) ? value : undefined;
  };
  const agrees = (calculated: number, stored: number | undefined): stored is number =>
    stored !== undefined && Number.isFinite(calculated)
    && Math.abs(calculated - stored) <= Math.max(Math.abs(calculated), Math.abs(stored), 1e-12) * 1e-8;
  const lines: string[] = [];
  for (const [prefix, label] of [
    ["peak", "Observed peak"], ["break", "Documented break"], ["conventional", "Conventional deflection"],
  ] as const) {
    const force = metric(prefix + "_force_n");
    if (force === undefined) continue;
    const rows = result.metrics[prefix + "_force_n"].rows;
    const source = rows.length ? "; source " + (rows.length === 1 ? "row " : "rows ") + rows.join(", ") : "";
    const moment = metric(prefix + "_moment_n_mm");
    const stress = metric(prefix === "peak" ? "peak_nominal_stress_mpa" : prefix + "_stress_mpa");
    const calculations: string[] = [];
    if (agrees(force * length / 4, moment)) {
      calculations.push("- `M = F × L / 4 = " + text(force) + " × " + l + " / 4 = " + text(moment) + " N·mm`");
    }
    if (agrees(3 * force * length / (2 * width * depth ** 2), stress)) {
      calculations.push("- `σ_nom = 3 × F × L / (2 × b × h²) = 3 × " + text(force) + " × " + l +
        " / (2 × " + b + " × " + h + "²) = " + text(stress) + " MPa`");
    }
    if (calculations.length) lines.push("### " + label, "", "Force used: " + text(force) + " N" + source + ".", "", ...calculations, "");
  }
  const slope = metric("slope_n_per_mm");
  const targets = result.chord_targets_mm;
  if (slope !== undefined && slope > 0 && !result.metrics.slope_n_per_mm.reason && targets
    && targets.every(Number.isFinite) && targets[1] > targets[0]) {
    const rows = result.metrics.slope_n_per_mm.rows;
    const rigidity = metric("rigidity_n_mm2");
    const modulus = metric("modulus_mpa");
    lines.push("### Elastic chord", "",
      "Deflection targets: " + targets.map(text).join(" to ") + " mm"
        + (rows.length ? "; crossing evidence rows " + rows.join(", ") : "") + ".", "",
      "- `k = ΔF / Δδ = " + text(slope) + " N/mm` (sealed chord slope).");
    if (agrees(slope * length ** 3 / 48, rigidity)) {
      lines.push("- `EI = k × L³ / 48 = " + text(slope) + " × " + l + "³ / 48 = " + text(rigidity) + " N·mm²`");
    }
    if (agrees(slope * length ** 3 / (4 * width * depth ** 3), modulus)) {
      lines.push("- `E_app = k × L³ / (4 × b × h³) = " + text(slope) + " × " + l +
        "³ / (4 × " + b + " × " + h + "³) = " + text(modulus) + " MPa`");
    }
    lines.push("");
  }
  return lines;
}

export function buildFlexureRunReport(run: FlexureRun): string {
  const x = run.result;
  const m = x.metadata;
  const lines = [
    "# Three-point bending result",
    "",
    "Source: **" + sourceLabel(m.source_origin) + "**",
    m.source_origin === "published" ? "External reference only. This is not a qualified project strength result."
      : m.source_origin === "synthetic" ? "Software test data only. These are not laboratory measurements."
        : "Check the run's evidence and eligibility before quoting a qualified property.",
    "",
    "| Test details | Value |",
    "|---|---|",
    ...([
      ["Specimen", m.specimen_id], ["Build orientation", m.orientation], ["Configuration", m.configuration_id],
      ["Campaign", m.campaign_id], ["Print batch", m.print_run_id], ["Native test", m.raw_run_id],
      ["Protocol", m.protocol_id + " v" + m.protocol_version], ["Source file", run.sourceName],
      ["Reported specimen geometry (span × width × depth)", [m.span_mm, m.width_mm, m.depth_mm].join(" × ") + " mm"],
      ["Displacement reference", m.machine.displacement_reference],
      ["Loading source rows", m.window.loading_start_row + "–" + m.window.loading_end_row],
    ].map(([label, value]) => "| " + label + " | " + cell(value) + " |")),
    "",
    "| Metric | Value | Source rows | Qualification or reason |",
    "|---|---:|---|---|",
    ...Object.entries(x.metrics).map(([key, metric]) => "| " + cell(flexureMetricLabel(key, m.source_origin)) +
      " | " + (metric.value === null ? "Unavailable" : cell(metric.value + " " + metric.unit)) +
      " | " + (metric.rows.join(", ") || "—") + " | " + cell(metric.reason ? explainReason(metric.reason) : "—") + " |"),
  ];
  const calculations = workedCalculations(x);
  if (calculations.length) {
    lines.push("", "## Worked calculations", "",
      "For this rectangular three-point setup, L is support span, b is specimen width and h is loaded depth. Inputs are in N and mm. Values below are rounded for display; their eligibility remains as recorded in the metric table.", "",
      ...calculations);
  }
  if (x.metrics.loading_net_work_j) {
    lines.push("", "Net work is a signed integral over the declared loading window, not fracture energy.");
  }
  if (m.source_origin === "published" && isRecord(m.published_source)) {
    lines.push("", "Publication: " + cell(m.published_source.citation), "Dataset: " + cell(m.published_source.dataset_uri));
  }
  lines.push("", "## Evidence and provenance", "", ...([
    ["Run ID", run.id], ["Processing ID", x.processing_id], ["Raw SHA-256", x.raw_sha256],
    ["Reducer", x.reducer_version], ["Stage source revision", run.gitCommit], ["Stage image", run.imageDigest],
  ].map(([label, value]) => "- " + label + ": " + cell(value))));
  if (x.exclusion_reason) lines.push("- Exclusion: " + cell(x.exclusion_reason));
  for (const flag of x.quality_flags) lines.push("- " + cell(explainReason(flag)));
  return lines.join("\n") + "\n";
}
