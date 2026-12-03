import { describe, expect, it } from "vitest";
import { defaultComparisonMetric, duplicateSpecimenIds } from "./flexureComparison";

describe("orientation comparison preparation", () => {
  it("finds repeated physical specimen IDs without rejecting unlabelled records", () => {
    expect(duplicateSpecimenIds([
      { specimen_id: "F-2" }, { specimen_id: "U-1" }, { specimen_id: "F-2" }, {}, {},
    ])).toEqual(["F-2"]);
  });

  it("defaults to a matched measure rather than unavailable strength", () => {
    const groups = [{ metric: "flexural_strength_mpa", n_valid: 0 }, { metric: "peak_force_n", n_valid: 1 }];
    expect(defaultComparisonMetric({ contrasts: [{ metric: "peak_force_n" }], groups })).toBe("peak_force_n");
    expect(defaultComparisonMetric({ contrasts: [{ metric: "loading_net_work_j" }], groups })).toBe("loading_net_work_j");
  });
});
