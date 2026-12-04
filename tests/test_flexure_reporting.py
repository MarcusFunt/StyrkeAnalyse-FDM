import json
from pathlib import Path
from xml.etree import ElementTree

import pytest

from fdm_strength.flexure import reduce_flexure
from fdm_strength.flexure_bundle import create_bundle, replay_bundle
from fdm_strength.flexure_campaign import (
    _draw_trace,
    campaign_report,
    summarize_flexure,
    write_campaign,
)
from fdm_strength.flexure_prediction import (
    Section,
    beam_at,
    evaluate_holdout,
    fit_shell_core,
    freeze_holdout,
    shell_predictions,
    span_diagnostic,
)

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/flexure"
COMPARISONS = [
    {
        "campaign_id": "SYN-BEND",
        "flat_configuration_id": "SYN-DENSE-FLAT",
        "upright_configuration_id": "SYN-DENSE-UP",
        "evidence_id": "matched-fixture-and-recipe",
    }
]


@pytest.fixture
def setup_bundles(tmp_path):
    source = (EXAMPLE / "golden.csv").read_bytes()
    params = json.loads((EXAMPLE / "golden.json").read_bytes())
    original = create_bundle(source, json.dumps(params).encode(), tmp_path)
    return source, params, original


def test_campaign_links_figures_counts_and_uncertainty(setup_bundles, tmp_path):
    source, params, first = setup_bundles
    second = create_bundle(
        source.replace(b"4,120", b"4,110"),
        json.dumps(
            {
                **params,
                "specimen_id": "SYN-UP",
                "raw_run_id": "SYN-UP-RAW",
                "orientation": "upright",
                "configuration_id": "SYN-DENSE-UP",
            }
        ).encode(),
        tmp_path,
    )
    report, _ = campaign_report([first, second], {"depth_mm": 0.02}, COMPARISONS)
    contrast = next(row for row in report["contrasts"] if row["metric"] == "peak_force_n")
    assert contrast["upright_minus_flat"] == -10
    assert contrast["comparison_evidence_id"] == COMPARISONS[0]["evidence_id"]
    assert all(row["n_print_runs"] == 1 for row in report["groups"])
    test_row = next(row for row in report["groups"] if row["metric"] == "break_force_n")
    assert test_row["n_valid"] == 0 and test_row["sample_sd"] is None
    assert len(report["geometry_sensitivity"]) == 2
    output = tmp_path / "report"
    write_campaign([first, second], output, comparisons=COMPARISONS)
    assert len(list(output.glob("*.svg"))) == 2
    assert "trace_figure" in (output / "specimen-metrics.csv").read_text()
    portable = json.loads((output / "campaign.json").read_bytes())
    for processing_id, evidence in portable["specimen_evidence"].items():
        replayed = replay_bundle(output / evidence["bundle"])
        assert replayed["processing_id"] == processing_id
        assert replayed["metadata"] == evidence["metadata"]
        assert (
            "analytical.py"
            in json.loads((output / evidence["bundle"] / "manifest.json").read_bytes())[
                "reducer_sources"
            ]
        )
    assert campaign_report([first, second])[0]["contrasts"] == []
    with pytest.raises(ValueError, match="duplicate specimen_id"):
        campaign_report([first, first])


