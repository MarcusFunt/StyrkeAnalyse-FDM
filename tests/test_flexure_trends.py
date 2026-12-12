import copy
import math

import pytest

from fdm_strength.flexure_trends import analyze_flexure_trends


def _case(*, origin="published"):
    request = {
        "schema_version": 1,
        "title": "Bending design fixture",
        "campaign_id": "campaign-1",
        "source_origin": origin,
        "material_form": "solid_fdm",
        "evidence_type": "raw_measurement",
        "outcome": "peak_force_n",
        "focal_factor": "depth_mm",
        "moderator_factor": "infill_percent",
        "effect_step": 1.0,
        "minimum_specimens": 12,
        "include_print_batch_fixed_effects": False,
    }
    rows = []
    for i, (x, z) in enumerate((x, z) for x in (3.0, 4.0, 5.0) for z in (20.0, 40.0, 60.0, 80.0)):
        p = {
            "campaign_id": "campaign-1",
            "source_origin": origin,
            "specimen_id": f"coupon-{i}",
            "specimen_record_id": f"specimen-evidence-{i}",
            "raw_run_id": f"acquisition-{i}",
            "print_run_id": "batch-1",
            "study_id": "study-1",
            "material_form": "solid_fdm",
            "material_name": "PLA grade X",
            "profile": "dense",
            "evidence_type": "raw_measurement",
            "geometry_basis": "measured",
            "width_mm": 10.0,
            "depth_mm": x,
            "infill_percent": z,
            "span_mm": 64.0,
            "rate_mm_min": 2.0,
            "protocol_id": "three-point-protocol",
            "protocol_version": "1",
            "window": {"stop_reason": "acquisition_ended" if origin == "published" else "break"},
            "machine": {
                "instrument_id": "machine-A",
                "fixture_id": "fixture-A",
                "displacement_method": "published_export" if origin == "published" else "direct",
                "displacement_reference": "crosshead" if origin == "published" else "midspan",
                # Synthetic test metadata: declared evidence is not a real calibration.
                "sampling_evidence_id": "synthetic-comparison",
                "peak_validation_sha256": "a" * 64,
                "peak_validation_reference_instrument": "synthetic-reference",
                "peak_validation_scope": "synthetic-fixture",
                "peak_validation_reviewer": "synthetic-reviewer",
                "peak_validation_trials": 2,
                "peak_validation_limit_n": 2.0,
                "peak_validation_max_error_n": 1.0,
            },
        }
        if origin == "published":
            p["published_source"] = {
                "record_id": f"original-acquisition-{i}",
                "dataset_uri": "https://doi.org/10.0000/example",
                "citation": "Study 10.0000/research",
            }
        rows.append(
            {
                "run_id": f"R{i}",
                "parameters": p,
                "result": {
                    "metrics": {
                        "peak_force_n": {
                            "value": math.exp(4.0 + 0.12 * x + 0.007 * z + 0.0015 * x * z),
                            "unit": "N",
                            "reason": None,
                        }
                    }
                },
                "raw_sha256": f"{i:064x}",
            }
        )
    return request, rows


def test_peak_trends_reject_old_results_without_structured_evidence():
    request, rows = _case(origin="laboratory")
    for row in rows:
        row["parameters"]["machine"].pop("peak_validation_sha256")
    with pytest.raises(ValueError, match="no eligible specimen"):
        _fit(request, rows)


def _fit(request, rows):
    return analyze_flexure_trends(request, {"schema_version": 1, "runs": rows})


def test_known_interaction_with_explicit_reference_and_interpolation():
    request, rows = _case()
    result = _fit(request, rows)
    assert result["specimen_count"] == 12
    assert result["reference_settings"]["specimen_count"] == 12
    assert result["reference_settings"]["covariates"] == {}
    assert len(result["observed_cells"]) == 12
    assert result["design_encoding"]["centers"]["depth_mm"] == pytest.approx(4.0)
    for item in result["conditional_effects"]:
        moderator = item["moderator_value"]
        assert item["percent_change"] == pytest.approx(100 * math.expm1(0.12 + 0.0015 * moderator))
        assert item["focal_start"] == 3.5
        assert item["focal_end"] == 4.5
        assert item["support_kind"] == "interpolated"
    assert {point["support_kind"] for point in result["prediction_grid"]} == {
        "interpolated",
        "observed",
    }


def test_forged_unique_display_ids_do_not_hide_same_raw_bytes():
    request, rows = _case()
    rows[1]["raw_sha256"] = rows[0]["raw_sha256"]
    with pytest.raises(ValueError, match="repeats raw trace hash"):
        _fit(request, rows)


