import { describe, expect, it } from "vitest";
import { normalizeRunnerCapabilities } from "./runnerReadiness";

describe("conditional trend capability handshake", () => {
  it("disables the old runner's trend claim but leaves ordinary bending ready", () => {
    const capability = { ready: true, detail: "experimental-reduction" };
    const seen = normalizeRunnerCapabilities({ flexural: capability, "flexure-trends": capability });
    expect(seen.flexural).toEqual(capability);
    expect(seen["flexure-trends"]?.ready).toBe(false);
    expect(seen["flexure-trends"]?.detail).toContain("contract 2");
  });

  it("preserves compatible results and specific rebuild errors", () => {
    const current = { ready: true, detail: "experimental-reduction", contract_version: "2" };
    const stale = { ready: false, detail: "Rebuild the experimental-reduction image." };
    expect(normalizeRunnerCapabilities({ "flexure-trends": current })["flexure-trends"]).toEqual(current);
    expect(normalizeRunnerCapabilities({ "flexure-trends": stale })["flexure-trends"]).toEqual(stale);
  });
});
