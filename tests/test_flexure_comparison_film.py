"""Tests for physical comparison controls and the reusable film timeline."""

import runpy
from pathlib import Path

import pytest

FUNCTIONS = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts" / "render_flexure_comparison.py")
)


def test_control_modes_apply_the_same_deflection_or_the_same_force():
    fractions = FUNCTIONS["case_fractions"]
    forces = {"flat": 12.0, "upright": 6.0}
    assert fractions("equal-deflection", 0.75, forces) == {"flat": 0.75, "upright": 0.75}
    assert fractions("equal-force", 0.75, forces) == {"flat": 0.375, "upright": 0.75}
    for control in ("equal-deflection", "equal-force"):
        with pytest.raises(ValueError):
            fractions(control, 1.01, forces)


def test_film_timeline_starts_and_ends_unloaded_and_has_both_peak_holds():
    plan = FUNCTIONS["timeline"](("equal-deflection", "equal-force"), 24)
    assert 180 < len(plan) < 280
    for mode in ("equal-deflection", "equal-force"):
        samples = [x for x in plan if x["mode"] == mode]
        assert samples[0]["factor"] == samples[-1]["factor"] == 0
        assert samples[0]["phase"] == "READY"
        assert samples[-1]["phase"] == "UNLOADED"
        assert all(x["factor"] == 1 for x in samples if x["phase"] == "HOLD")
        assert any(0 < x["factor"] < 1 and x["phase"] == "UNLOADING" for x in samples)
        assert [x["factor"] for x in samples if x["phase"] == "LOADING"] == sorted(
            x["factor"] for x in samples if x["phase"] == "LOADING"
        )


def test_stress_range_contains_both_cases_without_clipping():
    limit = FUNCTIONS["legend_limit"]
    assert limit(7.78519) == 8
    assert limit(0.074) >= 0.074
    assert limit(0) == 1
