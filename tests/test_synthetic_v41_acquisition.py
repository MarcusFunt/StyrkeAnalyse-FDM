"""Verification of optional synthetic V4.1 scenarios, not physical validation."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "synthetic_acquisition_v2_2"
sys.path.insert(0, str(SCRIPTS))
import generate_v41_acquisition as integrated


@pytest.mark.parametrize("orientation", ["flat", "upright"])
@pytest.mark.parametrize("mode", list(integrated.TAILS))
def test_scenario_mechanical_invariants_and_distinct_tails(orientation, mode):
    frame, meta = integrated.make_case(orientation, mode, 92000)
    assert np.allclose(frame["plant.leftTrue"] + frame["plant.rightTrue"], frame.trueTotal)
    assert frame.trueTotal.max() <= meta["cap_n"] + 1e-8
    assert (frame.trueTotal >= 0).all()
    assert meta["physical_validation"] is False
    assert meta["mode_probability_estimated"] is False
    event = meta["event_s"]
    end = event + meta["transferred_tail_duration_s"]
    tail = frame[(frame.time_s >= event) & (frame.time_s < end)]
    assert len(tail) > 0
    ratio = tail.trueTotal.min() / frame.trueTotal.max()
    if meta["scenario_interpretation"] == "load_limit_before_scenario":
        pytest.skip("This seeded specimen reaches the modeled limit first")
    if mode in ("abrupt_break", "plateau_then_break"):
        assert ratio < .1
    elif mode == "stopped_under_load":
        assert ratio > .95
    else:
        assert .1 < ratio < .9


def test_reproducible_truth_and_no_unwarranted_orientation_rule():
    a, meta = integrated.make_case("upright", "progressive_delamination", 92101)
    b, _ = integrated.make_case("upright", "progressive_delamination", 92101)
    pd.testing.assert_frame_equal(a, b)
    assert meta["requested_failure_scenario"] == "progressive_delamination"
    assert meta["reported_yield_mapping_assumed"] is True


def test_generated_capture_preserves_truth_and_provenance(tmp_path):
    out = tmp_path / "run"
    integrated.generate(out, ["flat"], ["abrupt_break"], [10], 92000)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    case = manifest["specimens"][0]
    truth = out / case["truth_file"]
    assert hashlib.sha256(truth.read_bytes()).hexdigest() == case["truth_sha256"]
    assert manifest["physical_validation"] is False
    assert manifest["scenario_probabilities_estimated"] is False
    assert "no independent validation" in manifest["curve_match_scope"]
    files = list((out / "captures").glob("*/*.json"))
    captures = [json.loads(p.read_text(encoding="utf-8")) for p in files
                if not p.name.endswith("suggested_import_metadata.json")]
    assert len(captures) == 1
    capture = captures[0]
    assert capture["data_origin"] == "SYNTHETIC_NOT_MEASURED"
    assert capture["force_peak_observability"]["peak_verified"] is False
    assert hashlib.sha256(capture["raw_jsonl"].encode()).hexdigest() == capture["raw_jsonl_sha256"]
    assert manifest["captures"][0]["truth_sha256"] == case["truth_sha256"]
    with pytest.raises(FileExistsError):
        integrated.generate(out, ["flat"], ["abrupt_break"], [10], 92000)
