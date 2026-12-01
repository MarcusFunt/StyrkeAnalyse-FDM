import { describe, expect, it } from "vitest";
import { plotOption } from "./FlexurePage";

type PlotResult = Parameters<typeof plotOption>[0];

function plottedTrace(missing: "force_n" | "deflection_mm") {
  const trace = Array.from({ length: 4001 }, (_, index) => ({
    row: index + 2,
    time_s: index,
    deflection_mm: index / 100 as number | null,
    force_n: index as number | null,
  }));
  trace[31][missing] = null;
  const result: PlotResult = {
    schema_version: 1,
    operation: "flexural",
    processing_id: "synthetic",
    raw_sha256: "synthetic",
    metadata: {
      specimen_id: "synthetic",
      source_origin: "synthetic",
      protocol_id: "sop-flexure-dense",
      protocol_version: "1",
    },
    metrics: {},
    trace,
    quality_flags: [],
  };
  const { series } = plotOption(result);
  if (!Array.isArray(series) || series[0].type !== "line") {
    throw new Error("Missing flexure line series");
  }
  return series[0].data;
}

describe("flexure plot with a downsampled trace", () => {
  it("preserves a missing force sample as a gap", () => {
    expect(plottedTrace("force_n")).toContainEqual([0.31, null]);
  });

  it("preserves a missing deflection sample as a gap", () => {
    expect(plottedTrace("deflection_mm")).toContainEqual([null, 31]);
  });
});