def test_editing_trace_bytes_and_display_id_cannot_duplicate_native_acquisition():
    request, rows = _case()
    rows[1]["parameters"]["raw_run_id"] = rows[0]["parameters"]["raw_run_id"].upper()
    with pytest.raises(ValueError, match="repeats native test id"):
        _fit(request, rows)


def test_user_editable_source_alias_does_not_hide_duplicate_published_identity():
    request, rows = _case()
    rows[0]["parameters"]["source_record_id"] = "alias-one"
    rows[1]["parameters"]["source_record_id"] = "alias-two"
    rows[1]["parameters"]["published_source"]["record_id"] = rows[0]["parameters"][
        "published_source"
    ]["record_id"].upper()
    with pytest.raises(ValueError, match="repeats source_record_id"):
        _fit(request, rows)


def test_duplicate_stable_synthetic_id_is_rejected_but_fixture_can_reuse_bytes():
    request, rows = _case(origin="synthetic")
    for row in rows:
        row["raw_sha256"] = rows[0]["raw_sha256"]
    assert _fit(request, rows)["specimen_count"] == len(rows)
    rows[1]["parameters"]["specimen_record_id"] = rows[0]["parameters"]["specimen_record_id"]
    with pytest.raises(ValueError, match="repeats specimen_record_id"):
        _fit(request, rows)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("study_id", "unrelated study"),
        ("published_dataset_id", "https://doi.org/10.0000/other-data"),
        ("published_citation", "Different source 10.0000/other-paper"),
        ("material_name", "PETG"),
        ("protocol_version", "other"),
        ("fixture_id", "different jig"),
        ("span_mm", 80.0),
    ],
)
def test_one_campaign_cannot_pool_incompatible_specimens(field, value):
    request, rows = _case()
    params = rows[-1]["parameters"]
    if field == "published_dataset_id":
        params["published_source"]["dataset_uri"] = value
    elif field == "published_citation":
        params["published_source"]["citation"] = value
    elif field == "fixture_id":
        params["machine"][field] = value
    else:
        params[field] = value
    with pytest.raises(ValueError, match=field):
        _fit(request, rows)


def test_doi_aliases_are_allowed_and_unknown_material_is_not_a_comparability_claim():
    request, rows = _case()
    rows[-1]["parameters"]["published_source"]["dataset_uri"] = (
        "https://dx.doi.org/10.0000/example/"
    )
    rows[-1]["parameters"]["published_source"]["citation"] = (
        "Other citation style 10.0000/research."
    )
    assert _fit(request, rows)["specimen_count"] == len(rows)
    rows[0]["parameters"]["material_name"] = "unknown"
    with pytest.raises(ValueError, match="requires known material_name"):
        _fit(request, rows)


def test_no_support_outside_joint_reference_category():
    request, rows = _case()
    request["covariates"] = ["infill_pattern"]
    # Balanced joint strata, separated on the moderator; tie uses sorted labels.
    for r in rows:
        p = r["parameters"]
        p["infill_pattern"] = "a" if p["infill_percent"] <= 40 else "b"
    result = _fit(request, rows)
    assert result["reference_settings"]["covariates"] == {"infill_pattern": "a"}
    assert result["reference_settings"]["specimen_count"] == 6
    assert max(point["infill_percent"] for point in result["prediction_grid"]) == 40
    assert max(point["moderator_value"] for point in result["conditional_effects"]) == 40
    assert any(not item["in_reference_stratum"] for item in result["observed_cells"])


def test_numeric_adjustment_support_is_joint_not_two_dimensional():
    request, rows = _case()
    request["covariates"] = ["layer_height_mm"]
    for row in rows:
        p = row["parameters"]
        p["layer_height_mm"] = 0.2 if p["infill_percent"] <= 40 else 0.4
    result = _fit(request, rows)
    assert result["reference_settings"]["covariates"]["layer_height_mm"] == pytest.approx(0.3)
    # At z=20 only 0.2 was observed, at z=80 only 0.4. Neither endpoint
    # can support a fixed-layer-height prediction at 0.3.
    assert min(point["infill_percent"] for point in result["prediction_grid"]) > 20
    assert max(point["infill_percent"] for point in result["prediction_grid"]) < 80


