import { describe, expect, it } from "vitest";
import { asComparisonJson, asComparisonMarkdown, type ComparisonSnapshot } from "./flexureComparisonReport";

function example(): ComparisonSnapshot {
  const metric = { metric: "peak_force_n", unit: "N", span_mm: 64 };
  return {
    selection: {
      origin: "laboratory", campaign: "Pilot | A", flat: "flat", upright: "upright",
      evidence: "sheet\n[external](https://example.test)",
      runs: [{ id: "run-flat", specimen_id: "A", configuration_id: "flat" }],
      leftOut: [{ id: "run-retest", specimen_id: "A", configuration_id: "flat" }],
    },
    report: {
      setup_fields: ["span_mm"],
      groups: [
        { ...metric, orientation: "flat", configuration_id: "flat", n_specimens: 2, n_valid: 1, mean: 120, sample_sd: null },
        { ...metric, orientation: "upright", configuration_id: "upright", n_specimens: 2, n_valid: 2, mean: 125, sample_sd: 0 },
        { ...metric, span_mm: 60, orientation: "upright", configuration_id: "upright", n_specimens: 1, n_valid: 0, mean: null, sample_sd: null },
      ],
      contrasts: [{ ...metric, upright_minus_flat: 5 }],
      unmatched_comparisons: [],
      specimen_metrics: [{
        ...metric, configuration_id: "flat", specimen_id: "A", processing_id: "process-flat", raw_sha256: "raw-checksum",
        value: null, eligible: false, reason: "chord_not_covered", exclusion_reason: null,
      }],
    },
  };
}

describe("comparison exports", () => {
  it("uses only sealed statistics, retains setup distinctions and distinguishes unavailable SD from zero", () => {
    const report = asComparisonMarkdown(example());
    expect(report).toContain("| Observed peak force | N | S1 | flat | flat | 120 | — | 1 | 1 |");
    expect(report).toContain("| Observed peak force | N | S1 | upright | upright | 125 | 0 | 2 | 0 |");
    expect(report).toContain("| Observed peak force | N | S2 | upright | upright | — | — | 0 | 1 |");
    expect(report).toContain("| Observed peak force | S1 | +5 | N |");
    expect(report).toContain("Span (mm): 60");
    expect(report).toContain("| A | flat | run-flat | process-flat | raw-checksum |");
    expect(report).toContain("| A | flat | run-retest |");
    expect(report).toContain("Withheld metrics");
    expect(report).toContain(String.raw`Pilot \| A`);
    expect(report).toContain(String.raw`sheet \[external\]\(https://example.test\)`);
    expect(report).not.toContain("Synthetic software check only");
  });

  it("labels synthetic data and does not manufacture contrasts for mismatched groups", () => {
    const snapshot = example();
    snapshot.selection.origin = "synthetic";
    snapshot.report.contrasts = [];
    snapshot.report.unmatched_comparisons = [{ reason: "missing_pair_or_different_measurement_setup" }];
    const report = asComparisonMarkdown(snapshot);
    expect(report).toContain("Synthetic software check only");
    expect(report).toContain("No eligible matched contrast was calculated.");
    expect(report).toContain("different measurement conditions");
    const audit = JSON.parse(asComparisonJson(snapshot));
    expect(audit.data_origin).toBe("synthetic");
    expect(audit.selected_run_ids).toEqual(["run-flat"]);
    expect(audit.report).toEqual(snapshot.report);
  });
});
