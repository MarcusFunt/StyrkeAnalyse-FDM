import json
from pathlib import Path

import pytest

from fdm_strength.flexure_bundle import create_bundle, replay_bundle
from fdm_strength.flexure_campaign import campaign_report, write_campaign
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