def test_campaign_svg_breaks_missing_values_long_gaps_and_keeps_acquisition_order(tmp_path):
    trace = [
        {"row": 2, "time_s": 0.0, "deflection_mm": 0.0, "force_n": 0.0},
        {"row": 3, "time_s": 1.0, "deflection_mm": 0.1, "force_n": 10.0},
        {"row": 4, "time_s": 2.0, "deflection_mm": 0.2, "force_n": 20.0},
        {"row": 5, "time_s": 10.0, "deflection_mm": 0.3, "force_n": 30.0},
        {"row": 6, "time_s": 11.0, "deflection_mm": 0.4, "force_n": None},
        {"row": 7, "time_s": 12.0, "deflection_mm": 0.5, "force_n": 40.0},
        {"row": 8, "time_s": 13.0, "deflection_mm": None, "force_n": 50.0},
        {"row": 9, "time_s": 14.0, "deflection_mm": 0.7, "force_n": 60.0},
        {"row": 10, "time_s": None, "deflection_mm": 0.65, "force_n": 65.0},
        {"row": 11, "time_s": 16.0, "deflection_mm": 0.8, "force_n": 70.0},
        {"row": 12, "time_s": 17.0, "deflection_mm": 0.7, "force_n": 60.0},
    ]
    output = tmp_path / "trace.svg"
    identity = {"specimen_id": "SYN-GAPS", "orientation": "flat", "source_origin": "synthetic"}
    result = {"trace": trace, "metrics": {}, "metadata": {"window": {"max_gap_s": 2.0}}}

    _draw_trace(output, identity, result)
    paths = ElementTree.parse(output).getroot().findall("{http://www.w3.org/2000/svg}path")
    trace_path = paths[1].attrib["d"]
    assert trace_path.count("M") == 5
    assert trace_path.endswith("L619.50,94.86")


def test_campaign_svg_shows_points_without_connecting_when_gap_limit_missing(tmp_path):
    trace = [
        {"row": 2, "time_s": 0.0, "deflection_mm": 0.0, "force_n": 0.0},
        {"row": 3, "time_s": 1.0, "deflection_mm": 0.1, "force_n": 10.0},
        {"row": 4, "time_s": 2.0, "deflection_mm": 0.2, "force_n": 20.0},
    ]
    output = tmp_path / "unknown-gap.svg"
    identity = {
        "specimen_id": "SYN-UNKNOWN-GAP",
        "orientation": "flat",
        "source_origin": "synthetic",
    }

    _draw_trace(output, identity, {"trace": trace, "metrics": {}, "metadata": {"window": {}}})
    root = ElementTree.parse(output).getroot()
    namespace = "{http://www.w3.org/2000/svg}"
    assert len(root.findall(f".//{namespace}circle")) == 3
    assert len(root.findall(f".//{namespace}path")) == 1
    assert (
        "No recorded sample-gap limit; points shown without connecting line" in output.read_text()
    )


def test_campaign_svg_keeps_gap_boundaries_when_downsampling(tmp_path):
    gap_index = 6001
    trace = [
        {
            "row": index + 2,
            "time_s": float(index + (10 if index >= gap_index else 0)),
            "deflection_mm": index / 1000,
            "force_n": float(index % 101),
        }
        for index in range(12_002)
    ]
    output = tmp_path / "dense-trace.svg"
    identity = {"specimen_id": "SYN-DENSE", "orientation": "flat", "source_origin": "synthetic"}
    result = {"trace": trace, "metrics": {}, "metadata": {"window": {"max_gap_s": 2.0}}}

    _draw_trace(output, identity, result)
    paths = ElementTree.parse(output).getroot().findall("{http://www.w3.org/2000/svg}path")
    trace_path = paths[1].attrib["d"]
    assert trace_path.count("M") == 2

    xmin, xmax = 0.0, 12.001

    def coords(index):
        x = 77 + 620 * (index / 1000 - xmin) / (xmax - xmin)
        y = 352 - 300 * ((index % 101) / 100)
        return f"{x:.2f},{y:.2f}"

    assert f"L{coords(gap_index - 1)}" in trace_path
    assert f"M{coords(gap_index)}" in trace_path


