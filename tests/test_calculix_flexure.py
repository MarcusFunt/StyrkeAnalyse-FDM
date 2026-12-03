import json
import os
import shutil
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from fdm_strength.calculix_flexure import (
    BendingRequest,
    make_mesh,
    render_deck,
    solve_pair,
)
from fdm_strength.cli import app


def request_data(e3=1750.0, cells=32):
    return {
        "schema_version": 1,
        "geometry": {"length_mm": 80, "width_mm": 10, "depth_mm": 4, "span_mm": 64},
        "material": {
            "e1_mpa": 3500,
            "e2_mpa": 3500,
            "e3_mpa": e3,
            "nu12": 0.3,
            "nu13": 0.3,
            "nu23": 0.3,
            "g12_mpa": 3500 / 2.6,
            "g13_mpa": 3500 / 2.6,
            "g23_mpa": 3500 / 2.6,
        },
        "material_source": "Synthetic verification constants, not measured PLA",
        "reference_deflection_mm": 0.35,
        "mesh": {"span_cells": cells, "width_cells": 4, "depth_cells": 4},
    }


def test_mesh_uses_exact_fixture_centres_and_is_shared():
    request = BendingRequest.model_validate(request_data())
    mesh = make_mesh(request)
    for name, x, z in (("LEFT", 8, 0), ("RIGHT", 72, 0), ("NOSE", 40, 4)):
        assert len(mesh.sets[name]) == 5
        points = mesh.points[np.asarray(mesh.sets[name]) - 1]
        assert np.all(points[:, 0] == x)
        assert np.all(points[:, 2] == z)
    assert mesh.triangles.max() < len(mesh.points)
    flat, upright = (render_deck(request, mesh, direction) for direction in ("flat", "upright"))
    assert flat.replace("1,0,0,0,1,0", "0,0,-1,0,1,0") == upright
    assert "*NODE FILE" in flat
    assert "*EL FILE, GLOBAL=YES" in flat


@pytest.mark.parametrize(
    ("field", "name", "value"),
    [
        ("geometry", "span_mm", 80),
        ("material", "nu12", 3.0),
        ("geometry", "depth_mm", True),
        ("mesh", "span_cells", 31),
    ],
)
def test_invalid_input_rejected(field, name, value):
    data = request_data()
    data[field][name] = value
    with pytest.raises(ValueError):
        BendingRequest.model_validate(data)


def test_cli_does_not_create_output_on_bad_input(tmp_path):
    request = tmp_path / "request.json"
    request.write_text("{}")
    output = tmp_path / "result"
    result = CliRunner().invoke(app, ["flexure-calculix", str(request), str(output)])
    assert result.exit_code == 2
    assert "Invalid value" in result.output
    assert not output.exists()


@pytest.mark.skipif(
    not (os.environ.get("FDM_CCX_EXECUTABLE") or shutil.which("ccx")), reason="ccx not installed"
)
def test_real_ccx_isotropic_and_directional_integrated_fields(tmp_path):
    executable = os.environ.get("FDM_CCX_EXECUTABLE", "ccx")
    roots = (tmp_path / "iso", tmp_path / "directional", tmp_path / "refined")
    requests = (request_data(3500), request_data(), request_data(cells=48))
    for root, values in zip(roots, requests, strict=True):
        solve_pair(BendingRequest.model_validate(values), root, executable=executable)
    results = [json.loads((root / "summary.json").read_text()) for root in roots]
    iso, direction, refined = [result["upright_to_flat_stiffness"] for result in results]
    assert iso == pytest.approx(1.0, rel=0.005)
    assert 0.45 < direction < 0.57
    assert refined == pytest.approx(direction, rel=0.06)
    assert results[0]["cases"]["flat"]["stiffness_n_per_mm"] == pytest.approx(
        48 * 3500 * (10 * 4**3 / 12) / 64**3, rel=0.03
    )
    replay = json.loads((roots[1] / "replay.json").read_text())
    for name in ("flat", "upright"):
        payload = replay["cases"][name]
        assert len(payload["points_mm"]) == len(payload["displacement_mm"])
        assert min(payload["axial_stress_mpa"]) < 0 < max(payload["axial_stress_mpa"])
        assert min(row[2] for row in payload["displacement_mm"]) < -0.34
        assert np.asarray(payload["surface_triangles"]).max() < len(payload["points_mm"])
        assert results[1]["cases"][name]["relative_force_imbalance"] < 1e-4
        assert (roots[1] / name / "field.vtu").is_file()
    assert Path(roots[1] / "manifest.json").is_file()


def test_measurement_trace_reuses_cache_with_exact_chord_bound(tmp_path):
    import csv

    from fdm_strength.calculix_flexure import write_measurement_trace
    from fdm_strength.flexure_bundle import create_bundle

    examples = Path(__file__).resolve().parents[1] / "examples" / "flexure"
    params = json.loads((examples / "golden.json").read_text())
    source = (examples / "golden.csv").read_bytes()
    bundle = create_bundle(source, json.dumps(params).encode(), tmp_path / "bundles")
    cache = tmp_path / "replay.json"
    cache.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "geometry": BendingRequest.model_validate(
                    request_data()
                ).geometry.replay_geometry(),
                "reference_deflection_mm": 0.35,
            }
        )
    )
    output = tmp_path / "elastic.csv"
    info = write_measurement_trace(bundle, cache, "flat", output)
    data = list(csv.DictReader(output.open()))
    assert info["orientation"] == "flat"
    assert len(data) == 3
    assert float(data[0]["deflection_mm"]) == pytest.approx(0.0853333)
    assert float(data[-1]["deflection_mm"]) == pytest.approx(0.35)
    assert float(data[0]["time_s"]) == 0
    assert float(data[-1]["time_s"]) == pytest.approx(1.55078125)
    with pytest.raises(ValueError, match="orientation"):
        write_measurement_trace(bundle, cache, "upright", tmp_path / "wrong.csv")
    assert not (tmp_path / "wrong.csv").exists()
