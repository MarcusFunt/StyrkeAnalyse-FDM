import hashlib
import json
import os
import shutil
from pathlib import Path

import meshio
import numpy as np
import pytest

from fdm_strength.calculix_flexure import BendingRequest, render_deck
from fdm_strength.toolpath_flexure import occupancy_mesh, solve_toolpath_pair


@pytest.fixture
def request_model():
    path = Path(__file__).parents[1] / "examples/calculix-flexure/synthetic.json"
    values = json.loads(path.read_text())
    values["material"]["e3_mpa"] = values["material"]["e1_mpa"]
    return BendingRequest.model_validate(values)


def test_internal_void_produces_internal_faces_and_changes_deck(request_model):
    occupancy = np.ones((160, 20, 8), dtype=np.uint8)
    full, _ = occupancy_mesh(request_model, occupancy, 0.5, 1)
    occupancy[40:120, 4:16, 2:6] = 0
    occupancy[12, 4, 4] = 0
    hollow, stats = occupancy_mesh(request_model, occupancy, 0.5, 1)
    assert len(hollow.hexahedra) == len(full.hexahedra) - 40 * 6 * 2
    assert len(hollow.triangles) > len(full.triangles)
    assert stats["represented_solid_volume_mm3"] == 3200 - 480 - 0.125
    assert stats["omitted_solid_volume_mm3"] == 0
    deck = render_deck(request_model, hollow, "upright")
    assert "*ELSET,ELSET=DENSITY_35" in deck
    assert "*ELSET,ELSET=DENSITY_40" in deck
    assert "0,0,-1,0,1,0" in deck


def test_rejects_split_geometry_and_invalid_voxels(request_model):
    occupancy = np.ones((80, 10, 4), dtype=np.uint8)
    occupancy[39] = 0
    with pytest.raises(ValueError, match="found 2"):
        occupancy_mesh(request_model, occupancy, 1, 1)
    occupancy[39] = 2
    with pytest.raises(ValueError, match="0 and 1"):
        occupancy_mesh(request_model, occupancy, 1, 1)
    occupancy[39] = 1
    occupancy[39:41, :, 3] = 0
    with pytest.raises(ValueError, match="loading nose"):
        occupancy_mesh(request_model, occupancy, 1, 1)


def sources(tmp_path):
    pair = {}
    for direction in ("flat", "upright"):
        code = tmp_path / f"{direction}.gcode"
        grid = tmp_path / f"{direction}.npy"
        record = tmp_path / f"{direction}.json"
        code.write_text(f";synthetic fixture for {direction}")
        occupancy = np.ones((80, 10, 4), dtype=np.uint8)
        if direction == "upright":
            occupancy[16:64, 2:8, 1:3] = 0
        np.save(grid, occupancy)
        record.write_text(
            json.dumps(
                {
                    "input_sha256": hashlib.sha256(code.read_bytes()).hexdigest(),
                    "bed_basis": "identity" if direction == "flat" else "printer Z -> coupon X;",
                    "deposition_variant": "synthetic geometry for test",
                    "voxel_mm": 1,
                }
            )
        )
        pair[direction] = code, grid, record
    return pair


def test_rejects_reconstruction_from_wrong_gcode(request_model, tmp_path):
    pair = sources(tmp_path)
    pair["flat"][0].write_text("; different file")
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="SHA-256"):
        solve_toolpath_pair(request_model, output, pair, fe_pitch=1)
    assert not output.exists()


@pytest.mark.skipif(
    not (os.environ.get("FDM_CCX_EXECUTABLE") or shutil.which("ccx")), reason="ccx not installed"
)
def test_hollow_specimen_changes_actual_calculix_solve(request_model, tmp_path):
    root = solve_toolpath_pair(
        request_model,
        tmp_path / "out",
        sources(tmp_path),
        fe_pitch=1,
        executable=os.environ.get("FDM_CCX_EXECUTABLE", "ccx"),
    )
    s = json.loads((root / "summary.json").read_text())
    replay = json.loads((root / "replay.json").read_text())
    assert s["failure_prediction"] is None
    evidence = replay["model_evidence"]
    assert evidence["research_only"] is True
    assert evidence["source"] == request_model.material_source
    assert evidence["elastic_constants"] == request_model.material.model_dump()
    assert evidence["fe_cell_edges_mm"] == 1
    assert (
        evidence["gcode_sha256"]["flat"] == s["cases"]["flat"]["geometry_evidence"]["gcode_sha256"]
    )
    assert s["geometry_mode"] == replay["geometry_mode"] == "toolpath_occupancy"
    assert 0.80 < s["upright_to_flat_stiffness"] < 0.99
    assert s["cases"]["upright"]["geometry_evidence"]["occupied_envelope_fraction"] == 0.82
    assert s["cases"]["upright"]["relative_force_imbalance"] < 1e-4
    field = meshio.read(root / "upright/field.vtu")
    assert len(field.cell_data_dict["solid_fraction"]["hexahedron"]) == 2624