@pytest.mark.parametrize("change", [{"span_mm": 60}, {"fixture_id": "different-fixture"}])
def test_campaign_retains_groups_but_blocks_unmatched_setup(setup_bundles, tmp_path, change):
    source, params, first = setup_bundles
    params.update(
        specimen_id="SYN-UP",
        raw_run_id="SYN-UP-RAW",
        orientation="upright",
        configuration_id="SYN-DENSE-UP",
    )
    if "span_mm" in change:
        params.update(change)
    else:
        params["machine"].update(change)
    second = create_bundle(
        source.replace(b"4,120", b"4,110"), json.dumps(params).encode(), tmp_path
    )
    report, _ = campaign_report([first, second], comparisons=COMPARISONS)
    assert {group["orientation"] for group in report["groups"]} == {"flat", "upright"}
    assert report["contrasts"] == []
    assert report["unmatched_comparisons"] == [
        {**COMPARISONS[0], "reason": "missing_pair_or_different_measurement_setup"}
    ]


def test_holdout_predeclared_geometry_model_baselines_and_error(setup_bundles, tmp_path):
    source, params, dense = setup_bundles
    plan = json.loads((EXAMPLE / "holdout.json").read_bytes())
    frozen = freeze_holdout(plan, [dense])
    expected = frozen["frozen_sha256"]
    holdout = create_bundle(
        source.replace(b"4,120", b"4,100"),
        json.dumps(
            {
                **params,
                "raw_run_id": "SYN-H01",
                "specimen_id": "SYN-HOLDOUT-01",
                "print_run_id": "SYN-BATCH-HOLDOUT",
                "configuration_id": "SYN-SPARSE-FLAT",
                "profile": "sparse",
                "protocol_id": "sop-flexure-sparse",
            }
        ).encode(),
        tmp_path,
    )
    output = evaluate_holdout(frozen, expected, [holdout])
    outcome = output["outcomes"][0]
    assert outcome["measured_n_mm2"] == pytest.approx(160000)
    shell = outcome["models"]["shell_core_n_mm2"]
    assert shell["signed_error_percent"] == pytest.approx(-12.7008)
    assert shell["absolute_error_percent"] == pytest.approx(12.7008)
    assert shell["elastic_curve"][1]["measured_mm"] == pytest.approx(8 / 29.296875)
    assert outcome["models"]["dense_outline_n_mm2"]["signed_error_percent"] == pytest.approx(0)
    with pytest.raises(ValueError, match="recorded freeze"):
        evaluate_holdout({**frozen, "score": "changed"}, expected, [holdout])
    with pytest.raises(ValueError, match="independently acquired"):
        evaluate_holdout(frozen, expected, [dense])
    incompatible = json.loads((holdout / "parameters.json").read_bytes())
    incompatible["machine"]["displacement_reference"] = "measured by actuator"
    different = create_bundle(
        (holdout / "source.csv").read_bytes(), json.dumps(incompatible).encode(), tmp_path
    )
    with pytest.raises(ValueError, match="frozen measurement setup"):
        evaluate_holdout(frozen, expected, [different])
    plan["coupons"][0]["span_mm"] = 60
    with pytest.raises(ValueError, match="support span"):
        freeze_holdout(plan, [dense])


def test_ideal_beam_statics_and_shell_limiting_cases():
    left, mid, right = [beam_at(120, 64, 160000, x) for x in (0, 32, 64)]
    assert left["reaction_left_n"] == right["reaction_right_n"] == 60
    assert left["deflection_mm"] == right["deflection_mm"] == 0
    assert left["moment_n_mm"] == right["moment_n_mm"] == 0
    assert mid["shear_left_n"] - mid["shear_right_n"] == 120
    assert mid["moment_n_mm"] == 1920
    assert beam_at(120, 64, 160000, 31.999999)["moment_n_mm"] == pytest.approx(1920, abs=1e-4)
    assert mid["deflection_mm"] == pytest.approx(4.096)
    base = dict(
        width_mm=10,
        depth_mm=4,
        core_width_mm=8.4,
        core_depth_mm=2.4,
        section_evidence_id="synthetic",
    )
    dense = Section(**base, infill_fraction=1)
    sparse = Section(**base, infill_fraction=0)
    no_core = Section(**{**base, "core_width_mm": 0}, infill_fraction=0)
    assert shell_predictions(dense, 3000, 3000)["shell_core_n_mm2"] == pytest.approx(160000)
    assert shell_predictions(no_core, 3000, 3000)["shell_core_n_mm2"] == pytest.approx(160000)
    shell = shell_predictions(sparse, 3000, 3000)["shell_core_n_mm2"]
    assert shell < 160000
    assert fit_shell_core([(dense, 160000), (dense, 161000)])["rank"] == 1
    fit = fit_shell_core([(dense, 160000), (sparse, shell)])
    assert fit["rank"] == 2
    assert fit["e_shell_mpa"] == pytest.approx(3000)
    assert fit["k_core_mpa"] == pytest.approx(3000)


