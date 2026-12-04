"""A separate linear-elastic CalculiX experiment for generic rectangular coupons."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

import meshio
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from fdm_strength.flexure_bundle import replay_bundle
from fdm_strength.orthotropic import OrthotropicMaterial

Orientation = Literal["flat", "upright"]
PositiveMM = Annotated[float, Field(gt=0, le=1000, allow_inf_nan=False, strict=True)]
MATERIAL_AXES: dict[Orientation, str] = {
    # Two local in-plane directions; their cross product is build-Z in coupon axes.
    "flat": "1,0,0,0,1,0",
    "upright": "0,0,-1,0,1,0",
}
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?"


class Geometry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    length_mm: PositiveMM = 80
    width_mm: PositiveMM = 10
    depth_mm: PositiveMM = 4
    span_mm: PositiveMM = 64

    @model_validator(mode="after")
    def check_fixture(self) -> Geometry:
        if not 4 * self.depth_mm <= self.span_mm < self.length_mm:
            raise ValueError("span must be at least four depths and shorter than the coupon")
        return self

    def replay_geometry(self) -> dict[str, float]:
        return {
            **self.model_dump(),
            "left_support_x_mm": (self.length_mm - self.span_mm) / 2,
            "right_support_x_mm": (self.length_mm + self.span_mm) / 2,
            "nose_x_mm": self.length_mm / 2,
        }


class Material(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)

    e1_mpa: float
    e2_mpa: float
    e3_mpa: float
    nu12: float
    nu13: float
    nu23: float
    g12_mpa: float
    g13_mpa: float
    g23_mpa: float

    @model_validator(mode="after")
    def check_stability(self) -> Material:
        OrthotropicMaterial(**self.model_dump()).compliance_mpa()
        return self


class MeshSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    span_cells: Annotated[int, Field(ge=8, le=192, multiple_of=2)] = 32
    width_cells: Annotated[int, Field(ge=2, le=16, multiple_of=2)] = 4
    depth_cells: Annotated[int, Field(ge=2, le=16)] = 4


class BendingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    schema_version: Literal[1] = 1
    geometry: Geometry
    material: Material
    material_source: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]
    reference_deflection_mm: PositiveMM = 0.35
    mesh: MeshSettings = Field(default_factory=MeshSettings)

    @model_validator(mode="after")
    def check_deflection(self) -> BendingRequest:
        g = self.geometry
        strain = 6 * self.reference_deflection_mm * g.depth_mm / g.span_mm**2
        if self.reference_deflection_mm > 0.02 * g.span_mm or strain > 0.005:
            raise ValueError("reference deflection is outside the small-deflection model scope")
        if _x_cell_count(self) * self.mesh.width_cells * self.mesh.depth_cells > 24_000:
            raise ValueError("mesh exceeds the 24,000-element research stage limit")
        return self


def _x_cell_count(request: BendingRequest) -> int:
    g = request.geometry
    return request.mesh.span_cells + 2 * _overhang_cells(g, request.mesh.span_cells)


def _overhang_cells(g: Geometry, span_cells: int) -> int:
    return max(1, int(np.ceil((g.length_mm - g.span_mm) / 2 * span_cells / g.span_mm)))


@dataclass(frozen=True)
class BendingMesh:
    points: np.ndarray
    hexahedra: np.ndarray
    triangles: np.ndarray
    sets: dict[str, list[int]]
    solid_fraction: np.ndarray | None = None


def make_mesh(request: BendingRequest) -> BendingMesh:
    g = request.geometry.replay_geometry()
    m = request.mesh
    lo, hi, mid = (g[key] for key in ("left_support_x_mm", "right_support_x_mm", "nose_x_mm"))
    overhang = _overhang_cells(request.geometry, m.span_cells)
    half = m.span_cells // 2

    xs = np.concatenate(
        (
            np.linspace(0, lo, overhang, endpoint=False),
            np.linspace(lo, mid, half, endpoint=False),
            np.linspace(mid, hi, half, endpoint=False),
            np.linspace(hi, g["length_mm"], overhang + 1),
        )
    )
    ys = np.linspace(0, g["width_mm"], m.width_cells + 1)
    zs = np.linspace(0, g["depth_mm"], m.depth_cells + 1)
    points = np.array([(x, y, z) for x in xs for y in ys for z in zs])

    def node(i: int, j: int, k: int) -> int:
        return (i * len(ys) + j) * len(zs) + k

    hexahedra = []
    triangles = []
    # Faces are directed outward; positive C3D8 element connectivity stays unchanged.
    faces = (
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (3, 7, 6, 2),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
    )
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            for k in range(len(zs) - 1):
                cell = [
                    node(i + di, j + dj, k + dk)
                    for di, dj, dk in (
                        (0, 0, 0),
                        (1, 0, 0),
                        (1, 1, 0),
                        (0, 1, 0),
                        (0, 0, 1),
                        (1, 0, 1),
                        (1, 1, 1),
                        (0, 1, 1),
                    )
                ]
                hexahedra.append(cell)
                exterior = (
                    k == 0,
                    k == len(zs) - 2,
                    j == 0,
                    j == len(ys) - 2,
                    i == 0,
                    i == len(xs) - 2,
                )
                for (a, b, c, d), selected in zip(faces, exterior, strict=True):
                    if selected:
                        triangles.extend(((cell[a], cell[b], cell[c]), (cell[a], cell[c], cell[d])))
    left, right, center = overhang, overhang + m.span_cells, overhang + half
    centre_y = m.width_cells // 2
    node_sets = {
        "LEFT": [node(left, j, 0) + 1 for j in range(len(ys))],
        "RIGHT": [node(right, j, 0) + 1 for j in range(len(ys))],
        "NOSE": [node(center, j, m.depth_cells) + 1 for j in range(len(ys))],
        "ANCHOR": [node(left, centre_y, 0) + 1],
        "ANCHOR_TWO": [node(right, centre_y, 0) + 1],
    }
    return BendingMesh(points, np.array(hexahedra), np.array(triangles), node_sets)


def _csv_line(values) -> str:
    return ",".join(format(value, ".12g") for value in values)


def render_deck(request: BendingRequest, mesh: BendingMesh, orientation: Orientation) -> str:
    m = request.material
    lines = ["*HEADING", "Rectangular coupon, N mm MPa, linear three-point flexure", "*NODE"]
    lines.extend(f"{i},{_csv_line(p)}" for i, p in enumerate(mesh.points, 1))
    lines.append("*ELEMENT,TYPE=C3D8I,ELSET=COUPON")
    lines.extend(f"{i},{_csv_line(cell + 1)}" for i, cell in enumerate(mesh.hexahedra, 1))
    for label, ids in mesh.sets.items():
        lines.append(f"*NSET,NSET={label}")
        lines.extend(_csv_line(ids[j : j + 16]) for j in range(0, len(ids), 16))
    lines.extend(["*ORIENTATION,NAME=BUILD_AXES", MATERIAL_AXES[orientation]])
    constants = np.asarray([m.e1_mpa, m.e2_mpa, m.e3_mpa, m.g12_mpa, m.g13_mpa, m.g23_mpa])
    if mesh.solid_fraction is None:
        groups = [(40, "COUPON")]
    else:
        # Voigt-style local stiffness scaling, quantized to 2.5% solid fraction.
        bins = np.clip(np.rint(mesh.solid_fraction * 40), 1, 40).astype(int)
        groups = []
        for k in np.unique(bins):
            label = f"DENSITY_{k}"
            groups.append((k, label))
            elements = np.flatnonzero(bins == k) + 1
            lines.append(f"*ELSET,ELSET={label}")
            lines.extend(_csv_line(elements[j : j + 16]) for j in range(0, len(elements), 16))
    for k, label in groups:
        e1, e2, e3, g12, g13, g23 = constants * (k / 40)
        material = "PLA_RESEARCH" if mesh.solid_fraction is None else f"PLA_{k}"
        lines.extend(
            [
                f"*MATERIAL,NAME={material}",
                "*ELASTIC,TYPE=ENGINEERING CONSTANTS",
                _csv_line((e1, e2, e3, m.nu12, m.nu13, m.nu23, g12, g13)),
                _csv_line((g23,)),
                f"*SOLID SECTION,ELSET={label},MATERIAL={material},ORIENTATION=BUILD_AXES",
                ",",
            ]
        )
    lines.extend(
        [
            "*STEP,NLGEOM=NO",
            "*STATIC",
            "1.,1.",
            "*BOUNDARY",
            "LEFT,3,3,0.",
            "RIGHT,3,3,0.",
            "ANCHOR,1,2,0.",
            "ANCHOR_TWO,2,2,0.",
            f"NOSE,3,3,{-request.reference_deflection_mm:.12g}",
            "*NODE PRINT,NSET=LEFT,TOTALS=ONLY",
            "RF",
            "*NODE PRINT,NSET=RIGHT,TOTALS=ONLY",
            "RF",
            "*NODE PRINT,NSET=NOSE,TOTALS=ONLY",
            "RF",
            "*NODE FILE",
            "U",
            "*EL FILE, GLOBAL=YES",
            "S",
            "*END STEP",
        ]
    )
    return "\n".join(lines) + "\n"


def _ccx_float(number: str) -> float:
    return float(number.upper().replace("D", "E"))


def read_reactions(data: str) -> dict[str, float]:
    result = {}
    for which in ("LEFT", "RIGHT", "NOSE"):
        matches = re.findall(
            rf"total force\s+\(fx,fy,fz\)\s+for set {which} and time[^\n]*\n"
            rf"\s*({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})",
            data,
            flags=re.IGNORECASE,
        )
        if not matches:
            raise ValueError(f"CalculiX reaction output did not contain {which}")
        result[which] = _ccx_float(matches[-1][2])
    if not all(np.isfinite(list(result.values()))):
        raise ValueError("nonfinite reaction from CalculiX")
    return result


def read_fields(path: Path, point_count: int) -> tuple[np.ndarray, np.ndarray]:
    """Read the final ASCII FRD displacement and global stress nodal records."""
    found: dict[str, dict[int, list[float]]] = {}
    fields: dict[str, list[str]] = {}
    mode = ""
    for line in path.read_text(encoding="ascii").splitlines():
        split = line.split()
        record = line[:3].strip()
        if record == "-4":
            mode = split[1] if len(split) > 1 else ""
            if mode in ("DISP", "STRESS"):
                found[mode] = {}
                fields[mode] = []
        elif record == "-3":
            mode = ""
        elif mode in ("DISP", "STRESS") and record == "-5":
            fields[mode].append(split[1])
        elif mode in ("DISP", "STRESS") and record == "-1":
            node = int(line[3:13])
            count = 3 if mode == "DISP" else 6
            record_values = [_ccx_float(line[13 + 12 * j : 25 + 12 * j]) for j in range(count)]
            if node in found[mode]:
                raise ValueError("duplicate node in CalculiX field output")
            found[mode][node] = record_values
    if (
        fields.get("DISP", [])[:3] != ["D1", "D2", "D3"]
        or "SXX" not in fields.get("STRESS", [])[:6]
    ):
        raise ValueError("unexpected CalculiX field component labels")
    expected = set(range(1, point_count + 1))
    for which in ("DISP", "STRESS"):
        if set(found.get(which, {})) != expected:
            raise ValueError(f"CalculiX {which} does not cover every coupon node")
    u, s = (
        np.array([found[which][i] for i in range(1, point_count + 1)])
        for which in ("DISP", "STRESS")
    )
    if not np.isfinite(u).all() or not np.isfinite(s).all():
        raise ValueError("nonfinite values in CalculiX field output")
    return u, s[:, fields["STRESS"].index("SXX")]


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, sort_keys=True, allow_nan=False, indent=2) + "\n", "utf-8")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_case(request, mesh, orientation, case_dir, ccx, env):
    case_dir.mkdir()
    (case_dir / "coupon.inp").write_text(render_deck(request, mesh, orientation), "ascii")
    log = case_dir / "solver.log"
    with log.open("wb") as stream:
        solved = subprocess.run(
            [ccx, "-i", "coupon"],
            cwd=case_dir,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=120,
            check=False,
        )
    log_text = log.read_text(encoding="utf-8", errors="replace")
    if solved.returncode or "*ERROR" in log_text or "Job finished" not in log_text:
        raise ValueError(f"CalculiX {orientation} did not finish: {log_text[-2000:]}")
    reactions = read_reactions((case_dir / "coupon.dat").read_text("ascii"))
    load_force = -reactions["NOSE"]
    if min(load_force, reactions["LEFT"], reactions["RIGHT"]) <= 0:
        raise ValueError("unexpected vertical reaction direction")
    imbalance = abs(sum(reactions.values())) / load_force
    if imbalance > 1e-4:
        raise ValueError("vertical reactions do not balance the prescribed-load reaction")
    u, axial = read_fields(case_dir / "coupon.frd", len(mesh.points))
    nose_u = u[np.asarray(mesh.sets["NOSE"]) - 1, 2]
    if not np.allclose(nose_u, -request.reference_deflection_mm, rtol=2e-5, atol=1e-8):
        raise ValueError("CalculiX output did not reproduce the prescribed nose displacement")
    meshio.write(
        case_dir / "field.vtu",
        meshio.Mesh(
            mesh.points,
            [("hexahedron", mesh.hexahedra)],
            point_data={"displacement_mm": u, "axial_stress_mpa": axial},
            cell_data={}
            if mesh.solid_fraction is None
            else {"solid_fraction": [mesh.solid_fraction]},
        ),
    )
    # Contract only exposes surface vertices, bounding browser and Blender asset sizes.
    selected = np.unique(mesh.triangles)
    triangles = np.searchsorted(selected, mesh.triangles)
    replay = {
        "points_mm": mesh.points[selected].tolist(),
        "surface_triangles": triangles.tolist(),
        "displacement_mm": u[selected].tolist(),
        "axial_stress_mpa": axial[selected].tolist(),
        "reference_force_n": load_force,
    }
    summary = {
        "reference_force_n": load_force,
        "stiffness_n_per_mm": load_force / request.reference_deflection_mm,
        "vertical_reactions_n": reactions,
        "relative_force_imbalance": imbalance,
        "build_axis_in_coupon_coordinates": [0, 0, 1] if orientation == "flat" else [1, 0, 0],
    }
    return replay, summary


def solve_pair(
    request: BendingRequest,
    output_directory: Path,
    *,
    executable: str = "ccx",
    reconstructed: dict[Orientation, tuple[BendingMesh, dict[str, object]]] | None = None,
) -> Path:
    """Run both cases and publish the export together only after both pass checks."""
    output = output_directory.resolve()
    if output.exists():
        raise ValueError("output directory already exists; choose a fresh directory")
    ccx = shutil.which(executable)
    if not ccx:
        raise ValueError("CalculiX executable not found; install ccx or pass --ccx")
    ccx = str(Path(ccx).resolve())
    env = {**os.environ, "LC_ALL": "C", "OMP_NUM_THREADS": "1"}
    version_result = subprocess.run(
        [ccx, "-v"],
        env=env,
        capture_output=True,
        timeout=10,
        check=False,
        text=True,
    )
    version_match = re.search(r"Version\s+([0-9][0-9.]+)", version_result.stdout)
    if not version_match:
        raise ValueError("could not identify the CalculiX version")
    if reconstructed is not None and set(reconstructed) != set(MATERIAL_AXES):
        raise ValueError("toolpath mode requires both orientations")
    mesh = make_mesh(request) if reconstructed is None else None
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".calculix-", dir=output.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        _write_json(stage / "request.json", request.model_dump())
        cases = {}
        summaries = {}
        for direction in ("flat", "upright"):
            case_mesh, evidence = (
                (mesh, None) if reconstructed is None else reconstructed[direction]
            )
            cases[direction], summaries[direction] = _run_case(
                request, case_mesh, direction, stage / direction, ccx, env
            )
            if evidence is not None:
                summaries[direction].update(
                    geometry_evidence=evidence,
                    nodes=len(case_mesh.points),
                    elements=len(case_mesh.hexahedra),
                )
        _write_json(
            stage / "replay.json",
            {
                "schema_version": 1,
                "geometry": request.geometry.replay_geometry(),
                "reference_deflection_mm": request.reference_deflection_mm,
                "model_evidence": {
                    "source": request.material_source,
                    "elastic_constants": request.material.model_dump(),
                    "calculix_version": version_match[1],
                    "orientation_axes": MATERIAL_AXES,
                    "research_only": True,
                    **(
                        {
                            "voxel_mm": summaries["flat"]["geometry_evidence"]["voxel_mm"],
                            "fe_cell_edges_mm": summaries["flat"]["geometry_evidence"][
                                "fe_cell_edges_mm"
                            ],
                            "gcode_sha256": {
                                role: values["geometry_evidence"]["gcode_sha256"]
                                for role, values in summaries.items()
                            },
                        }
                        if reconstructed is not None
                        else {}
                    ),
                },
                "cases": cases,
                "geometry_mode": "toolpath_occupancy"
                if reconstructed is not None
                else "solid_coupon",
            },
        )
        _write_json(
            stage / "summary.json",
            {
                "schema_version": 1,
                "model": "small-strain orthotropic elastic with idealized support and nose lines",
                "geometry_mode": "toolpath_occupancy"
                if reconstructed is not None
                else "solid_coupon",
                "failure_prediction": None,
                "status": "simulation_only_not_material_validated",
                "material_source": request.material_source,
                "calculix_version": version_match[1],
                **(
                    {}
                    if mesh is None
                    else {"nodes": len(mesh.points), "elements": len(mesh.hexahedra)}
                ),
                "cases": summaries,
                "upright_to_flat_stiffness": (
                    summaries["upright"]["stiffness_n_per_mm"]
                    / summaries["flat"]["stiffness_n_per_mm"]
                ),
            },
        )
        _write_json(
            stage / "manifest.json",
            {
                "schema_version": 1,
                "calculix_version": version_match[1],
                "calculix_binary_sha256": _hash(Path(ccx)),
                "adapter_sha256": _hash(Path(__file__)),
                **(
                    {
                        "toolpath_adapter_sha256": _hash(
                            Path(__file__).with_name("toolpath_flexure.py")
                        )
                    }
                    if reconstructed is not None
                    else {}
                ),
                "files": {
                    path.relative_to(stage).as_posix(): _hash(path)
                    for path in sorted(stage.rglob("*"))
                    if path.is_file()
                },
            },
        )
        if output.exists():
            raise ValueError("output directory already exists; choose a fresh directory")
        stage.rename(output)
    return output


def write_measurement_trace(
    bundle: Path, replay_path: Path, orientation: Orientation, output_csv: Path
) -> dict[str, object]:
    """Export the verified loading chord, with no extrapolation or new FE solve."""
    if orientation not in MATERIAL_AXES:
        raise ValueError("orientation must be flat or upright")
    result = replay_bundle(bundle)
    model = json.loads(replay_path.read_bytes())
    if not isinstance(model, dict) or model.get("schema_version") != 1:
        raise ValueError("unsupported CalculiX replay schema")
    geometry_data = model.get("geometry")
    if (
        not isinstance(geometry_data, dict)
        or not Geometry.model_fields.keys() <= geometry_data.keys()
    ):
        raise ValueError("CalculiX replay has incomplete geometry")
    geometry = Geometry.model_validate({key: geometry_data[key] for key in Geometry.model_fields})
    reference = model.get("reference_deflection_mm")
    if (
        isinstance(reference, bool)
        or not isinstance(reference, (int, float))
        or not np.isfinite(reference)
        or reference <= 0
    ):
        raise ValueError("CalculiX replay has an invalid reference deflection")
    metadata = result["metadata"]
    if metadata["source_origin"] not in ("laboratory", "synthetic"):
        raise ValueError("replay trace requires laboratory or synthetic specimen data")
    if metadata["orientation"] != orientation or metadata["profile"] != "dense":
        raise ValueError("bundle orientation and dense profile must match the selected case")
    for key in ("span_mm", "width_mm", "depth_mm"):
        if not np.isclose(metadata[key], getattr(geometry, key), rtol=0, atol=1e-6):
            raise ValueError(f"bundle {key} differs from the solver geometry")
    metric = result["metrics"]["slope_n_per_mm"]
    if metric["value"] is None or len(metric["rows"]) < 2:
        raise ValueError("bundle does not have a qualified elastic chord")
    lower, upper = result["chord_targets_mm"]
    upper = min(upper, reference)
    if upper <= lower:
        raise ValueError("the cached solution does not reach into the eligible elastic chord")
    first_row, last_row = min(metric["rows"]), max(metric["rows"])
    points = [
        (point["time_s"], point["deflection_mm"])
        for point in result["trace"]
        if first_row <= point["row"] <= last_row
    ]
    if len(points) < 2 or any(t is None or d is None for t, d in points):
        raise ValueError("elastic chord is missing replay time or deflection samples")
    times, deflections = np.array(points, dtype=float).T
    if (
        not np.isfinite(times).all()
        or not np.isfinite(deflections).all()
        or not np.all(np.diff(times) > 0)
        or not np.all(np.diff(deflections) > 0)
        or deflections[0] > lower + 1e-9
        or deflections[-1] < upper - 1e-9
    ):
        raise ValueError("elastic chord must strictly advance and bracket the replay range")
    keep = (deflections > lower + 1e-9) & (deflections < upper - 1e-9)
    first, last = np.interp([lower, upper], deflections, times)
    times_out = np.concatenate(([first], times[keep], [last])) - first
    displacements_out = np.concatenate(([lower], deflections[keep], [upper]))
    # Blender keyframing is bounded; retain both endpoints and evenly subsample
    # long, monotonic traces without filtering or changing their preserved source.
    if len(times_out) > 4000:
        indices = np.linspace(0, len(times_out) - 1, num=4000, dtype=int)
        times_out, displacements_out = times_out[indices], displacements_out[indices]
    with output_csv.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("time_s", "deflection_mm"))
        writer.writerows(zip(times_out.tolist(), displacements_out.tolist(), strict=True))
    return {
        "orientation": orientation,
        "source_processing_id": result["processing_id"],
        "solver_replay_sha256": _hash(replay_path),
        "chord_range_mm": [lower, upper],
        "rows_written": len(times_out),
    }
