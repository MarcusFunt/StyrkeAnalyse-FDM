import hashlib
import json
from pathlib import Path

import pytest

from fdm_strength.flexure import reduce_flexure
from fdm_strength.flexure_bundle import create_bundle, replay_bundle

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/flexure"


@pytest.fixture
def golden():
    return (EXAMPLE / "golden.csv").read_bytes(), json.loads((EXAMPLE / "golden.json").read_text())


def values(result):
    return {key: metric["value"] for key, metric in result["metrics"].items()}


def test_golden_three_point_bend_and_signed_trace(golden):
    result = reduce_flexure(*golden)
    actual = values(result)
    assert result["metadata"]["source_origin"] == "synthetic"
    assert result["trace"][-1]["force_n"] == -900
    assert result["conventional_target_mm"] == 6
    assert result["metrics"]["peak_force_n"]["rows"] == [6]
    assert result["metrics"]["modulus_mpa"]["rows"] == [3, 5]
    assert actual["slope_n_per_mm"] == pytest.approx(29.296875, rel=1e-10)
    assert actual["modulus_mpa"] == pytest.approx(3000, rel=1e-10)
    assert actual["rigidity_n_mm2"] == pytest.approx(160000, rel=1e-10)
    assert actual["peak_force_n"] == 120
    assert actual["peak_moment_n_mm"] == 1920
    assert actual["peak_nominal_stress_mpa"] == actual["flexural_strength_mpa"] == 72
    assert actual["break_stress_mpa"] is actual["conventional_stress_mpa"] is None
    work = result["metrics"]["loading_net_work_j"]
    assert work["value"] == pytest.approx(0.26675)
    assert (work["unit"], work["rows"]) == ("J", [2, 8])


def test_early_stop_is_an_observed_peak_only(golden):
    source, params = golden
    params.pop("peak_event")
    params["window"]["loading_end_row"] = 6
    measured = values(reduce_flexure(source, params))
    assert measured["peak_force_n"] == 120
    assert measured["flexural_strength_mpa"] is None
    assert measured["break_force_n"] is None


@pytest.mark.parametrize("line_end", [b"\n", b"\r\n"])
def test_break_and_conventional_are_independent(golden, line_end):
    source, params = golden
    source = line_end.join(source.splitlines()) + line_end
    params.pop("peak_event")
    params["window"]["stop_reason"] = "break"
    params["break_event"] = {
        "event_id": "break",
        "row": 6,
        "mode": "fracture",
        "location": "midspan",
        "evidence_id": "photo-01",
    }
    assert values(reduce_flexure(source, params))["break_stress_mpa"] == 72
    params.pop("break_event")
    params["window"].update(loading_end_row=7, stop_reason="conventional_deflection")
    source = source.replace(b"4,120,3.8,3.8", b"4,80,5,5").replace(b"5,98,4,4", b"5,100,7,7")
    result = reduce_flexure(source, params)
    assert result["metrics"]["conventional_force_n"]["value"] == 90
    assert result["metrics"]["conventional_force_n"]["rows"] == [6, 7]
    assert values(result)["flexural_strength_mpa"] is None


def test_exact_threshold_on_descent_is_not_an_upward_crossing(golden):
    _, params = golden
    params.pop("peak_event")
    params["window"].update(loading_start_row=3, loading_end_row=5)
    source = b"time_s,force_N,midspan_mm,crosshead_mm\n0,0,0,0\n1,160,7,7\n2,150,6,6\n3,140,5,5\n"
    assert values(reduce_flexure(source, params))["conventional_force_n"] is None


def test_exact_falling_chord_hit_does_not_hide_later_upward_bracket(golden):
    _, params = golden
    params.pop("peak_event")
    params.update(span_mm=60, depth_mm=5)
    params["window"].update(loading_start_row=3, loading_end_row=8)
    source = (
        b"time_s,force_N,midspan_mm,crosshead_mm\n"
        b"0,0,0,0\n1,16,.08,.08\n2,12,.06,.06\n3,8,.04,.04\n"
        b"4,16,.08,.08\n5,30,.15,.15\n6,60,.30,.30\n"
    )
    result = reduce_flexure(source, params)
    assert result["metrics"]["modulus_mpa"]["value"] == pytest.approx(8640)
    assert result["metrics"]["modulus_mpa"]["rows"] == [5, 6, 8]