def test_three_spans_check_residuals():
    slopes = [(span, 1 / (span**3 / (48 * 160000) + span / (4 * 10000))) for span in (50, 64, 80)]
    check = span_diagnostic(slopes)
    assert check["rank"] == 2
    assert check["inverse_rigidity"] == pytest.approx(1 / 160000)
    assert check["inverse_shear_rigidity"] == pytest.approx(1 / 10000)
    assert max(map(abs, check["residuals_mm_per_n"])) < 1e-9
    with pytest.raises(ValueError, match="three distinct"):
        span_diagnostic(slopes[:2])


def _candidate_campaign_bundle(
    tmp_path,
    base_params,
    source,
    *,
    specimen_id,
    raw_run_id,
    print_run_id,
    orientation="flat",
    configuration_id="SYN-DENSE-FLAT",
    loading_start_row=None,
):
    metadata = json.loads(json.dumps(base_params))
    metadata.update(
        specimen_id=specimen_id,
        raw_run_id=raw_run_id,
        print_run_id=print_run_id,
        orientation=orientation,
        configuration_id=configuration_id,
    )
    if loading_start_row is not None:
        metadata["window"].update(
            contact_row=2,
            origin_row=2,
            loading_start_row=loading_start_row,
            loading_end_row=8,
        )
    return create_bundle(source, json.dumps(metadata).encode(), tmp_path)


def test_campaign_statistics_exclude_unqualified_strength_but_keep_observed_metrics(
    setup_bundles, tmp_path
):
    source, base_params, _ = setup_bundles
    later_peak = (
        b"time_s,force_N,midspan_mm,crosshead_mm\n"
        b"0,0,0,0\n"
        b"1,70,7,7\n"
        b"2,75,1,1\n"
        b"3,90,2,2\n"
        b"4,120,3,3\n"
        b"5,98,2.8,2.8\n"
        b"6,90,2.5,2.5\n"
    )
    flat_120 = _candidate_campaign_bundle(
        tmp_path,
        base_params,
        source,
        specimen_id="SYN-FLAT-120",
        raw_run_id="SYN-RAW-FLAT-120",
        print_run_id="SYN-BATCH-FLAT-120",
    )
    flat_110 = _candidate_campaign_bundle(
        tmp_path,
        base_params,
        source.replace(b"4,120", b"4,110"),
        specimen_id="SYN-FLAT-110",
        raw_run_id="SYN-RAW-FLAT-110",
        print_run_id="SYN-BATCH-FLAT-110",
    )
    flat_unqualified = _candidate_campaign_bundle(
        tmp_path,
        base_params,
        later_peak,
        specimen_id="SYN-FLAT-UNQUALIFIED",
        raw_run_id="SYN-RAW-FLAT-UNQUALIFIED",
        print_run_id="SYN-BATCH-FLAT-UNQUALIFIED",
        loading_start_row=3,
    )
    upright_69 = _candidate_campaign_bundle(
        tmp_path,
        base_params,
        source.replace(b"4,120", b"4,115"),
        specimen_id="SYN-UPRIGHT-69",
        raw_run_id="SYN-RAW-UPRIGHT-69",
        print_run_id="SYN-BATCH-UPRIGHT-69",
        orientation="upright",
        configuration_id="SYN-DENSE-UP",
    )

    report, _ = campaign_report(
        [flat_120, flat_110, flat_unqualified, upright_69],
        comparisons=COMPARISONS,
    )
    flat_strength = next(
        group
        for group in report["groups"]
        if group["orientation"] == "flat" and group["metric"] == "flexural_strength_mpa"
    )
    assert flat_strength["n_specimens"] == 3
    assert flat_strength["n_valid"] == 2
    assert flat_strength["n_print_runs"] == 3
    assert flat_strength["n_valid_print_runs"] == 2
    assert flat_strength["mean"] == pytest.approx(69)
    assert flat_strength["sample_sd"] == pytest.approx(4.242640687)
    flat_peak = next(
        group
        for group in report["groups"]
        if group["orientation"] == "flat" and group["metric"] == "peak_force_n"
    )
    assert flat_peak["n_valid"] == 3
    assert flat_peak["mean"] == pytest.approx(350 / 3)
    flat_observed_stress = next(
        group
        for group in report["groups"]
        if group["orientation"] == "flat" and group["metric"] == "peak_nominal_stress_mpa"
    )
    assert flat_observed_stress["n_valid"] == 3
    assert flat_observed_stress["mean"] == pytest.approx(70)
    strength_contrast = next(
        row for row in report["contrasts"] if row["metric"] == "flexural_strength_mpa"
    )
    assert strength_contrast["upright_minus_flat"] == pytest.approx(0)


