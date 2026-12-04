"""Orca role filtering and VOLCO reconstruction with locality-optimized sphere updates."""

# This study adapter uses a separately installed VOLCO checkout. It is not a general slicer parser.
import argparse
import contextlib
import hashlib
import json
import logging
import math
import os
import re
from pathlib import Path

import numpy as np
from app.configs.printer import Printer
from app.configs.simulation import Simulation
from app.geometry.sphere import Sphere
from app.geometry.voxel_space import VoxelSpace
from app.instructions.gcode import Gcode

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("gcode", type=Path)
parser.add_argument("output_prefix", type=Path)
parser.add_argument("--orientation", required=True, choices=["flat", "upright"])
parser.add_argument("--pitch", type=float, default=0.05, choices=[0.05, 0.1])
parser.add_argument("--volco-root", type=Path, required=True)
args = parser.parse_args()
case, h, filename = args.orientation, args.pitch, args.gcode
if filename.stat().st_size > 16 * 1024**2:
    raise ValueError("G-code exceeds the 16 MiB study adapter limit")
array_output = Path(str(args.output_prefix) + ".npy")
record_output = Path(str(args.output_prefix) + ".json")
if array_output.exists() or record_output.exists():
    raise ValueError("choose a new reconstruction output prefix")
logging.getLogger().setLevel(logging.WARNING)
data = filename.read_bytes()
source = data.decode()
header = re.findall(r"^EXCLUDE_OBJECT_DEFINE .*?POLYGON=(\[.*\])\s*$", source, re.M)
if len(header) != 1:
    raise ValueError("expected one tagged Orca specimen with an object polygon")
p = np.array(json.loads(header[0]))
lo = p.min(axis=0)
envelope_xy = np.array((80, 10) if case == "flat" else (4, 10))
if not np.allclose(p.max(axis=0) - lo, envelope_xy, atol=0.002):
    raise ValueError("object polygon does not match the nominal 80 × 10 × 4 mm study coupon")
if not re.search(r"^M83(?:\s|$)", source, re.M):
    raise ValueError("relative extruder commands (M83) are required")
coords = np.zeros(3)
active = False
role = ""
moves = ["G90", "G21", "M83"]
vol = 0
count = 0
by_role = {}
roles = {
    "Outer wall",
    "Inner wall",
    "Internal solid infill",
    "Top surface",
    "Bottom surface",
    "Gap infill",
    "Sparse infill",
}
planes = set()
for line in source.splitlines():
    if line.startswith(";TYPE:"):
        role = line.split(":", 1)[1].strip()
    command = line.split(";", 1)[0].strip()
    if command.startswith("EXCLUDE_OBJECT_START "):
        active = True
    if command.startswith("EXCLUDE_OBJECT_END"):
        active = False
    if not command:
        continue
    tok = command.split()
    if tok[0] in ("G91", "G20", "M82") or active and tok[0] in ("G2", "G3"):
        raise ValueError(f"unsupported positioning, extrusion mode, or arc: {tok[0]}")
    if tok[0] == "G92" and any(w[0] in "XYZ" for w in tok[1:]):
        raise ValueError("XYZ coordinate resets are unsupported")
    if tok[0] not in ("G0", "G1"):
        continue
    params = {w[0]: float(w[1:]) for w in tok[1:] if w[0] in "XYZEF"}
    old = coords.copy()
    for i, k in enumerate("XYZ"):
        if k in params:
            coords[i] = params[k]
    e = params.get("E", 0.0)
    if not active or role not in roles or e <= 0 or np.linalg.norm(old - coords) < 1e-8:
        continue
    if abs(old[2] - coords[2]) >= 1e-7:
        raise ValueError("non-planar extrusion is unsupported")
    a = old.copy()
    b = coords.copy()
    a[:2] -= lo
    b[:2] -= lo
    if np.min([a[:2], b[:2]]) < -0.001 or np.any(np.maximum(a[:2], b[:2]) > envelope_xy + 0.005):
        raise ValueError("specimen extrusion moves outside its declared polygon envelope")
    moves.append(f"G1 X{a[0]:.6f} Y{a[1]:.6f} Z{a[2]:.6f}")
    moves.append(f"G1 X{b[0]:.6f} Y{b[1]:.6f} Z{b[2]:.6f} E{e:.8f}")
    planes.add(round(b[2], 5))
    v = e * math.pi * (1.75 / 2) ** 2
    vol += v
    by_role[role] = by_role.get(role, 0) + v
    count += 1
expected_count = 20 if case == "flat" else 400
if len(planes) != expected_count or not np.allclose(
    sorted(planes), 0.2 * np.arange(1, expected_count + 1), atol=1e-5, rtol=0
):
    raise ValueError("expected 0.20 mm fixed layers from the build plate to the coupon top")
