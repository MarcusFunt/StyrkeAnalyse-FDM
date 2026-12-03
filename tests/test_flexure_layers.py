import runpy
from pathlib import Path

import pytest

F = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "flexure_layers.py"))


def test_nominal_layers_respect_build_axes():
    result = F["make_profiles"]({"length_mm": 4.0, "depth_mm": 1.0}, 0.2, {})
    assert result["cases"]["flat"]["axis"] == 2
    assert result["cases"]["upright"]["axis"] == 0
    assert result["cases"]["flat"]["planes_mm"] == pytest.approx([0.2, 0.4, 0.6, 0.8])
    assert len(result["cases"]["upright"]["planes_mm"]) == 19
    assert result["cases"]["flat"]["source"] == "illustrative"


def test_gcode_layer_planes_ignore_hops_and_record_hash(tmp_path):
    p = tmp_path / "bar.gcode"
    p.write_text(
        "G90\nM83\nG1 Z0.2\nG1 X5 E1\nG0 Z0.95\nG0 Z0.45\n"
        "G1 X10 E1\nG0 Z0.7\nG1 X15 E1\n"
        "G0 Z1.0\nG1 X20 E1\n"
    )
    result = F["make_profiles"]({"length_mm": 4, "depth_mm": 1}, 0.2, {"flat": p})
    profile = result["cases"]["flat"]
    assert profile["planes_mm"] == pytest.approx([0.2, 0.45, 0.7])
    assert profile["source"] == "gcode"
    assert len(profile["source_sha256"]) == 64
    with pytest.raises(ValueError, match="printed height"):
        F["make_profiles"]({"length_mm": 4, "depth_mm": 2}, 0.2, {"flat": p})
