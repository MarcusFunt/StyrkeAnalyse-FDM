import { describe, expect, it } from "vitest";
import { matchedFigureSetups } from "./flexureComparisonFigure";
import type { ComparisonSnapshot } from "./flexureComparisonReport";

function fixture(): ComparisonSnapshot {
  const identity = { source_origin: "synthetic", metric: "peak_force_n", unit: "N" };
  const group = (orientation: "flat" | "upright", span: number, mean: number, n_valid = 1) => ({
    ...identity, span_mm: span, orientation, configuration_id: orientation,
    n_specimens: n_valid + 1, n_valid, mean, sample_sd: null,
  });
  const point = (orientation: "flat" | "upright", span: number, value: number, eligible = true) => ({
    ...identity, span_mm: span, configuration_id: orientation, orientation, specimen_id: orientation + "-" + span + "-" + value,
    processing_id: orientation + "-" + span + "-" + value, value, eligible, reason: null, exclusion_reason: null,
  });
  return { selection: { origin: "synthetic", campaign: "C", flat: "flat", upright: "upright", evidence: "E", runs: [], leftOut: [] },
    report: { setup_fields: ["source_origin", "span_mm"],
      contrasts: [{ ...identity, span_mm: 64, upright_minus_flat: -10 }],
      groups: [group("flat", 64, 120), group("flat", 80, 999), group("upright", 64, 110)],
      specimen_metrics: [point("flat", 64, 120), point("flat", 64, 750, false), point("upright", 64, 110), point("flat", 80, 999)],
      unmatched_comparisons: [] }};
}

describe("matched specimen plot eligibility", () => {
  it("uses only eligible points for the exact matching setup and metric", () => {
    const found = matchedFigureSetups(fixture(), "peak_force_n");
    expect(found).toHaveLength(1);
    expect(found[0]).toMatchObject({ id: "S1", flat: { mean: 120, specimens: [{ value: 120 }], withheld: 1 },
      upright: { mean: 110, specimens: [{ value: 110 }], withheld: 1 } });
    expect(matchedFigureSetups(fixture(), "modulus_mpa")).toEqual([]);
  });
  it("gives a separate panel to each matched setup, keeping report setup IDs", () => {
    const input = fixture();
    const [first] = input.report.contrasts;
    input.report.contrasts.push({ ...first, span_mm: 80, upright_minus_flat: 1 });
    input.report.groups.push({ ...input.report.groups[2], span_mm: 80, mean: 1000 });
    input.report.specimen_metrics.push({ ...input.report.specimen_metrics[2], span_mm: 80, value: 1000, specimen_id: "UPRIGHT-80" });
    const output = matchedFigureSetups(input, "peak_force_n");
    expect(output.map(({ id, flat, upright }) => [id, flat.mean, upright.mean])).toEqual([["S1", 120, 110], ["S2", 999, 1000]]);
  });
  it("does not show incomplete or incompatible points as a matched setup", () => {
    const input = fixture();
    input.report.specimen_metrics[2].unit = "kN";
    expect(matchedFigureSetups(input, "peak_force_n")).toEqual([]);
    input.report.specimen_metrics[2].unit = "N";
    input.report.contrasts = [];
    expect(matchedFigureSetups(input, "peak_force_n")).toEqual([]);
  });
});