printer = Printer(config_path=str(args.volco_root / "examples/printer_settings.json"))
simcfg = json.loads((args.volco_root / "examples/simulation_settings.json").read_text())
simcfg.update(
    voxel_size=h,
    step_size=0.12,
    sphere_z_offset=0.1,
    z_offset=h,
    consider_acceleration=False,
    solver_tolerance=0.00001,
)
simulation = Simulation(config_dict=simcfg, printer=printer)
gc = Gcode(gcode_content="\n".join(moves), printer=printer)
gc.read()
space = VoxelSpace(gc, simulation, printer)
margin = round(1 / h)
nx = round((80 if case == "flat" else 4) / h)
ny = round(10 / h)
nz = round(max(planes) / h)
space.dimensions = dict(x=nx + 2 * margin, y=ny + 2 * margin, z=nz)
space.filament_translations = {"x": margin * h, "y": margin * h}
space.initialize_space()
global_filled = 0
volume_commanded = 0.0
layer_volume = 0.0
layer_filled = 0
prev_z = None


def local_deposit(
    self,
    voxel_space,
    nozzle_height,
    sphere_volume,
    voxel_space_target_volume,
    solver_tolerance,
    radius_increment,
):
    # Local nearest-empty approximation using VOLCO coordinates and sphere bounds.
    global global_filled, volume_commanded, layer_volume, layer_filled, prev_z
    volume_commanded += sphere_volume
    if prev_z is None or abs(prev_z - nozzle_height) > 1e-8:
        layer_volume = 0.0
        layer_filled = 0
        prev_z = nozzle_height
    layer_volume += sphere_volume
    want = min(round(layer_volume / h**3) - layer_filled, round(2 * sphere_volume / h**3))
    if want <= 0:
        return voxel_space
    center = np.array(self.centre_coordinates)
    radius = max(0.24, self.estimate_initial_radius(want * h**3))
    while True:
        bounds = self.find_sphere_limits(radius, nozzle_height)
        low = np.maximum(0, bounds[0])
        high = np.minimum(voxel_space.shape, np.array(bounds[1]) + 1)
        if np.any(high <= low):
            raise RuntimeError("empty deposition neighborhood")
        sl = tuple(slice(i, j) for i, j in zip(low, high))
        box = voxel_space[sl]
        x, y, z = np.where(box == 0)
        d = (
            ((x + low[0] + 0.5) * h - center[0]) ** 2
            + ((y + low[1] + 0.5) * h - center[1]) ** 2
            + ((z + low[2] + 0.5) * h - center[2]) ** 2
        )
        ok = d <= radius**2
        if ok.sum() >= want:
            break
        radius += 0.12
        if radius > 0.72:
            want = min(want, int(ok.sum()))
            if want <= 0:
                return voxel_space
            break
    loc = np.argpartition(d, want - 1)[:want]
    box[x[loc], y[loc], z[loc]] = 1
    global_filled += want
    layer_filled += want
    return voxel_space


def fast_path(
    self,
    number_simulation_steps,
    step_size,
    direction_vector,
    filament_initial_coordinates,
    volumes,
):
    for step in range(number_simulation_steps):
        nominal_increment = volumes[-1] / number_simulation_steps
        p = [
            x + (step + 0.5) * step_size * d
            for x, d in zip(filament_initial_coordinates, direction_vector)
        ]
        z = p[2]
        p[2] -= self._simulation.sphere_z_offset
        Sphere(p, h).deposit_sphere(
            self.space,
            z,
            nominal_increment,
            global_filled * h**3 + nominal_increment,
            self._simulation.solver_tolerance,
            self._simulation.radius_increment,
        )


def nsteps(self, length):
    n = max(1, int(round(length / self._simulation.step_size)))
    return n, length / n


Sphere.deposit_sphere = local_deposit
VoxelSpace._deposit_filament = fast_path
VoxelSpace._find_simulation_step_info = nsteps
with open(os.devnull, "w") as null, contextlib.redirect_stdout(null):
    space.print()
if np.count_nonzero(space.space) != global_filled:
    raise RuntimeError("deposition voxel count did not balance")
grid = space.space[margin : margin + nx, margin : margin + ny, :]
if grid.shape != (nx, ny, nz):
    raise RuntimeError("unexpected build envelope")
if case == "upright":
    grid = np.flip(grid.transpose(2, 1, 0), 2)
if abs(volume_commanded - vol) >= 0.001:
    raise RuntimeError("extrusion volume accounting diverged")
if not 0.8 * vol < global_filled * h**3 < 1.001 * vol:
    raise RuntimeError("reconstructed material volume diverged from submitted G-code")
stats = dict(
    deposition_variant=(
        "VOLCO geometry, nearest empty voxels with per-layer volume accounting "
        "and bounded lateral spread"
    ),
    input_sha256=hashlib.sha256(data).hexdigest(),
    layers=len(planes),
    moves=count,
    commanded_volume_mm3=vol,
    role_volumes_mm3=by_role,
    full_reconstructed_volume_mm3=global_filled * h**3,
    nominal_envelope_filled_fraction=float(grid.mean()),
    outside_xy_envelope_volume_mm3=float((global_filled - np.count_nonzero(grid)) * h**3),
    voxel_mm=h,
    bed_basis="identity"
    if case == "flat"
    else (
        "printer Z -> coupon X; printer Y -> coupon Y; negative printer X -> coupon Z, "
        "90-degree proper rotation"
    ),
)
args.output_prefix.parent.mkdir(parents=True, exist_ok=True)
with array_output.open("xb") as destination:
    np.save(destination, grid, allow_pickle=False)
with record_output.open("x", encoding="utf-8") as destination:
    json.dump(stats, destination, indent=2, allow_nan=False)
    destination.write("\n")
print(json.dumps(stats))
