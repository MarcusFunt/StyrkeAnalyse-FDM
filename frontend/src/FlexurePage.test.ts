import { describe, expect, it } from "vitest";
import { buildFlexurePlot, sampleTrace } from "./lib/flexurePlot";
import { needsPeakWarning, parseEntryNumber, sourceLabel, sourceTone, type FlexureMetadata, type FlexurePoint, type FlexureResult } from "./lib/flexure";

describe("flexure trace presentation", () => {
  it("labels published data as an external reference", () => {
    expect(sourceLabel("published")).toBe("Published reference data");
    expect(sourceTone("published")).toBe("origin-published");
  });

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
      window: { loading_start_row: 2, loading_end_row: 8, max_gap_s: 2 },
    } as FlexureMetadata,
    metrics: { peak_force_n: { value: 120, unit: "N", reason: null, rows: [6] } },
    trace, quality_flags: [],
  };

  it("warns for old laboratory and rig runs without an attestation", () => {
    expect(needsPeakWarning(result)).toBe(false);
    expect(needsPeakWarning({ ...result, metadata: { ...result.metadata, source_origin: "laboratory" } })).toBe(true);
    expect(needsPeakWarning({ ...result, metadata: { ...result.metadata, source_location: "rig-capture SHA-256 abc" } })).toBe(true);
    expect(needsPeakWarning({ ...result, metadata: { ...result.metadata, source_origin: "laboratory" }, quality_flags: ["peak_capture_validation_attested"] })).toBe(false);
  });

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

  it("segments acquisition gaps before downsampling without sorting descending deflection", () => {
    const dense: FlexurePoint[] = Array.from({ length: 10_000 }, (_, i) => ({
      row: i + 2,
      time_s: i >= 6000 ? i + 10 : i,
      deflection_mm: i / 100,
      force_n: i,
    }));
    dense[31].force_n = null;
    dense[2000].deflection_mm = null;
    dense[4000].time_s = null;
    dense[9999].deflection_mm = -1;
    const plotted = buildFlexurePlot({
      ...result,
      metadata: {
        ...result.metadata,
        window: { ...result.metadata.window, loading_start_row: 2, loading_end_row: 10001, max_gap_s: 2 },
      },
      trace: dense,
    }, true);
    type Point = [number | null, number | null, number | null, number | null, number | null, string];
    const series = plotted.option.series as unknown as Array<{ name?: string; data?: Point[]; type?: string; connectNulls?: boolean }>;
    const loading = series.find((item) => item.name === "Loading window");
    const data = loading?.data ?? [];
    const breaks = data.filter((point) => point[0] === null && point[1] === null);
    const plottedPoints = data.filter((point) => typeof point[2] === "number");

    expect(loading?.type).toBe("line");
    expect(loading?.connectNulls).toBe(false);
    expect(breaks).toHaveLength(4);
    expect(data.length).toBeLessThan(2300);
    expect(plottedPoints.at(-1)?.[0]).toBe(-1);
    expect(plottedPoints.at(-2)?.[0]).toBeGreaterThan(plottedPoints.at(-1)?.[0] as number);
  });

  it("accepts comma decimals in measured entries while rejecting mixed separators", () => {
    expect(parseEntryNumber(" 4,25 ")).toBe(4.25);
    expect(parseEntryNumber("4.25")).toBe(4.25);
    expect(parseEntryNumber("1.234,56")).toBeUndefined();
  });
});
