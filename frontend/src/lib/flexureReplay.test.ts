import { describe, expect, it } from "vitest";
import { deformedPoint, nominalReplayChord, parseFlexureReplay, replayForce, sharedStressLimit, stressColor } from "./flexureReplay";

const beam = () => ({
  points_mm: [[0, 0, 0], [1, 0, 0], [1, 1, 0]],
  surface_triangles: [[0, 1, 2]],
  displacement_mm: [[0, 0, 0], [0, 0, -0.5], [0, 0, -0.5]],
  axial_stress_mpa: [0, -8, 8],
  reference_force_n: 25,
});
const input = () => ({
  schema_version: 1,
  geometry: { length_mm: 80, width_mm: 10, depth_mm: 4, span_mm: 64, left_support_x_mm: 8, right_support_x_mm: 72, nose_x_mm: 40 },
  reference_deflection_mm: 0.5,
  cases: { flat: beam(), upright: { ...beam(), axial_stress_mpa: [1, 13, -2], reference_force_n: 15 } },
});

describe("flexure replay", () => {
  it("uses a single symmetric axial-stress range and the same linear playback ratio for force and shape", () => {
    const replay = parseFlexureReplay(input());
    expect(sharedStressLimit(replay)).toBe(13);
    expect(deformedPoint(replay.cases.flat, 1, 0.5)).toEqual([1, 0, -0.25]);
    expect(replayForce(replay.cases.upright, 0.5)).toBe(7.5);
    expect(stressColor(-13, 13)).not.toEqual(stressColor(13, 13));
  });

  it("rejects malformed or mismatched field arrays and indices", () => {
    const raw = input();
    raw.cases.flat.displacement_mm.pop();
    expect(() => parseFlexureReplay(raw)).toThrow(/displacement/i);
    const badIndex = input();
    badIndex.cases.upright.surface_triangles[0][2] = 900;
    expect(() => parseFlexureReplay(badIndex)).toThrow(/triangle/i);
  });

  it("rejects unsupported versions, nonfinite results and inconsistent supports", () => {
    expect(() => parseFlexureReplay({ ...input(), schema_version: 2 })).toThrow(/version/i);
    const badForce = input();
    badForce.cases.flat.reference_force_n = Infinity;
    expect(() => parseFlexureReplay(badForce)).toThrow(/force/i);
    const badSpan = input();
    badSpan.geometry.span_mm = 120;
    expect(() => parseFlexureReplay(badSpan)).toThrow(/span/i);
  });
});

it("keeps optional material provenance with a replay and rejects altered evidence shape", () => {
  const sha = "a".repeat(64);
  const model_evidence = {
    research_only: true, source: "Synthetic isotropic check", calculix_version: "2.20",
    elastic_constants: { e1_mpa: 3500, e2_mpa: 3500, e3_mpa: 3500, nu12: 0.3, nu13: 0.3, nu23: 0.3, g12_mpa: 1346, g13_mpa: 1346, g23_mpa: 1346 },
    voxel_mm: 0.05, fe_cell_edges_mm: 0.4,
    gcode_sha256: { flat: sha, upright: "b".repeat(64) },
  };
  const raw = { ...input(), geometry_mode: "toolpath_occupancy", model_evidence };
  expect(parseFlexureReplay(raw).model_evidence?.elastic_constants.e3_mpa).toBe(3500);
  expect(parseFlexureReplay(raw).model_evidence?.gcode_sha256?.flat).toBe(sha);
  expect(() => parseFlexureReplay({ ...raw, model_evidence: { ...model_evidence, research_only: false } })).toThrow(/research-only/);
  expect(() => parseFlexureReplay({ ...raw, model_evidence: { ...model_evidence, gcode_sha256: { flat: "changed" } } })).toThrow(/digest/);
  expect(parseFlexureReplay(input()).model_evidence).toBeUndefined();
});


it("distinguishes partial replay coverage from the full nominal SOP elastic chord", () => {
  const replay = parseFlexureReplay(input());
  const full = nominalReplayChord({ ...replay, reference_deflection_mm: 0.45 });
  expect(full.lower).toBeCloseTo(0.0853333, 7);
  expect(full.upper).toBeCloseTo(0.4266667, 7);
  expect(full.coverage).toBe("full");
  expect(nominalReplayChord({ ...replay, reference_deflection_mm: 0.35 }).coverage).toBe("partial");
  expect(nominalReplayChord({ ...replay, reference_deflection_mm: 0.08 }).coverage).toBe("none");
});