def test_campaign_blocks_strength_contrast_when_one_orientation_is_unqualified(
    setup_bundles, tmp_path
):
    source, base_params, flat = setup_bundles
    later_peak = (
        b"time_s,force_N,midspan_mm,crosshead_mm\n"
        b"0,0,0,0\n"
        b"1,70,7,7\n"
        b"2,75,1,1\n"
        b"3,90,2,2\n"
        b"4,120,3,3\n"
        b"5,98,2.8,2.8\n"
        b"6,90,2.5,2.5\n"
    )
    upright = _candidate_campaign_bundle(
        tmp_path,
        base_params,
        later_peak,
        specimen_id="SYN-UPRIGHT-UNQUALIFIED",
        raw_run_id="SYN-RAW-UPRIGHT-UNQUALIFIED",
        print_run_id="SYN-BATCH-UPRIGHT-UNQUALIFIED",
        orientation="upright",
        configuration_id="SYN-DENSE-UP",
        loading_start_row=3,
    )
    report, _ = campaign_report([flat, upright], comparisons=COMPARISONS)
    upright_strength = next(
        group
        for group in report["groups"]
        if group["orientation"] == "upright" and group["metric"] == "flexural_strength_mpa"
    )
    assert upright_strength["n_valid"] == 0
    assert not any(row["metric"] == "flexural_strength_mpa" for row in report["contrasts"])
    assert any(row["metric"] == "peak_force_n" for row in report["contrasts"])


def test_campaign_does_not_pool_different_reducer_versions(setup_bundles):
    source, parameters, _ = setup_bundles
    flat = reduce_flexure(source, parameters)
    up = reduce_flexure(
        source.replace(b"4,120", b"4,110"),
        {
            **parameters,
            "specimen_id": "SYN-UP",
            "raw_run_id": "SYN-UP-RAW",
            "orientation": "upright",
            "configuration_id": "SYN-DENSE-UP",
        },
    )
    up["reducer_version"] = "previous reducer"
    result = summarize_flexure([flat, up], COMPARISONS)
    assert not result["contrasts"]
    assert result["unmatched_comparisons"]
    assert {g["reducer_version"] for g in result["groups"]} == {
        flat["reducer_version"],
        up["reducer_version"],
    }
    up["reducer_version"] = flat["reducer_version"]
    flat["metadata"]["source_origin"] = up["metadata"]["source_origin"] = "published"
    reference = summarize_flexure([flat, up], COMPARISONS)
    assert reference["groups"]  # Reference summaries remain available offline.
    assert not reference["contrasts"]
