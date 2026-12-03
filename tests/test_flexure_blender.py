"""Pure and optional headless checks for the Blender replay adapter."""

import json
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_flexure_blender.py"


def _functions():
    return runpy.run_path(str(SCRIPT))


def _payload():
    case = {
        "points_mm": [[0, 0, 0], [1, 0, 0], [1, 2, 1], [1, 0, 1]],
        "surface_triangles": [[0, 1, 2], [0, 2, 3]],
        "displacement_mm": [[0, 0, 0], [0, 0, -0.02], [0, 0, -0.1], [0, 0, -0.1]],
        "axial_stress_mpa": [-12, 0, 6, 8],
        "reference_force_n": 5,
    }
    return {
        "schema_version": 1,
        "geometry": {
            "length_mm": 80,
            "width_mm": 10,
            "depth_mm": 4,
            "span_mm": 64,
            "left_support_x_mm": 8,
            "right_support_x_mm": 72,
            "nose_x_mm": 40,
        },
        "reference_deflection_mm": 0.1,
        "cases": {"flat": case, "upright": {**case, "axial_stress_mpa": [-16, 0, 5, 6]}},
    }


def test_choose_case_and_share_stress_scale():
    replay = _functions()["validate_replay"](_payload())
    assert replay["stress_limit_mpa"] == 16
    assert replay["cases"]["upright"]["reference_force_n"] == 5


@pytest.mark.parametrize("change", ["nan", "dangling", "shape_count", "span", "degenerate"])
def test_malformed_replay_is_rejected(change):
    payload = _payload()
    case = payload["cases"]["flat"]
    if change == "nan":
        case["axial_stress_mpa"][0] = float("nan")
    elif change == "dangling":
        case["surface_triangles"][0][2] = 100
    elif change == "shape_count":
        case["displacement_mm"].pop()
    elif change == "degenerate":
        case["surface_triangles"][0] = [0, 0, 1]
    else:
        payload["geometry"]["span_mm"] = 80
    with pytest.raises(ValueError):
        _functions()["validate_replay"](payload)


def test_trace_uses_elapsed_time_and_rejects_extrapolation(tmp_path):
    trace = tmp_path / "trace.csv"
    trace.write_text("time_s,deflection_mm\n4,0\n4.5,0.05\n5,0.1\n")
    make = _functions()["make_timeline"]
    assert make(0.1, 30, 2, trace) == [(1, 0), (16, 0.5), (31, 1)]
    assert make(0.1, 30, 2) == [(1, 0), (61, 1)]
    trace.write_text("time_s,deflection_mm\n0,0\n1,0.2\n")
    with pytest.raises(ValueError, match="elastic"):
        make(0.1, 30, 2, trace)


@pytest.mark.skipif(shutil.which("blender") is None, reason="Blender is not installed")
def test_headless_blender_replay_saves_and_reopens(tmp_path):
    payload_file = tmp_path / "replay.json"
    payload_file.write_text(json.dumps(_payload()), encoding="utf-8")
    blend = tmp_path / "bending.blend"
    cmd = [
        "blender",
        "--background",
        "--threads",
        "2",
        "--factory-startup",
        "--python-exit-code",
        "1",
    ]
    cmd += [
        "--python",
        str(SCRIPT),
        "--",
        str(payload_file),
        str(blend),
        "--case",
        "upright",
        "--fps",
        "24",
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True, timeout=100, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert blend.is_file()
    expr = (
        "import bpy; "
        "s=bpy.context.scene; o=bpy.data.objects['Specimen']; "
        "n=bpy.data.objects['Loading_Nose']; z=n.location.z; "
        "assert abs(o.data.shape_keys.key_blocks[1].value)<1e-6; "
        "s.frame_set(25); "
        "assert abs(o.data.shape_keys.key_blocks[1].value-0.5)<1e-6; "
        "v=next(x for x in o.active_material.node_tree.nodes if x.type=='VALUE'); "
        "assert abs(v.outputs[0].default_value-0.5)<1e-6; "
        "assert abs(z-n.location.z-0.00005)<1e-6; "
        "s.frame_set(s.frame_end); "
        "assert abs(o.data.shape_keys.key_blocks[1].value-1)<1e-6; "
        "assert abs(z-n.location.z-0.0001)<1e-6; "
        "assert 'axial_stress_ref_mpa' in o.data.attributes; "
        "assert 'layer_coordinate_ref' in o.data.attributes; "
        "assert bpy.data.images['Build layer lines: packed reference coordinates'].packed_file; "
        "switch=o.active_material.node_tree.nodes['Stress map switch']; "
        "assert switch.inputs[0].default_value==1; "
        "o['show_stress_map']=False; o.update_tag(); s.frame_set(s.frame_end); "
        "assert switch.inputs[0].default_value==0; "
        "assert abs(o.data.shape_keys.key_blocks[1].value-1)<1e-6; "
        "assert n.parent.name=='Nose_Anchor'; "
        "assert s['stress_limit_mpa']==16; "
        "assert all(x in bpy.data.objects for x in ('Left_Support_Anchor','Right_Support_Anchor'))"
    )
    reopened = subprocess.run(
        [
            "blender",
            "--background",
            str(blend),
            "--threads",
            "2",
            "--python-exit-code",
            "1",
            "--python-expr",
            expr,
        ],
        capture_output=True,
        text=True,
        timeout=100,
        check=False,
    )
    assert reopened.returncode == 0, reopened.stdout + reopened.stderr
