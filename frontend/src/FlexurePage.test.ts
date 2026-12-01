import { describe, expect, it } from "vitest";
import { buildFlexurePlot, sampleTrace } from "./lib/flexurePlot";
import { parseEntryNumber, type FlexureMetadata, type FlexureResult } from "./lib/flexure";

describe("flexure trace presentation", () => {
  const trace = [
    { row: 2, time_s: 0, deflection_mm: 0, force_n: 0 },
    { row: 6, time_s: 4, deflection_mm: 3.8, force_n: 120 },
    { row: 8, time_s: 6, deflection_mm: 4.2, force_n: 90 },
    { row: 9, time_s: 7, deflection_mm: 3.5, force_n: -900 },
  ];
  const result: FlexureResult = {
    schema_version: 1, operation: "flexural", processing_id: "", raw_sha256: "",
    metadata: {
      specimen_id: "SYN-001", source_origin: "synthetic",
      window: { loading_start_row: 2, loading_end_row: 8 },
    } as FlexureMetadata,
    metrics: { peak_force_n: { value: 120, unit: "N", reason: null, rows: [6] } },
    trace, quality_flags: [],
  };

  it("fits the declared window and keeps the peak source row", () => {
    const loading = buildFlexurePlot(result, false);
    expect(loading.points.map((point) => point.row)).toEqual([2, 6, 8]);
    expect(loading.marks).toContainEqual(expect.objectContaining({ row: 6, label: "Observed peak" }));
    const full = buildFlexurePlot(result, true);
    expect(full.points.at(-1)).toMatchObject({ row: 9, force_n: -900 });
    expect(full.option.series).toEqual(expect.arrayContaining([
      expect.objectContaining({ name: "After loading", lineStyle: expect.objectContaining({ type: "dashed" }) }),
    ]));
  });

  it.each(["force_n", "deflection_mm"] as const)("preserves a %s gap and marked rows in a bounded trace", (missing) => {
    const long = Array.from({ length: 10_000 }, (_, i) => ({
      row: i + 2, time_s: i, deflection_mm: i / 100 as number | null, force_n: i as number | null,
    }));
    long[31][missing] = null;
    const plotted = sampleTrace(long, "deflection_mm", new Set([25, 30, 78]), 300);
    expect(plotted).toContainEqual(long[31]);
    expect(plotted.map((point) => point.row)).toEqual(expect.arrayContaining([25, 30, 78]));
    expect(plotted.length).toBeLessThan(330);
  });

  it("accepts comma decimals in measured entries while rejecting mixed separators", () => {
    expect(parseEntryNumber(" 4,25 ")).toBe(4.25);
    expect(parseEntryNumber("4.25")).toBe(4.25);
    expect(parseEntryNumber("1.234,56")).toBeUndefined();
  });
});
