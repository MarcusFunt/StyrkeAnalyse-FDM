"""Use reconstructed deposition occupancy, not a decorative shell, in elastic FEA."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

from fdm_strength.calculix_flexure import BendingMesh, BendingRequest, Orientation, solve_pair

_OFFSETS = np.asarray(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
)
_FACES = (
    ((0, 0, -1), (0, 3, 2, 1)),
    ((0, 0, 1), (4, 5, 6, 7)),
    ((0, -1, 0), (0, 1, 5, 4)),
    ((0, 1, 0), (3, 7, 6, 2)),
    ((-1, 0, 0), (0, 4, 7, 3)),
    ((1, 0, 0), (1, 2, 6, 5)),
)
MIN_CELL_FILL = 0.15
MAX_FE_CELLS = 60_000
MAX_VOXELS = 120_000_000


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _indices(lengths, pitch: float, description: str) -> np.ndarray:
    steps = np.asarray(lengths) / pitch
    rounded = np.rint(steps)
    if not np.allclose(steps, rounded, atol=1e-7, rtol=0):
        raise ValueError(f"{description} must lie exactly on its grid; use a compatible pitch")
    return rounded.astype(int)


def occupancy_mesh(request: BendingRequest, occupancy: np.ndarray, pitch: float, fe_pitch: float):
    if not np.isfinite([pitch, fe_pitch]).all() or not (0.01 <= pitch <= fe_pitch <= 2):
        raise ValueError("require 0.01 mm ≤ voxel pitch ≤ FE pitch ≤ 2 mm")
    g = request.geometry.replay_geometry()
    envelope = [g[key] for key in ("length_mm", "width_mm", "depth_mm")]
    fine_shape = _indices(envelope, pitch, "coupon dimensions")
    coarse_shape = _indices(envelope, fe_pitch, "coupon dimensions")
    if np.prod(fine_shape, dtype=float) > MAX_VOXELS or np.prod(coarse_shape) > MAX_FE_CELLS:
        raise ValueError("geometry exceeds the voxel or FE mesh limit; use a coarser pitch")
    if min(coarse_shape[1:]) < 2:
        raise ValueError("at least two elements are required through coupon width and depth")
    ratio = int(_indices([fe_pitch], pitch, "FE pitch")[0])
    fixture = _indices(
        [g["left_support_x_mm"], g["right_support_x_mm"], g["nose_x_mm"]],
        fe_pitch,
        "fixture lines",
    )
    if occupancy.shape != tuple(fine_shape) or occupancy.dtype.kind not in "biu":
        raise ValueError(
            "occupancy must be a binary coupon-axes array covering the nominal envelope"
        )
    nx, ny, nz = coarse_shape
    # Check values in slabs, avoiding a second full-resolution copy.
    if any(slab.min() < 0 or slab.max() > 1 for slab in occupancy):
        raise ValueError("occupancy array contains values other than 0 and 1")
    density = (
        occupancy.reshape(nx, ratio, ny, ratio, nz, ratio).sum(axis=(1, 3, 5), dtype=np.int32)
        / ratio**3
    )
    mask = density >= MIN_CELL_FILL
    _, components = ndimage.label(mask)
    if components != 1:
        raise ValueError(f"expected one face-connected specimen, found {components} at FE scale")

    low = np.argwhere(mask)
    corners = low[:, None, :] + _OFFSETS
    node_shape = tuple(coarse_shape + 1)
    ids = np.ravel_multi_index(tuple(corners.transpose(2, 0, 1)), node_shape)
    used, remap = np.unique(ids, return_inverse=True)
    elements = remap.reshape(-1, 8)
    xyz = np.stack(np.unravel_index(used, node_shape), axis=-1)
    triangles = []
    surrounded = np.pad(mask, 1)
    for direction, face in _FACES:
        exterior = ~surrounded[tuple((low + 1 + direction).T)]
        exposed = elements[exterior][:, face]
        triangles.extend((exposed[:, [0, 1, 2]], exposed[:, [0, 2, 3]]))

    def line(x: int, z: int, name: str) -> np.ndarray:
        selected = np.flatnonzero((xyz[:, 0] == x) & (xyz[:, 2] == z))
        if selected.size < 3 or np.ptp(xyz[selected, 1]) < ny / 2:
            raise ValueError(f"not enough occupied width at the {name} fixture line")
        return selected

    left, right, nose = (
        line(fixture[0], 0, "left support"),
        line(fixture[1], 0, "right support"),
        line(fixture[2], nz, "loading nose"),
    )

    def anchor(indices: np.ndarray) -> int:
        return int(indices[np.argmin(np.abs(xyz[indices, 1] - ny / 2))] + 1)

    sets = {
        "LEFT": (left + 1).tolist(),
        "RIGHT": (right + 1).tolist(),
        "NOSE": (nose + 1).tolist(),
        "ANCHOR": [anchor(left)],
        "ANCHOR_TWO": [anchor(right)],
    }
    evidence = {
        "occupied_envelope_fraction": float(density.mean()),
        "represented_solid_volume_mm3": float(density[mask].sum() * fe_pitch**3),
        "omitted_solid_volume_mm3": float(density[~mask].sum() * fe_pitch**3),
        "min_retained_cell_solid_fraction": MIN_CELL_FILL,
        "fe_cell_edges_mm": fe_pitch,
    }
    mesh = BendingMesh(xyz * fe_pitch, elements, np.concatenate(triangles), sets, density[mask])
    return mesh, evidence


def solve_toolpath_pair(
    request: BendingRequest,
    output: Path,
    sources: dict[Orientation, tuple[Path, Path, Path]],
    *,
    fe_pitch: float = 0.4,
    executable: str = "ccx",
    reconstruction_revision: str | None = None,
    reconstruction_adapter: Path | None = None,
) -> Path:
    if set(sources) != {"flat", "upright"}:
        raise ValueError("toolpath mode requires both orientations")
    reconstructed = {}
    for orientation, (gcode, grid, record) in sources.items():
        metadata = json.loads(record.read_text("utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("reconstruction metadata must be an object")
        gcode_sha = _sha(gcode)
        if metadata.get("input_sha256") != gcode_sha:
            raise ValueError(f"{orientation} reconstruction is not linked to this G-code (SHA-256)")
        expected_basis = "identity" if orientation == "flat" else "printer Z -> coupon X;"
        basis = metadata.get("bed_basis")
        if not isinstance(basis, str) or not basis.startswith(expected_basis):
            raise ValueError(
                f"{orientation} reconstruction does not declare the expected axis mapping"
            )
        variant, pitch = metadata.get("deposition_variant"), metadata.get("voxel_mm")
        if not isinstance(variant, str) or not variant.strip() or len(variant) > 500:
            raise ValueError("reconstruction must declare its deposition method")
        if type(pitch) not in (int, float):
            raise ValueError("reconstruction must declare a numeric voxel pitch")
        if grid.suffix.lower() != ".npy" or grid.stat().st_size > 125_000_000:
            raise ValueError("expected an uncompressed binary occupancy .npy (at most 125 MB)")
        occupancy = np.load(grid, allow_pickle=False, mmap_mode="r")
        mesh, evidence = occupancy_mesh(request, occupancy, pitch, fe_pitch)
        reconstructed[orientation] = (
            mesh,
            {
                **evidence,
                "gcode_sha256": gcode_sha,
                "occupancy_sha256": _sha(grid),
                "reconstruction_metadata_sha256": _sha(record),
                "deposition_method": variant,
                "voxel_mm": pitch,
                "axis_mapping": basis,
                "reconstruction_revision": reconstruction_revision,
                "reconstruction_adapter_sha256": (
                    None if reconstruction_adapter is None else _sha(reconstruction_adapter)
                ),
            },
        )
    if reconstructed["flat"][1]["gcode_sha256"] == reconstructed["upright"][1]["gcode_sha256"]:
        raise ValueError("flat and upright need distinct G-code inputs")
    if any(
        reconstructed["flat"][1][key] != reconstructed["upright"][1][key]
        for key in ("deposition_method", "voxel_mm")
    ):
        raise ValueError("flat and upright must use the same voxel pitch and reconstruction method")
    return solve_pair(request, output, executable=executable, reconstructed=reconstructed)
