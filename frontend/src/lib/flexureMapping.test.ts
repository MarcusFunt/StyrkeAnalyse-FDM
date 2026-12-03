import { describe, expect, it } from "vitest";
import { newMetadata } from "./flexure";
import {
  exportFlexureMapping, flexureHasAcquisitionEvidence, parseFlexureMapping, withFreshFlexureEvidence,
} from "./flexureMapping";

function draft() {
  const empty = newMetadata();
  return {
    ...empty,
    source_origin: "published",
    specimen_id: "SPECIMEN-1",
    span_mm: 64,
    raw_run_id: "RUN-1",
    machine: { force_calibration_id: "CAL-1", displacement_reference: "evidence" },
    window: { contact_row: 17, tare_row: 16 },
    peak_event: { row: 25 },
    published_source: { record_id: "source-file.csv" },
    csv: {
      ...(empty.csv as Record<string, unknown>), encoding: "cp1252", delimiter: "\t",
      header_line: "3", unit_row: "4", time_column: " Time ", force_column: "Force", direct_column: "Stroke",
      allow_exact_time_duplicates: true, source_filename: "raw.csv", samples: [1, 2],
    },
  };
}

describe("flexure CSV mapping preset", () => {
  it("round trips only CSV format and channel settings", () => {
    const saved = exportFlexureMapping(draft());
    const csv = parseFlexureMapping(saved);
    expect(csv).toEqual({
      encoding: "cp1252", delimiter: "\t", decimal: ".", header_line: 3, unit_row: 4,
      time_column: "Time", time_unit: "s", force_column: "Force", force_unit: "N", compression: "positive",
      direct_column: "Stroke", displacement_unit: "mm", downward: "positive",
    });
    expect(saved).not.toMatch(/SPECIMEN|RUN-1|CAL-1|published|duplicate|source-file|raw.csv|samples|tare_row|span_mm|peak_event/);
  });

  it("rejects malformed or mixed evidence presets rather than best-effort importing them", () => {
    const saved = JSON.parse(exportFlexureMapping(draft()));
    expect(() => parseFlexureMapping(JSON.stringify({ ...saved, machine: {} }))).toThrow(/not a full metadata file/);
    expect(() => parseFlexureMapping(JSON.stringify({ ...saved, csv: { ...saved.csv, tare_row: 5 } }))).toThrow(/only/);
    expect(() => parseFlexureMapping(JSON.stringify({ ...saved, csv: { ...saved.csv, header_line: "3" } }))).toThrow(/whole source-row/);
    expect(() => parseFlexureMapping(JSON.stringify({ ...saved, csv: { ...saved.csv, unit_row: 8 } }))).toThrow(/immediately follow/);
    expect(() => parseFlexureMapping(JSON.stringify({ ...saved, csv: { ...saved.csv, force_column: "Time" } }))).toThrow(/distinct column/);
    expect(() => exportFlexureMapping(newMetadata())).toThrow(/time column/);
  });

  it("clears acquisition-specific metadata before applying the previous format to a new file", () => {
    expect(flexureHasAcquisitionEvidence(draft())).toBe(true);
    expect(flexureHasAcquisitionEvidence(newMetadata())).toBe(false);
    const fresh = withFreshFlexureEvidence(draft());
    expect(fresh).toMatchObject({
      specimen_id: "", raw_run_id: "", source_origin: undefined, orientation: undefined, profile: undefined, span_mm: null,
      machine: { instrument_id: "", displacement_reference: "" }, window: { contact_row: null },
      csv: { delimiter: "\t", time_column: " Time ", force_column: "Force", header_line: "3" },
    });
    expect(flexureHasAcquisitionEvidence(fresh)).toBe(false);
    expect(fresh.csv).not.toHaveProperty("allow_exact_time_duplicates");
    expect(fresh).not.toHaveProperty("published_source");
    expect(fresh).not.toHaveProperty("peak_event");
    expect(fresh.machine).not.toHaveProperty("force_calibration_id");
  });
});
