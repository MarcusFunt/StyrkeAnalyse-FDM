export type Direction = "flat" | "upright";
export const directions = ["flat", "upright"] as const;
export const ILLUSTRATIVE_LAYER_SPACING_MM = 1;
// Build normal translated into fixture coordinates after turning the coupon to bend it.
export const illustrativeLayerAxis = { flat: 2, upright: 0 } as const;

type Triple = [number, number, number];

export interface ReplayCase {
  points_mm: Triple[];
  surface_triangles: Triple[];
  displacement_mm: Triple[];
  axial_stress_mpa: number[];
  reference_force_n: number;
}

const constants = ["e1_mpa", "e2_mpa", "e3_mpa", "nu12", "nu13", "nu23", "g12_mpa", "g13_mpa", "g23_mpa"] as const;
type ElasticConstant = typeof constants[number];
type ModelEvidence = {
  source: string;
  calculix_version: string;
  elastic_constants: Record<ElasticConstant, number>;
  voxel_mm?: number;
  fe_cell_edges_mm?: number;
  gcode_sha256?: Record<Direction, string>;
};

export interface FlexureReplay {
  schema_version: 1;
  geometry_mode?: "solid_coupon" | "toolpath_occupancy";
  model_evidence?: ModelEvidence;
  geometry: {
    length_mm: number;
    width_mm: number;
    depth_mm: number;
    span_mm: number;
    left_support_x_mm: number;
    right_support_x_mm: number;
    nose_x_mm: number;
  };
  reference_deflection_mm: number;
  cases: Record<Direction, ReplayCase>;
}

export const MAX_REPLAY_BYTES = 24 * 1024 * 1024;
const MAX_VERTICES = 200_000;
const MAX_TRIANGLES = 400_000;

function object(value: unknown, label: string): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error(label + " must be an object.");
  }
  return value as Record<string, unknown>;
}

function finite(value: unknown, label: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)
      || Math.abs(value) > 1e12) {
    throw new Error(label + " must be a finite number within the supported range.");
  }
  return value;
}

function positive(value: unknown, label: string): number {
  const num = finite(value, label);
  if (!(num > 0)) throw new Error(label + " must be positive.");
  return num;
}

function parseCase(value: unknown, direction: Direction): ReplayCase {
  const entry = object(value, direction);
  function vectors(value: unknown, label: string, limit: number, validLength?: number): Triple[] {
    if (!Array.isArray(value) || !value.length || value.length > limit
        || (validLength !== undefined && value.length !== validLength)) {
      throw new Error(direction + " " + label + " has an invalid number of entries.");
    }
    return value.map((row) => {
      if (!Array.isArray(row) || row.length !== 3) {
        throw new Error(direction + " " + label + " entries must have three values.");
      }
      return [finite(row[0], label), finite(row[1], label), finite(row[2], label)];
    });
  }
  const points_mm = vectors(entry.points_mm, "points", MAX_VERTICES);
  const surface_triangles = vectors(entry.surface_triangles, "triangle", MAX_TRIANGLES);
  if (surface_triangles.some((row) => new Set(row).size !== 3 || row.some((i) => !Number.isInteger(i) || i < 0 || i >= points_mm.length))) {
    throw new Error(direction + " surface triangle references an invalid vertex.");
  }
  const displacement_mm = vectors(entry.displacement_mm, "displacement", MAX_VERTICES, points_mm.length);
  const stress = entry.axial_stress_mpa;
  if (!Array.isArray(stress) || stress.length !== points_mm.length) {
    throw new Error(direction + " axial stress must have one value per node.");
  }
  return {
    points_mm, surface_triangles, displacement_mm,
    axial_stress_mpa: stress.map((item) => finite(item, "Axial stress")),
    reference_force_n: positive(entry.reference_force_n, "Reference force"),
  };
}

function parseEvidence(value: unknown, toolpath: boolean): ModelEvidence {
  const data = object(value, "Simulation evidence");
  function string(key: string, limit: number) {
    const field = data[key];
    if (typeof field !== "string" || !field.trim() || field.length > limit) {
      throw new Error("Simulation evidence has an invalid " + key + ".");
    }
    return field;
  }
  if (data.research_only !== true) throw new Error("Expected research-only simulation evidence.");
  const source = object(data.elastic_constants, "Elastic constants");
  const elastic_constants = Object.fromEntries(constants.map((key) => [
    key, key.startsWith("nu") ? finite(source[key], key) : positive(source[key], key),
  ])) as ModelEvidence["elastic_constants"];
  const base = { source: string("source", 500), calculix_version: string("calculix_version", 100), elastic_constants };
  if (!toolpath) return base;
  const hashes = object(data.gcode_sha256, "G-code digests");
  function digest(role: Direction) {
    const value = hashes[role];
    if (typeof value !== "string" || !/^[a-f0-9]{64}$/.test(value)) throw new Error(role + " G-code digest is invalid.");
    return value;
  }
  return {
    ...base,
    voxel_mm: positive(data.voxel_mm, "Reconstruction voxel size"),
    fe_cell_edges_mm: positive(data.fe_cell_edges_mm, "Finite-element cell size"),
    gcode_sha256: { flat: digest("flat"), upright: digest("upright") },
  };
}