def test_falling_touch_at_chord_target_cannot_start_interpolation(golden):
    _, params = golden
    params.pop("peak_event")
    params.update(span_mm=60, depth_mm=5)
    params["window"].update(loading_start_row=3, loading_end_row=7)
    source = (
        b"time_s,force_N,midspan_mm,crosshead_mm\n"
        b"0,0,0,0\n1,16,.08,.08\n2,12,.06,.06\n3,30,.15,.15\n"
        b"4,60,.30,.30\n5,96,.48,.48\n"
    )
    assert values(reduce_flexure(source, params))["modulus_mpa"] is None


@pytest.mark.parametrize("method", ["direct", "corrected_crosshead"])
def test_chord_accuracy_budget_includes_exact_boundary(golden, method):
    _, params = golden
    params.pop("peak_event")
    params.update(span_mm=48, depth_mm=4)
    params["window"]["loading_end_row"] = 6
    params["machine"].update(
        displacement_method=method,
        displacement_change_accuracy_mm=0.00192,
    )
    if method == "corrected_crosshead":
        params["machine"].update(
            displacement_change_accuracy_mm=0.00096,
            compliance_mm_per_n=0.012,
            compliance_residual_mm=0.00096,
            compliance_calibration_id="synthetic-reference",
        )
    source = (
        b"time_s,force_N,midspan_mm,crosshead_mm\n"
        b"0,0,0,0\n1,6,.048,.12\n2,18,.144,.36\n3,30,.240,.60\n4,110,.88,2.2\n"
    )
    assert values(reduce_flexure(source, params))["modulus_mpa"] == pytest.approx(5400)
    params["machine"]["displacement_change_accuracy_mm"] += 0.000001
    assert reduce_flexure(source, params)["metrics"]["modulus_mpa"]["reason"] == (
        "installed_displacement_error_exceeds_chord_budget"
    )


def test_decimal_comma_native_preamble_and_signed_force_only(golden):
    _, params = golden
    params.pop("peak_event")
    params["machine"]["displacement_method"] = "force_only"
    params["csv"].update(
        header_line=2,
        delimiter=";",
        decimal=",",
        time_column="Zeit",
        force_column="Kraft",
        force_unit="kN",
        compression="negative",
        direct_column=None,
        crosshead_column=None,
    )
    params["window"].update(
        contact_row=3, origin_row=3, loading_start_row=3, loading_end_row=5, stop_reason="break"
    )
    params["break_event"] = {
        "event_id": "operator-evt-9",
        "row": 5,
        "mode": "separation",
        "location": "support",
        "evidence_id": "photo-2",
    }
    result = reduce_flexure(b"Preamble\r\nZeit;Kraft\r\n0;0,0\r\n1;-0,01\r\n2;-0,12\r\n", params)
    assert result["trace"][-1]["row"] == 5
    assert values(result)["break_stress_mpa"] == 72
    assert values(result)["modulus_mpa"] is None
    assert values(result)["conventional_stress_mpa"] is None


def test_crosshead_correction_and_missing_calibration(golden):
    source, params = golden
    lines = source.decode().splitlines()
    for i, line in enumerate(lines[1:], start=1):
        time, force, direct, _ = line.split(",")
        lines[i] = f"{time},{force},{direct},{float(direct) + 0.005 * float(force)}"
    corrected = ("\n".join(lines) + "\n").encode()
    params["machine"].update(
        displacement_method="corrected_crosshead",
        compliance_mm_per_n=0.005,
        compliance_calibration_id="synthetic-reference",
        compliance_residual_mm=0,
    )
    assert values(reduce_flexure(corrected, params))["modulus_mpa"] == pytest.approx(3000)
    params["machine"]["compliance_calibration_id"] = None
    result = reduce_flexure(corrected, params)
    assert result["metrics"]["modulus_mpa"]["reason"] == "missing_fixture_compliance_evidence"
    assert values(result)["peak_force_n"] == 120