def test_print_fixed_effects_never_borrow_support_from_other_batches():
    request, rows = _case()
    request["include_print_batch_fixed_effects"] = True
    for row in rows:
        p = row["parameters"]
        p["print_run_id"] = "batch-1" if p["infill_percent"] <= 40 else "batch-2"
    result = _fit(request, rows)
    assert result["fit"]["print_batch_fixed_effects"] is True
    assert result["reference_settings"]["print_batch_id"] == "batch-1"
    assert max(point["infill_percent"] for point in result["prediction_grid"]) == 40


def test_integer_moderator_never_draws_fractional_levels():
    request, rows = _case()
    request["moderator_factor"] = "wall_count"
    for row in rows:
        p = row["parameters"]
        p["wall_count"] = 1 if p["infill_percent"] <= 40 else 3
    result = _fit(request, rows)
    assert {point["moderator_value"] for point in result["conditional_effects"]} == {1, 3}


def test_geometry_normalized_response_exposes_fixed_force_arithmetic_baseline():
    request, rows = _case()
    request["outcome"] = "peak_nominal_stress_mpa"
    for row in rows:
        depth = row["parameters"]["depth_mm"]
        row["result"]["metrics"]["peak_nominal_stress_mpa"] = {
            "value": 1000 / depth**2,
            "unit": "MPa",
        }
    result = _fit(request, rows)
    assert result["mechanics_note"]["recommended_outcome"] == "peak_force_n"
    assert result["mechanics_note"]["selected_dependencies"] == ["depth_mm"]
    assert result["conditional_effects"][0]["mechanics_fixed_direct_change_percent"] == (
        pytest.approx(100 * ((4.5 / 3.5) ** -2 - 1))
    )


def test_declared_span_adjustment_does_not_fail_compatibility():
    request, rows = _case()
    request["covariates"] = ["span_mm"]
    variant = copy.deepcopy(rows)
    for row in variant:
        p = row["parameters"]
        p["span_mm"] = 64.0 if p["infill_percent"] <= 40 else 66.0
    assert _fit(request, variant)["specimen_count"] == len(rows)


def test_unknown_batch_never_claims_batch_uncertainty_or_fixed_effects():
    request, rows = _case()
    for i, row in enumerate(rows):
        row["parameters"]["print_run_id"] = f"batch-{i}" if i else "external-batch-unknown"
    request["include_print_batch_fixed_effects"] = True
    result = _fit(request, rows)
    assert result["fit"]["unknown_print_batch_specimen_count"] == 1
    assert not result["fit"]["print_batch_fixed_effects"]
    assert result["fit"]["uncertainty"].startswith("HC3")


def test_unmodeled_varying_covariates_are_reported_without_forcing_an_estimator():
    request, rows = _case()
    for i, row in enumerate(rows):
        p = row["parameters"]
        p["print_speed_mm_s"] = 20 if i in {0, 3} else 35
        p["conditioning_id"] = "dry" if i in {0, 2} else "baseline"
    result = _fit(request, rows)
    assert any("print_speed_mm_s varies but is not modeled" in w for w in result["warnings"])
    assert any("conditioning_id varies but is not modeled" in w for w in result["warnings"])
    request["covariates"] = ["print_speed_mm_s"]
    assert not any(
        "print_speed_mm_s varies but is not modeled" in w for w in _fit(request, rows)["warnings"]
    )


def test_observed_peaks_cannot_pool_truncated_and_broken_specimens():
    request, rows = _case(origin="laboratory")
    rows[0]["parameters"]["window"]["stop_reason"] = "force_limit"
    with pytest.raises(ValueError, match="different loading stop reasons"):
        _fit(request, rows)


def test_published_observed_peaks_keep_endpoint_traceability_and_caveat():
    request, rows = _case()
    result = _fit(request, rows)
    assert {row["loading_stop_reason"] for row in result["included_specimens"]} == {
        "acquisition_ended"
    }
    assert any("not qualified failure strength" in warning for warning in result["warnings"])
    assert any("may truncate" in warning for warning in result["warnings"])


def test_count_contrast_uses_nearest_supported_pair_and_observed_moderators():
    request, rows = _case()
    request["focal_factor"] = "wall_count"
    cells = [(1, 21), (1, 42), (2, 21), (2, 42), (3, 60), (4, 80), (5, 100)]
    for index, row in enumerate(rows):
        wall, infill = cells[index % len(cells)]
        row["parameters"].update(wall_count=wall, infill_percent=infill, depth_mm=4)
    result = _fit(request, rows)
    effects = result["conditional_effects"]
    assert {(item["focal_start"], item["focal_end"]) for item in effects} == {(1, 2)}
    assert {21, 42}.issubset({item["moderator_value"] for item in effects})
