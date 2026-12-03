import { describe, expect, it } from "vitest";
import { buildFlexureRunReport } from "./flexureReport";
import { buildFlexurePlot } from "./flexurePlot";
import type { FlexureRun } from "./flexure";

const run: FlexureRun = {
  id: "00000000-0000-4000-8000-000000000001",
  createdAt: "2026-12-04T00:00:00Z",
  sourceName: "specimen|[A].txt",
  gitCommit: "candidate",
  result: {
    schema_version: 1, operation: "flexural", processing_id: "processing", raw_sha256: "sourcehash",
    metadata: {
      specimen_id: "A", orientation: "unknown", source_origin: "published", configuration_id: "ref",
      campaign_id: "REF", print_run_id: "NA", raw_run_id: "EX-1", protocol_id: "REFERENCE", protocol_version: "1",
      span_mm: 60, width_mm: 10, depth_mm: 4,
      machine: { displacement_method: "published_export", displacement_reference: "instrument export" },
      window: { loading_start_row: 2, loading_end_row: 4, max_gap_s: 2 },
      published_source: { citation: "Example source", dataset_uri: "https://example.org/data" },
    },
    metrics: {
      peak_nominal_stress_mpa: { value: 30, unit: "MPa", reason: null, rows: [4] },
      flexural_strength_mpa: { value: null, unit: "MPa", reason: "published_data_not_eligible_for_project_strength", rows: [] },
      loading_net_work_j: { value: null, unit: "J", reason: "loading_work_published_displacement_unverified", rows: [] },
    },
    trace: [
      { row: 2, time_s: 0, deflection_mm: 0, force_n: 0 },
      { row: 3, time_s: 0, deflection_mm: 0, force_n: 0 },
      { row: 4, time_s: 1, deflection_mm: 0.1, force_n: 30 },
    ],
    quality_flags: ["published_exact_time_duplicates_preserved"],
  },
};

describe("portable result report", () => {
  it("preserves origin, visible metrics, null qualifications and provenance", () => {
    const report = buildFlexureRunReport(run);
    expect(report).toContain("Published reference data");
    expect(report).toContain("specimen\\|\\[A\\].txt");
    expect(report).toContain("Observed peak nominal stress | 30 MPa | 4");
    expect(report).toContain("Project-qualified flexural strength | Unavailable");
    expect(report).toContain("not fracture energy");
    expect(report).toContain("Raw SHA-256: sourcehash");
  });
});

describe("time and deflection chart views", () => {
  it("honors the time view, retains repeated rows, and doesn't invent a gap after a verified repeat", () => {
    const x = buildFlexurePlot(run.result, false, "time_s");
    expect(x.axis).toBe("time_s");
    expect(x.points.map((point) => point.row)).toEqual([2, 3, 4]);
    const data = (x.option.series as Array<{ data: unknown[] }>)[0].data;
    expect(data).toHaveLength(3);
    const unverified = buildFlexurePlot({ ...run.result, quality_flags: [] }, false, "time_s");
    expect((unverified.option.series as Array<{ data: unknown[] }>)[0].data).toHaveLength(4);
  });
  it("falls back to time when deflection is unavailable", () => {
    const x = buildFlexurePlot({ ...run.result, trace: run.result.trace.map((row) => ({ ...row, deflection_mm: null })) }, false, "deflection_mm");
    expect(x.axis).toBe("time_s");
    expect(x.hasDeflection).toBe(false);
  });
});