def test_gaps_reversals_and_wrong_test_type(golden):
    source, params = golden
    changed = source.replace(b"0.256,0.256", b"0.070,0.070")
    result = reduce_flexure(changed, params)
    assert result["metrics"]["modulus_mpa"]["reason"] == "displacement_reversal_in_chord"
    changed = source.replace(b"2,7.5,", b"2,NaN,")
    result = reduce_flexure(changed, params)
    assert result["metrics"]["modulus_mpa"]["reason"] == "missing_or_interrupted_chord_samples"
    assert result["metrics"]["peak_force_n"]["reason"] == "observed_samples_only_incomplete_loading"
    with pytest.raises(ValueError, match="timestamps must increase"):
        reduce_flexure(source.replace(b"2,7.5,", b"1,7.5,"), params)
    with pytest.raises(ValueError, match="gauge_length_mm"):
        reduce_flexure(source, {**params, "gauge_length_mm": 64})


def test_immutable_bundle_replay_tampering_and_distinct_processing(golden, tmp_path):
    source, params = golden
    parameters = json.dumps(params).encode()
    bundle = create_bundle(source, parameters, tmp_path)
    assert create_bundle(source, parameters, tmp_path) == bundle
    assert (bundle / "source.csv").read_bytes() == source
    assert replay_bundle(bundle) == reduce_flexure(source, params)
    changed = {**params, "exclusion_reason": "fixture misalignment"}
    second = create_bundle(source, json.dumps(changed).encode(), tmp_path)
    assert second != bundle
    assert values(replay_bundle(second))["peak_force_n"] is None
    (bundle / "source.csv").write_bytes(source + b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        replay_bundle(bundle)


def test_bundle_rejects_different_original_sidecar_for_existing_processing_id(golden, tmp_path):
    source, params = golden
    exact = json.dumps(params).encode()
    reformatted = json.dumps(params, indent=2).encode()
    bundle = create_bundle(source, exact, tmp_path)
    with pytest.raises(ValueError, match="different original metadata bytes"):
        create_bundle(source, reformatted, tmp_path)
    assert (bundle / "parameters.json").read_bytes() == exact
    assert replay_bundle(bundle) == reduce_flexure(source, params)


def test_cli_preserves_exact_native_csv_and_original_parameters_bytes(golden, tmp_path):
    from typer.testing import CliRunner

    from fdm_strength.cli import app

    source, params = golden
    source_bytes = b"\r\n".join(source.splitlines()) + b"\r\n"
    parameter_bytes = json.dumps(params, indent=2).encode("utf-8") + b"\r\n"
    source_path = tmp_path / "machine-export.csv"
    parameter_path = tmp_path / "original-parameters.json"
    output_root = tmp_path / "bundles"
    source_path.write_bytes(source_bytes)
    parameter_path.write_bytes(parameter_bytes)

    response = CliRunner().invoke(
        app,
        ["flexure", str(source_path), str(parameter_path), str(output_root)],
    )

    assert response.exit_code == 0, response.output
    bundle = Path(response.stdout.strip())
    assert (bundle / "source.csv").read_bytes() == source_bytes
    assert (bundle / "parameters.json").read_bytes() == parameter_bytes
    assert replay_bundle(bundle) == reduce_flexure(source_bytes, params)


def test_observed_nominal_moment_at_brittle_break_with_calibration(golden):
    source, params = golden
    params.pop("peak_event")
    params["source_origin"] = "laboratory"
    params["machine"].update(
        displacement_method="force_only",
        force_calibration_id="fixture-id",
        force_min_n=1.0,
        force_max_n=200.0,
    )
    params["window"].update(stop_reason="break", loading_end_row=6)
    params["break_event"] = {
        "event_id": "fixture-break",
        "row": 6,
        "mode": "synthetic fixture",
        "location": "midspan",
        "evidence_id": "fixture-image",
    }
    assert values(reduce_flexure(source, params))["break_stress_mpa"] == 72
    params["machine"].pop("force_calibration_id")
    assert values(reduce_flexure(source, params))["break_stress_mpa"] is None


def test_chord_seating_plateau_insufficient_range_and_nonlinearity(golden):
    _, params = golden
    params.pop("peak_event")
    points = [
        (0, 0),
        (0.5, 0.01),
        (0.7, 0.008),
        (2.5, 0.08533333333333333),
        (7.49, 0.256),
        (7.5, 0.256),
        (12.5, 0.42666666666666665),
        (120, 3.8),
    ]

    def trace():
        return (
            "time_s,force_N,midspan_mm,crosshead_mm\n"
            + "".join(
                f"{time},{force},{deflection},{deflection}\n"
                for time, (force, deflection) in enumerate(points)
            )
        ).encode()

    params["window"]["loading_end_row"] = len(points) + 1
    result = reduce_flexure(trace(), params)
    assert values(result)["modulus_mpa"] == pytest.approx(3000)
    points[4] = (10.5, 0.256)
    assert reduce_flexure(trace(), params)["metrics"]["modulus_mpa"]["reason"] == (
        "chord_nonlinear_or_unstable"
    )
    params["window"]["loading_end_row"] = 7
    assert (
        reduce_flexure(trace(), params)["metrics"]["modulus_mpa"]["reason"] == "chord_not_covered"
    )


def test_recording_past_legacy_row_limit_preserves_late_peak(golden):
    _, params = golden
    params.pop("peak_event")
    params["machine"]["displacement_method"] = "force_only"
    params["window"]["loading_end_row"] = 100_002
    raw = b"time_s,force_N,midspan_mm,crosshead_mm\n" + b"".join(
        f"{index},{120 if index == 100_000 else 0},0,0\n".encode() for index in range(100_001)
    )
    result = reduce_flexure(raw, params)
    assert len(result["trace"]) == 100_001
    assert values(result)["peak_force_n"] == 120
    assert result["metrics"]["peak_force_n"]["rows"] == [100_002]


@pytest.mark.parametrize("break_row, eligible", [(3, False), (5, True)])
def test_modulus_uses_only_samples_through_documented_break(golden, break_row, eligible):
    source, params = golden
    params.pop("peak_event")
    params["window"]["stop_reason"] = "break"
    params["break_event"] = {
        "event_id": "break",
        "row": break_row,
        "mode": "fracture",
        "location": "midspan",
        "evidence_id": "photo",
    }
    result = reduce_flexure(source, params)
    assert result["trace"][-1]["force_n"] == -900
    assert result["metrics"]["peak_force_n"]["value"] == 120
    modulus = result["metrics"]["modulus_mpa"]
    if eligible:
        assert modulus["value"] == pytest.approx(3000)
        assert modulus["rows"] == [3, 5]
    else:
        assert modulus["value"] is None
        assert modulus["reason"] == "chord_not_covered"


def test_missing_peak_displacement_preserves_break_but_cannot_replace_peak(golden):
    source, params = golden
    params["window"]["stop_reason"] = "break"
    params["break_event"] = {
        "event_id": "break",
        "row": 7,
        "mode": "fracture",
        "location": "midspan",
        "evidence_id": "photo",
    }
    result = reduce_flexure(source.replace(b"4,120,3.8,3.8", b"4,120,,3.8"), params)
    assert values(result)["peak_force_n"] == 120
    assert values(result)["break_force_n"] == 98
    assert values(result)["flexural_strength_mpa"] is None
    assert result["metrics"]["flexural_strength_mpa"]["reason"] == (
        "incomplete_peak_force_or_deflection"
    )
    assert values(result)["modulus_mpa"] == pytest.approx(3000)


def test_lab_chord_checks_sampled_anchors_and_peak_capture(golden):
    source, params = golden
    params["source_origin"] = "laboratory"
    params["machine"].update(
        force_calibration_id="load-cell",
        force_min_n=2,
        force_max_n=200,
        displacement_calibration_id="gauge",
        displacement_change_accuracy_mm=0.001,
        endpoint_deflection_verified=True,
    )
    unverified = reduce_flexure(source, params)
    assert values(unverified)["modulus_mpa"] == pytest.approx(3000)
    assert values(unverified)["peak_force_n"] == 120
    assert unverified["metrics"]["flexural_strength_mpa"]["reason"] == "peak_capture_unverified"
    params["machine"]["sampling_evidence_id"] = "fixture-peak-capture"
    assert values(reduce_flexure(source, params))["flexural_strength_mpa"] == 72
    source = source.replace(
        b"1,2.5,0.08533333333333333,0.08533333333333333",
        b"1,1.25,0.04266666666666667,0.04266666666666667",
    )
    assert reduce_flexure(source, params)["metrics"]["modulus_mpa"]["reason"] == (
        "chord_force_outside_verified_range"
    )


def test_single_interpolation_interval_cannot_support_chord(golden):
    _, params = golden
    params.pop("peak_event")
    params["window"]["loading_end_row"] = 3
    source = b"time_s,force_N,midspan_mm,crosshead_mm\n0,0,0,0\n1,20,0.68267,0.68267\n"
    metric = reduce_flexure(source, params)["metrics"]["modulus_mpa"]
    assert metric["value"] is None
    assert metric["reason"] == "insufficient_independent_chord_samples"


@pytest.mark.parametrize("change", ["wrong_hash", "wrong_size", "missing_module", "missing_map"])
def test_bundle_replay_rejects_reducer_source_fingerprint_mismatch(golden, tmp_path, change):
    source, params = golden
    bundle = create_bundle(source, json.dumps(params).encode(), tmp_path)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    match change:
        case "wrong_hash":
            manifest["reducer_sources"]["flexure.py"]["sha256"] = "0" * 64
        case "wrong_size":
            manifest["reducer_sources"]["analytical.py"]["bytes"] += 1
        case "missing_module":
            del manifest["reducer_sources"]["analytical.py"]
        case "missing_map":
            del manifest["reducer_sources"]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="reducer source fingerprint mismatch"):
        replay_bundle(bundle)


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_bundle_replay_accepts_lf_and_crlf_checkout_fingerprints(golden, tmp_path, ending):
    source, params = golden
    bundle = create_bundle(source, json.dumps(params).encode(), tmp_path)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    source_dir = EXAMPLE.parents[1] / "src/fdm_strength"
    for filename in ("flexure.py", "analytical.py"):
        text = (source_dir / filename).read_bytes().replace(b"\r\n", b"\n")
        content = text.replace(b"\n", ending)
        manifest["reducer_sources"][filename] = {
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    assert replay_bundle(bundle) == reduce_flexure(source, params)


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


def test_loading_work_uses_signed_displacement_in_acquisition_order(golden):
    result = _reduce_synthetic_points(
        golden, [(0, 0, 0), (1, 10, 2), (2, 6, 1), (3, 6, 1)], loading_start_row=2
    )
    work = result["metrics"]["loading_net_work_j"]
    # +10 N·mm, -8 N·mm, 0 N·mm. Sorting or using absolute changes is wrong.
    assert work == {"value": pytest.approx(0.002), "rows": [2, 5], "unit": "J", "reason": None}


@pytest.mark.parametrize(
    ("points", "reason"),
    [
        ([(0, 0, 0)], "loading_work_insufficient_samples"),
        ([(0, 0, 0), (1, 10, None), (2, 15, 2)], "loading_work_missing_or_interrupted_samples"),
        ([(0, 0, 0), (1, None, 1), (2, 15, 2)], "loading_work_missing_or_interrupted_samples"),
        ([(0, 0, 0), (None, 10, 1), (2, 15, 2)], "loading_work_missing_or_interrupted_samples"),
        ([(0, 0, 0), (2, 10, 1)], "loading_work_missing_or_interrupted_samples"),
    ],
)
def test_incomplete_windows_do_not_bridge_missing_mechanical_work(golden, points, reason):
    work = _reduce_synthetic_points(golden, points, loading_start_row=2)["metrics"][
        "loading_net_work_j"
    ]
    assert work["value"] is None and work["reason"] == reason


def test_loading_work_requires_verified_laboratory_force_and_displacement(golden):
    source, params = golden
    params["source_origin"] = "laboratory"
    params["machine"].update(
        displacement_calibration_id="traceable displacement",
        force_calibration_id="traceable force",
        force_min_n=0.0,
        force_max_n=200.0,
    )
    work = reduce_flexure(source, params)["metrics"]["loading_net_work_j"]
    assert work["value"] is None and work["reason"] == "endpoint_deflection_unverified"

    params["machine"]["endpoint_deflection_verified"] = True
    work = reduce_flexure(source, params)["metrics"]["loading_net_work_j"]
    assert work["value"] == pytest.approx(0.26675)

    params["machine"]["force_max_n"] = 100.0
    work = reduce_flexure(source, params)["metrics"]["loading_net_work_j"]
    assert work["value"] is None and work["reason"] == "loading_work_force_outside_verified_range"

    params["machine"]["displacement_method"] = "force_only"
    work = reduce_flexure(source, params)["metrics"]["loading_net_work_j"]
    assert work["value"] is None and work["reason"] == "force_only"


def test_loading_work_uses_normalized_force_and_displacement_units(golden):
    _, params = golden
    params.pop("peak_event")
    params["window"]["loading_end_row"] = 4
    params["csv"].update(force_unit="kN", displacement_unit="um", downward="negative")
    source = (
        b"time_s,force_N,midspan_mm,crosshead_mm\n0,0,0,0\n1,.01,-2000,-2000\n2,.006,-1000,-1000\n"
    )
    work = reduce_flexure(source, params)["metrics"]["loading_net_work_j"]
    assert work["value"] == pytest.approx(0.002)


@pytest.mark.parametrize(
    "name,points,loading_start,reason",
    [
        (
            "first_selected_sample_above_limit_then_reload",
            [
                (0, 0, 0),
                (1, 70, 7),
                (2, 75, 1),
                (3, 90, 2),
                (4, 120, 3),
                (5, 98, 2.8),
                (6, 90, 2.5),
            ],
            3,
            "peak_outside_verified_deflection_limit",
        ),
        (
            "exceedance_before_selected_window",
            [
                (0, 0, 0),
                (1, 70, 7),
                (2, 75, 1),
                (3, 90, 2),
                (4, 120, 3),
                (5, 98, 2.8),
                (6, 90, 2.5),
            ],
            4,
            "peak_outside_verified_deflection_limit",
        ),
        (
            "exact_upward_hit_then_reload",
            [
                (0, 0, 0),
                (1, 70, 6),
                (2, 75, 1),
                (3, 90, 2),
                (4, 120, 3),
                (5, 98, 2.8),
                (6, 90, 2.5),
            ],
            3,
            "peak_outside_verified_deflection_limit",
        ),
        (
            "plateau_at_limit_then_reload",
            [
                (0, 0, 0),
                (1, 70, 6),
                (2, 75, 6),
                (3, 80, 1),
                (4, 90, 2),
                (5, 120, 3),
                (6, 98, 2.8),
                (7, 90, 2.5),
            ],
            3,
            "peak_outside_verified_deflection_limit",
        ),
        (
            "downward_exact_touch_after_exceedance",
            [
                (0, 0, 0),
                (1, 70, 7),
                (2, 75, 6),
                (3, 80, 1),
                (4, 90, 2),
                (5, 120, 3),
                (6, 98, 2.8),
                (7, 90, 2.5),
            ],
            3,
            "peak_outside_verified_deflection_limit",
        ),
        (
            "crossing_force_missing",
            [
                (0, 0, 0),
                (1, None, 7),
                (2, 75, 1),
                (3, 90, 2),
                (4, 120, 3),
                (5, 98, 2.8),
                (6, 90, 2.5),
            ],
            3,
            "missing_or_interrupted_conventional_samples",
        ),
        (
            "crossing_interval_exceeds_limit",
            [
                (0, 0, 0),
                (2, 70, 7),
                (3, 75, 1),
                (4, 90, 2),
                (5, 120, 3),
                (6, 98, 2.8),
                (7, 90, 2.5),
            ],
            3,
            "missing_or_interrupted_conventional_samples",
        ),
    ],
)
def test_strength_uses_complete_first_limit_history(golden, name, points, loading_start, reason):
    result = _reduce_synthetic_points(golden, points, loading_start_row=loading_start)
    assert result["reducer_version"] == "1.5.0"
    assert result["metrics"]["peak_force_n"]["value"] == 120
    assert result["metrics"]["peak_force_n"]["rows"][-1] == (
        2 + max(range(len(points)), key=lambda index: points[index][1] or -1)
    )
    assert result["metrics"]["peak_nominal_stress_mpa"]["value"] == 72
    strength = result["metrics"]["flexural_strength_mpa"]
    assert strength["value"] is None, name
    assert strength["reason"] == reason


def test_documented_peak_before_first_limit_crossing_remains_eligible(golden):
    points = [
        (0, 0, 0),
        (1, 60, 1),
        (2, 120, 2),
        (3, 100, 3),
        (4, 90, 4),
        (5, 80, 6),
    ]
    result = _reduce_synthetic_points(golden, points)
    assert result["metrics"]["flexural_strength_mpa"]["value"] == pytest.approx(72)
    assert result["metrics"]["flexural_strength_mpa"]["rows"] == [4]


def test_missing_force_below_limit_keeps_peak_incomplete_reason(golden):
    source, params = golden
    params["window"].update(stop_reason="break", loading_end_row=8)
    params["break_event"] = {
        "event_id": "missing-force-break",
        "row": 8,
        "mode": "synthetic break annotation",
        "location": "midspan",
        "evidence_id": "synthetic-trace",
    }
    source = source.replace(b"6,90,4.2,4.2", b"6,,4.2,4.2")
    result = reduce_flexure(source, params)
    assert result["metrics"]["break_force_n"]["reason"] == "break_row_has_no_valid_force"
    assert result["metrics"]["flexural_strength_mpa"]["value"] is None
    assert result["metrics"]["flexural_strength_mpa"]["reason"] == (
        "incomplete_peak_force_or_deflection"
    )


@pytest.mark.parametrize("filename", ["parameters.json", "result.json"])
def test_bundle_replay_rejects_tampered_parameters_or_result(golden, tmp_path, filename):
    source, params = golden
    bundle = create_bundle(source, json.dumps(params).encode(), tmp_path)
    path = bundle / filename
    path.write_bytes(path.read_bytes() + b" ")

    with pytest.raises(ValueError, match="SHA-256 or size mismatch"):
        replay_bundle(bundle)


def test_bundle_replay_rejects_corrupted_manifest(golden, tmp_path):
    source, params = golden
    bundle = create_bundle(source, json.dumps(params).encode(), tmp_path)
    (bundle / "manifest.json").write_bytes(b"{")

    with pytest.raises(json.JSONDecodeError):
        replay_bundle(bundle)


def test_bundle_replay_rejects_legacy_reducer_without_migration(golden, tmp_path):
    source, params = golden
    bundle = create_bundle(source, json.dumps(params).encode(), tmp_path)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    result_path = bundle / "result.json"
    result = json.loads(result_path.read_bytes())

    # Exercise the compatibility guard with a self-consistent test bundle.
    # This is not a historical 1.2.1 archive or evidence of pinned replay.
    result["reducer_version"] = "1.2.1"
    result_bytes = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    result_path.write_bytes(result_bytes)
    manifest["reducer_version"] = "1.2.1"
    manifest["files"]["result.json"] = {
        "sha256": hashlib.sha256(result_bytes).hexdigest(),
        "bytes": len(result_bytes),
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="bundle requires reducer 1.2.1"):
        replay_bundle(bundle)
