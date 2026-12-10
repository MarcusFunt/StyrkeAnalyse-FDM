import { describe, expect, it } from "vitest";
import { makeComparisonExport, type Comparison, type ComparisonGroup, type ComparisonSelection, type ComparisonSpecimen } from "./flexureComparisonExport";

const a = "a".repeat(64), b = "b".repeat(64), c = "c".repeat(64);
const metric = "peak_force_n";
const row: ComparisonSpecimen = {
  specimen_id: "flat <file>", configuration_id: "flat & wide", processing_id: a, raw_sha256: b,
  metric, unit: "N", value: 10, eligible: true, reason: null, exclusion_reason: null,
  orientation: "flat", span_mm: 64, fixture_id: "F1", source_rows: [7], bundle: `evidence/${a}`,
};
const other: ComparisonSpecimen = {
  ...row, specimen_id: "upright", orientation: "upright", configuration_id: "up", processing_id: b,
  eligible: false, value: 900, reason: "incomplete_force_trace",
};
const group: ComparisonGroup = {
  configuration_id: row.configuration_id, orientation: "flat", metric, n_specimens: 1, n_valid: 1,
  mean: 10, sample_sd: null, unit: "N", span_mm: 64, fixture_id: "F1",
};
const report: Comparison = {
  setup_fields: ["span_mm", "fixture_id"], specimen_metrics: [row, other],
  groups: [group, { ...group, orientation: "upright", configuration_id: "up", n_valid: 0, mean: null }],
  contrasts: [], unmatched_comparisons: [{ reason: "different_setup" }],
  run_sources: { [a]: { run_id: "flat-id", spec_sha256: b, result_sha256: c },
    [b]: { run_id: "upright-id", spec_sha256: c, result_sha256: a } },
};
const selection: ComparisonSelection = {
  campaign_id: "campaign", flat_configuration_id: "flat & wide", upright_configuration_id: "up",
  evidence_id: '</pre><script>alert("bad")</script>', source_origin: "synthetic",
  included: [{ id: "flat-id", created_at: "", status: "succeeded", source_filename: "flat.csv" },
    { id: "upright-id", created_at: "", status: "succeeded" }],
  excluded: [{ id: "repeat-id", created_at: "", status: "succeeded", specimen_id: "repeat" }],
};

describe("orientation comparison evidence downloads", () => {
  it("binds per-specimen results to server-confirmed immutable source identities and lists omissions", () => {
    const { json, html } = makeComparisonExport(report, selection, metric);
    const parsed = JSON.parse(json);
    expect(parsed.specimen_metrics[0]).toMatchObject({
      raw_sha256: b, source_rows: [7], source_filename: "flat.csv",
      run: { run_id: "flat-id", spec_sha256: b, result_sha256: c },
    });
    expect(parsed.specimen_metrics[0]).not.toHaveProperty("bundle");
    expect(parsed.excluded_runs).toMatchObject([{ run_id: "repeat-id", reason: "omitted_from_declared_selection" }]);
    expect(html).toContain("repeat-id");
    expect(html).toContain("Support span (mm): 64");
    expect(html).toContain("Unavailable (n &lt; 2)");
    expect(html).toContain("No eligible matched contrast");
    expect(html).toContain("Synthetic test data");
    expect(html).toContain("&lt;/pre&gt;&lt;script&gt;");
    expect(html).not.toContain("<script>");
  });

  it("charts only eligible values from the correct matched measurement stratum", () => {
    const otherSpan = { ...row, fixture_id: "F2", span_mm: 40, specimen_id: "not in either displayed group" };
    const { svg } = makeComparisonExport({ ...report, specimen_metrics: [...report.specimen_metrics, otherSpan] }, selection, metric);
    expect(svg.match(/<circle /g)).toHaveLength(1);
    expect(svg).toContain("No eligible values");
    expect(svg).toContain("flat &lt;file&gt;: 10 N");
    expect(svg).not.toContain("900");
    expect(svg).not.toContain("either displayed group");
    expect(svg).toContain("Synthetic test data");
  });

  it("handles absent metrics and never invents a source match for older runners", () => {
    const withoutMapping = { ...report, run_sources: undefined };
    const { svg, json } = makeComparisonExport(withoutMapping, selection, "different_metric");
    expect(svg).toContain("No group values available for this metric.");
    expect(JSON.parse(json).specimen_metrics.every((r: { run: unknown }) => r.run === null)).toBe(true);
  });

  it("plots a signed contrast metric without nonfinite coordinates", () => {
    const negative = { ...row, value: -3 };
    const { svg } = makeComparisonExport({ ...report, groups: [{ ...group, mean: -3 }], specimen_metrics: [negative] }, selection, metric);
    expect(svg).toContain("-3 N");
    expect(svg).not.toMatch(/NaN|Infinity/);
  });

  it("retains attested evidence and its review warning in exports", () => {
    const declared = { ...row, peak_capture_status: "attested", peak_validation_sha256: c,
      peak_validation_reviewer: "Reviewer", peak_validation_scope: "Test setup" };
    const { json, html, svg } = makeComparisonExport({ ...report, specimen_metrics: [declared] }, selection, metric);
    expect(JSON.parse(json).specimen_metrics[0]).toMatchObject({ peak_capture_status: "attested", peak_validation_sha256: c });
    expect(JSON.parse(json).interpretation).toContain("operator-attested");
    expect(html).toContain("attested");
    expect(svg).toContain("requires independent review");
  });
});