export function parseFlexureReplay(input: unknown): FlexureReplay {
  const root = object(input, "Replay");
  if (root.schema_version !== 1) throw new Error("Unsupported replay schema version; choose a version 1 file.");
  const source = object(root.geometry, "Geometry");
  const geometry = {
    length_mm: positive(source.length_mm, "Length"),
    width_mm: positive(source.width_mm, "Width"),
    depth_mm: positive(source.depth_mm, "Depth"),
    span_mm: positive(source.span_mm, "Span"),
    left_support_x_mm: finite(source.left_support_x_mm, "Left support"),
    right_support_x_mm: finite(source.right_support_x_mm, "Right support"),
    nose_x_mm: finite(source.nose_x_mm, "Loading nose"),
  };
  // Replay mesh origins may be centred or at a specimen end, so compare fixture
  // distances rather than assuming a global coordinate origin.
  if (geometry.span_mm > geometry.length_mm ||
      Math.abs(geometry.right_support_x_mm - geometry.left_support_x_mm - geometry.span_mm)
        > Math.max(1e-8, geometry.span_mm * 1e-7) ||
      !(geometry.left_support_x_mm < geometry.nose_x_mm && geometry.nose_x_mm < geometry.right_support_x_mm)) {
    throw new Error("Span and fixture positions are inconsistent.");
  }
  const reference_deflection_mm = positive(root.reference_deflection_mm, "Reference deflection");
  const cases = object(root.cases, "Cases");
  const mode = root.geometry_mode;
  if (mode !== undefined && mode !== "solid_coupon" && mode !== "toolpath_occupancy") {
    throw new Error("Unrecognized replay geometry mode.");
  }
  return {
    schema_version: 1, ...(mode ? { geometry_mode: mode } : {}), geometry, reference_deflection_mm,
    ...(root.model_evidence === undefined ? {} : { model_evidence: parseEvidence(root.model_evidence, mode === "toolpath_occupancy") }),
    cases: { flat: parseCase(cases.flat, "flat"), upright: parseCase(cases.upright, "upright") },
  };
}

export function sharedStressLimit(replay: FlexureReplay): number {
  let maximum = 0;
  for (const direction of directions) {
    for (const stress of replay.cases[direction].axial_stress_mpa) {
      maximum = Math.max(maximum, Math.abs(stress));
    }
  }
  return maximum;
}

export function deformedPoint(entry: ReplayCase, index: number, ratio: number): Triple {
  const [x, y, z] = entry.points_mm[index];
  const [dx, dy, dz] = entry.displacement_mm[index];
  return [x + ratio * dx, y + ratio * dy, z + ratio * dz];
}

export type ReplayControl = "displacement" | "force";

export function sharedForceLimit(replay: FlexureReplay): number {
  return Math.min(...directions.map((direction) => replay.cases[direction].reference_force_n));
}

export function deformationRatio(
  replay: FlexureReplay, direction: Direction, position: number, control: ReplayControl,
): number {
  const ratio = Math.min(1, Math.max(0, position));
  return control === "displacement" ? ratio :
    ratio * sharedForceLimit(replay) / replay.cases[direction].reference_force_n;
}

export function replayForce(entry: ReplayCase, ratio: number): number {
  return entry.reference_force_n * ratio;
}

export function stressColor(stress: number, limit: number): Triple {
  // Linear RGB endpoints, displayed using the renderer's sRGB output transform.
  const neutral = [0.83, 0.87, 0.88];
  const endpoint = stress < 0 ? [0.017, 0.27, 0.73] : [0.82, 0.045, 0.04];
  const weight = limit > 0 ? Math.min(1, Math.abs(stress) / limit) : 0;
  return [0, 1, 2].map((i) => neutral[i] + weight * (endpoint[i] - neutral[i])) as Triple;
}

/** Geometric SOP targets only; this does not qualify a measured elastic chord. */
export function nominalReplayChord(replay: Pick<FlexureReplay, "geometry" | "reference_deflection_mm">) {
  const scale = replay.geometry.span_mm ** 2 / (6 * replay.geometry.depth_mm);
  const lower = 0.0005 * scale;
  const upper = 0.0025 * scale;
  const reference = replay.reference_deflection_mm;
  return { lower, upper, coverage: reference >= upper ? "full" : reference > lower ? "partial" : "none" } as const;
}
