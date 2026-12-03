import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import FlexureResults from "./FlexureResults";
import type { FlexureRun, Origin } from "./lib/flexure";

function renderResults(origin: Origin) {
  const run: FlexureRun = {
    id: "00000000-0000-4000-8000-000000000001",
    createdAt: "2026-01-01T00:00:00Z",
    sourceName: "flexure.csv",
    result: {
      schema_version: 1,
      operation: "flexural",
      processing_id: "",
      raw_sha256: "",
      metadata: {
        specimen_id: "SPEC-1", configuration_id: "FLAT-1", campaign_id: "CAM-1",
        print_run_id: "PRINT-1", raw_run_id: "TEST-1", source_origin: origin,
        orientation: "flat", protocol_id: "PROTO", protocol_version: "1",
        span_mm: 64, width_mm: 10, depth_mm: 4,
        machine: { displacement_method: "direct", displacement_reference: "midspan" },
        window: { loading_start_row: 2, loading_end_row: 3, max_gap_s: 2 },
      },
      metrics: {
        peak_force_n: { value: 120, unit: "N", reason: null, rows: [3] },
        peak_nominal_stress_mpa: { value: 72, unit: "MPa", reason: null, rows: [3] },
        flexural_strength_mpa: origin === "published"
          ? { value: null, unit: "MPa", reason: "published_data_not_eligible_for_project_strength", rows: [] }
          : { value: 51, unit: "MPa", reason: null, rows: [3] },
      },
      trace: [
        { row: 2, time_s: 0, deflection_mm: 0, force_n: 0 },
        { row: 3, time_s: 1, deflection_mm: 1, force_n: 120 },
      ],
      quality_flags: [],
    },
  };
  const page = renderToStaticMarkup(createElement(FlexureResults, { run, previous: false, attached: false,
    attach: () => {}, download: () => {}, visible: false }));
  const headline = page.match(/<div class="flex-summary">(.+?)<\/div>/)?.[1];
  expect(headline).toBeDefined();
  return { page, headline };
}

describe("flexure headline and result details", () => {
  it("uses observed nominal stress for published data and keeps qualified strength withheld in details", () => {
    const { page, headline } = renderResults("published");
    expect(headline).toContain("<h3>Observed peak nominal stress</h3><strong>72 MPa</strong>");
    expect(headline).not.toContain("flexural strength");
    expect(page).toContain("<summary>Project-qualified flexural strength <strong>Unavailable</strong></summary>");
    expect(page).toContain("published data not eligible for project strength.");
  });

  it("describes synthetic strength as a rule outcome in the headline and details", () => {
    const { page, headline } = renderResults("synthetic");
    expect(headline).toContain("<h3>Synthetic flexural strength (rule outcome)</h3><strong>51 MPa</strong>");
    expect(headline).not.toContain("Qualified flexural strength");
    expect(page).toContain("<summary>Synthetic flexural strength (rule outcome) <strong>51 MPa</strong></summary>");
  });

  it("preserves the qualified strength headline for laboratory data", () => {
    const { headline } = renderResults("laboratory");
    expect(headline).toContain("<h3>Qualified flexural strength (nominal)</h3><strong>51 MPa</strong>");
  });
});
