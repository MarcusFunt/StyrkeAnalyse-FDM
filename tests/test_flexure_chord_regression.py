import json
from pathlib import Path

import pytest

from fdm_strength.flexure import reduce_flexure

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/flexure"


@pytest.fixture
def golden():
    return (EXAMPLE / "golden.csv").read_bytes(), json.loads((EXAMPLE / "golden.json").read_text())


def _reduce_synthetic_points(golden, points, *, loading_start_row=3, peak_event=True):
    _, original_params = golden
    params = json.loads(json.dumps(original_params))
    params.update(span_mm=64, depth_mm=4)
    params["window"].update(
        contact_row=2,
        origin_row=2,
        loading_start_row=loading_start_row,
        loading_end_row=1 + len(points),
        max_gap_s=1.01,
    )
    if peak_event:
        peak_index = max(
            (index for index, (_, force, _) in enumerate(points) if force is not None),
            key=lambda index: points[index][1],
        )
        params["peak_event"] = {
            "event_id": "synthetic-peak",
            "row": 2 + peak_index,
            "mode": "synthetic force decline",
            "location": "midspan",
            "evidence_id": "synthetic-trace",
        }
    else:
        params.pop("peak_event", None)
    lines = ["time_s,force_N,midspan_mm,crosshead_mm"]
    for time, force, deflection in points:
        values = [time, force, deflection, deflection]
        lines.append(",".join("" if value is None else str(value) for value in values))
    return reduce_flexure(("\n".join(lines) + "\n").encode(), params)


@pytest.mark.parametrize(
    "name,points,expected_reason",
    [
        (
            "missing_predecessor_force",
            [
                (0, 0, 0),
                (1, None, 0.04),
                (3, 40, 0.08533333333333333),
                (4, 45, 0.256),
                (5, 50, 0.4266666666666667),
            ],
            "missing_or_interrupted_chord_samples",
        ),
        (
            "missing_predecessor_time",
            [
                (0, 0, 0),
                (None, 30, 0.04),
                (2, 40, 0.08533333333333333),
                (3, 45, 0.256),
                (4, 50, 0.4266666666666667),
            ],
            "missing_or_interrupted_chord_samples",
        ),
        (
            "missing_predecessor_displacement",
            [
                (0, 0, 0),
                (1, 30, None),
                (2, 40, 0.08533333333333333),
                (3, 45, 0.256),
                (4, 50, 0.4266666666666667),
            ],
            "missing_or_interrupted_chord_samples",
        ),
        (
            "long_preceding_interval",
            [
                (0, 0, 0),
                (1, 30, 0.04),
                (3, 40, 0.08533333333333333),
                (4, 45, 0.256),
                (5, 50, 0.4266666666666667),
            ],
            "missing_or_interrupted_chord_samples",
        ),
        (
            "gap_after_lower_crossing",
            [(0, 0, 0), (1, 30, 0.08533333333333333), (2, 35, 0.256), (5, 40, 0.4266666666666667)],
            "missing_or_interrupted_chord_samples",
        ),
    ],
)
def test_chord_requires_complete_crossing_support(golden, name, points, expected_reason):
    result = _reduce_synthetic_points(golden, points, loading_start_row=2, peak_event=False)
    metric = result["metrics"]["modulus_mpa"]
    assert metric["value"] is None, name
    assert metric["reason"] == expected_reason


def test_exact_chord_crossing_checks_predecessor_force_range(golden):
    points = [
        (0, 0, 0),
        (1, 30, 0.04),
        (2, 10, 0.08533333333333333),
        (3, 45, 0.256),
        (4, 50, 0.4266666666666667),
    ]
    result = _reduce_synthetic_points(golden, points, loading_start_row=2, peak_event=False)
    params = json.loads(json.dumps(result["metadata"]))
    params["machine"].update(force_min_n=20, force_max_n=200)
    source = (
        "time_s,force_N,midspan_mm,crosshead_mm\n"
        + "".join(
            ",".join(
                "" if value is None else str(value)
                for value in (time, force, d, d)
            )
            + "\n"
            for time, force, d in points
        )
    ).encode()
    metric = reduce_flexure(source, params)["metrics"]["modulus_mpa"]
    assert metric["value"] is None
    assert metric["reason"] == "chord_force_outside_verified_range"


def test_reversal_inside_chord_support_withholds_modulus(golden):
    points = [
        (0, 0, 0),
        (1, 30, 0.1),
        (2, 35, 0.08533333333333333),
        (3, 40, 0.256),
        (4, 50, 0.4266666666666667),
    ]
    result = _reduce_synthetic_points(golden, points, loading_start_row=2, peak_event=False)
    assert result["metrics"]["modulus_mpa"]["value"] is None
    assert result["metrics"]["modulus_mpa"]["reason"] == "displacement_reversal_in_chord"


def test_clean_exact_crossings_keep_golden_chord_and_ignore_later_unload(golden):
    result = _reduce_synthetic_points(
        golden,
        [
            (0, 0, 0),
            (1, 30, 0.08533333333333333),
            (2, 35, 0.256),
            (3, 40, 0.4266666666666667),
            (4, -10, 0.2),
        ],
        loading_start_row=2,
        peak_event=False,
    )
    assert result["metrics"]["modulus_mpa"]["value"] == pytest.approx(3000)
    assert result["metrics"]["modulus_mpa"]["rows"] == [3, 5]
