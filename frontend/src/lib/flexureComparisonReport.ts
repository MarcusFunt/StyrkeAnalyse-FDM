import { explainReason, metricLabels, numberLabel, sourceLabel, type FlexureRunSummary, type Origin } from "./flexure";

type SetupRow = Record<string, unknown> & { metric: string; unit: string };

export interface Comparison {
  setup_fields: string[];
  specimen_metrics: Array<SetupRow & {
    specimen_id: string; configuration_id: string; processing_id: string;
    value: number | null; eligible: boolean; reason: string | null; exclusion_reason: string | null;
  }>;
  groups: Array<SetupRow & {
    configuration_id: string; orientation: string; n_specimens: number; n_valid: number; mean: number | null; sample_sd: number | null;
  }>;
  contrasts: Array<SetupRow & { upright_minus_flat: number }>;
  unmatched_comparisons: Array<{ reason: string }>;
}

export interface ComparisonSelection {
  origin: Origin;
  campaign: string;
  flat: string;
  upright: string;
  evidence: string;
  runs: ReadonlyArray<Pick<FlexureRunSummary, "id" | "specimen_id" | "configuration_id">>;
  leftOut: ReadonlyArray<Pick<FlexureRunSummary, "id" | "specimen_id" | "configuration_id">>;
}

export interface ComparisonSnapshot {
  selection: ComparisonSelection;
  report: Comparison;
}

export function asComparisonJson({ selection, report }: ComparisonSnapshot): string {
  return JSON.stringify({
    export_schema: 1, data_origin: selection.origin, campaign_id: selection.campaign,
    flat_configuration_id: selection.flat, upright_configuration_id: selection.upright,
    pair_evidence_id: selection.evidence, selected_run_ids: selection.runs.map((run) => run.id), report,
  }, null, 2) + "\n";
}

function escapeMarkdown(value: unknown): string {
  return String(value ?? "—").replace(/\s+/g, " ").trim()
    .replace(/[\\`*_[\]{}<>()|~!&#]/g, "\\$&");
}

function table(headers: string[], rows: unknown[][]): string[] {
  return [
    "| " + headers.join(" | ") + " |",
    "| " + headers.map(() => "---").join(" | ") + " |",
    ...rows.map((row) => "| " + row.map(escapeMarkdown).join(" | ") + " |"),
  ];
}

const metricName = (key: string) => metricLabels[key] ?? key.replaceAll("_", " ");
const signed = (value: number) => (value > 0 ? "+" : "") + numberLabel(value);
const setupLabels: Record<string, string> = {
  protocol_id: "Protocol", protocol_version: "Protocol version", profile: "Specimen profile",
  rate_mm_min: "Rate (mm/min)", span_mm: "Span (mm)", instrument_id: "Instrument",
  fixture_id: "Fixture", displacement_method: "Displacement method",
  displacement_reference: "Displacement reference", reducer_version: "Reducer version",
};

export function asComparisonMarkdown({ selection, report }: ComparisonSnapshot): string {
  const strata = new Map<string, { id: string; row: SetupRow }>();
  const setupKey = (row: SetupRow) => JSON.stringify(report.setup_fields.map((field) => row[field] ?? null));
  for (const row of report.groups) {
    const key = setupKey(row);
    if (!strata.has(key)) strata.set(key, { id: "S" + (strata.size + 1), row });
  }
  const strataId = (row: SetupRow) => strata.get(setupKey(row))?.id ?? "—";
  const lines = [
    "# Three-point bending: flat versus upright",
    "",
    "**Data origin:** " + sourceLabel(selection.origin),
    ...(selection.origin === "synthetic" ? ["> Synthetic software check only. Do not cite as physical measurements."] : []),
    "",
    "- Campaign: " + escapeMarkdown(selection.campaign),
    "- Flat configuration: " + escapeMarkdown(selection.flat),
    "- Upright configuration: " + escapeMarkdown(selection.upright),
    "- Declared-pair evidence: " + escapeMarkdown(selection.evidence),
    "",
    "## Group results",
    "",
    ...table(
      ["Metric", "Unit", "Setup", "Orientation", "Configuration", "Mean", "Sample SD", "Valid", "Withheld"],
      report.groups.map((group) => [
        metricName(group.metric), group.unit, strataId(group), group.orientation, group.configuration_id,
        numberLabel(group.mean), numberLabel(group.sample_sd), group.n_valid, group.n_specimens - group.n_valid,
      ]),
    ),
    "",
    "Means and sample standard deviations use eligible specimens only. An absent mean or sample SD is shown as —; sample SD requires at least two valid specimens. SD is specimen spread, not measurement uncertainty. Withheld specimens were selected but ineligible for that metric.",
    "",
    "## Matched contrasts",
    "",
    "The signed contrast is the upright mean minus the flat mean under the same recorded setup. It is descriptive, not a significance test.",
    "",
  ];
  if (report.contrasts.length > 0) lines.push(...table(
    ["Metric", "Setup", "Upright minus flat", "Unit"],
    report.contrasts.map((row) => [metricName(row.metric), strataId(row), signed(row.upright_minus_flat), row.unit]),
  ), "");
  else lines.push("No eligible matched contrast was calculated.", "");
  if (report.unmatched_comparisons.length) lines.push(
    "The declared pair has different measurement conditions, different reducer versions, or no matching group.", "",
  );
  lines.push("## Recorded setups", "");
  for (const { id, row } of strata.values()) {
    lines.push("### " + id, "");
    for (const field of report.setup_fields.filter((name) => name !== "campaign_id" && name !== "source_origin")) {
      lines.push("- " + (setupLabels[field] ?? escapeMarkdown(field.replaceAll("_", " "))) + ": " + escapeMarkdown(row[field]));
    }
    lines.push("");
  }
  lines.push(
    "Elastic chord metrics are shown only where the reducer qualified the chord. See the sealed individual run report for its target displacements, source rows and checks.",
    "", "## Selected run provenance", "",
  );
  const specimenRows = new Map(report.specimen_metrics.map((row) =>
    [JSON.stringify([row.specimen_id, row.configuration_id]), row]));
  lines.push(...table(
    ["Specimen", "Configuration", "Saved run ID", "Processing ID", "Raw SHA-256"],
    selection.runs.map((run) => {
      const row = specimenRows.get(JSON.stringify([run.specimen_id, run.configuration_id]));
      return [run.specimen_id, run.configuration_id, run.id, row?.processing_id, row?.raw_sha256];
    }),
  ), "");
  if (selection.leftOut.length) lines.push(
    "### Left out before submission", "",
    ...table(["Specimen", "Configuration", "Saved run ID"], selection.leftOut.map((run) =>
      [run.specimen_id, run.configuration_id, run.id])), "",
  );
  const withheld = report.specimen_metrics.filter((row) => !row.eligible);
  if (withheld.length) lines.push(
    "### Withheld metrics", "",
    ...table(["Specimen", "Metric", "Reason"], withheld.map((row) =>
      [row.specimen_id, metricName(row.metric), explainReason(row.exclusion_reason || row.reason)])), "",
  );
  return lines.join("\n");
}
