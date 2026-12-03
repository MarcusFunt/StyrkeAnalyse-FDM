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
