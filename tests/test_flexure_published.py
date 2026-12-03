import copy
import csv
import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from fdm_strength.flexure import (
    CsvFormat,
    _parse_source,
    reduce_flexure,
    validate_flexure_parameters,
)
from fdm_strength.flexure_prediction import HoldoutPlan

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/flexure"


def published_fixture(golden):
    golden_source, base = golden
    records = list(csv.reader(io.StringIO(golden_source.decode())))
    lines = [
        "Prüfmaschine; Zwick/Roell Z250",
        "Prüfung; 3-Punkt-Biegung; Beispielkurve",
        "Zeit\tVerformung\tStandardkraft",
        "s\tmm\tN",
    ]
    lines.extend("\t".join((row[0], row[2], row[1])) for row in records[1:])
    source = ("\r\n".join(lines) + "\r\n").encode("cp1252")

    parameters = copy.deepcopy(base)
    parameters.update(
        source_origin="published",
        orientation="unknown",
        profile="unknown",
        geometry_basis="publication_reported",
        geometry_evidence_id="https://doi.org/10.3390/polym14091694#sec2",
        published_source={
            "citation": "Frohn-Sörensen et al. (2022), Polymers 14(9), 1694",
            "dataset_uri": "https://doi.org/10.7910/DVN/1ARRM2",
            "record_id": "3-Pt-Bending_PLA_02mm_(10).TXT",
            "license_status": "unverified",
        },
    )
    parameters["campaign_id"] = "PUB-DVN-1ARRM2"
    parameters["specimen_id"] = "PLA_0,2_III_1"
    parameters["raw_run_id"] = "DVN-1ARRM2-3-Pt-Bending_PLA_02mm_(10)"
    parameters["print_run_id"] = "PUBLISHED-BATCH-UNKNOWN"
    parameters["configuration_id"] = "PLA-0.2mm-3-walls"
    parameters["specimen_record_id"] = "paper-reported-bar-100x4x8mm"
    parameters["csv"].update(
        encoding="cp1252",
        delimiter="\t",
        header_line=3,
        unit_row=4,
        time_column="Zeit",
        time_unit="s",
        force_column="Standardkraft",
        force_unit="N",
        compression="positive",
        direct_column="Verformung",
        crosshead_column=None,
        displacement_unit="mm",
        downward="positive",
    )
    parameters["machine"].update(
        instrument_id="source-reported Zwick/Roell Z250",
        fixture_id="published three-point-bend fixture",
        displacement_method="published_export",
        displacement_reference="Published Verformung export; sensor reference unverified",
        endpoint_deflection_verified=True,
    )
    for key, value in parameters["window"].items():
        if key.endswith("_row") and value is not None:
            parameters["window"][key] = value + 3
    if parameters.get("peak_event"):
        parameters["peak_event"]["row"] += 3
    if parameters.get("break_event"):
        parameters["break_event"]["row"] += 3
    return source, parameters


@pytest.fixture
def golden():
    return (EXAMPLE / "golden.csv").read_bytes(), json.loads((EXAMPLE / "golden.json").read_text())


@pytest.fixture
def published(golden):
    return published_fixture(golden)


def test_published_export_skips_and_validates_declared_unit_row(golden, published):
    source, parameters = published
    settings = CsvFormat.model_validate(parameters["csv"])
    samples = _parse_source(source, settings)

    assert samples[0].row == 5
    assert samples[0].time_s == 0
    assert samples[0].force_n == 0
    assert samples[0].direct_mm == 0
    assert samples[-1].row == 12
    assert len(samples) == 8

    wrong_units = source.replace(b"s\tmm\tN", b"s\tcm\tN")
    with pytest.raises(ValueError, match="unit row"):
        _parse_source(wrong_units, settings)


def test_published_source_is_cited_and_never_qualified_as_project_strength(published):
    source, parameters = published
    result = reduce_flexure(source, parameters)

    assert result["metadata"]["source_origin"] == "published"
    assert (
        result["metadata"]["published_source"]["dataset_uri"]
        == "https://doi.org/10.7910/DVN/1ARRM2"
    )
    assert result["metadata"]["published_source"]["license_status"] == "unverified"
    assert result["trace"][0]["row"] == 5
    assert result["trace"][0]["deflection_mm"] == 0
    assert result["metrics"]["modulus_mpa"]["value"] == pytest.approx(3000)
    assert result["metrics"]["flexural_strength_mpa"]["value"] is None
    work = result["metrics"]["loading_net_work_j"]
    assert work["value"] is None
    assert work["reason"] == "loading_work_published_displacement_unverified"
    assert (
        result["metrics"]["flexural_strength_mpa"]["reason"]
        == "published_data_not_eligible_for_project_strength"
    )
    assert "published_reference_not_project_validation" in result["quality_flags"]
    assert "published_displacement_not_project_calibrated" in result["quality_flags"]
    assert "published_license_unverified" in result["quality_flags"]


def test_published_origin_requires_source_and_geometry_evidence(published):
    _, parameters = published
    missing_source = copy.deepcopy(parameters)
    del missing_source["published_source"]
    with pytest.raises(ValidationError, match="published source citation"):
        validate_flexure_parameters(missing_source)

    missing_geometry = copy.deepcopy(parameters)
    missing_geometry.pop("geometry_basis")
    with pytest.raises(ValidationError, match="geometry basis"):
        validate_flexure_parameters(missing_geometry)

    missing_geometry_record = copy.deepcopy(parameters)
    missing_geometry_record.pop("geometry_evidence_id")
    with pytest.raises(ValidationError, match="geometry evidence"):
        validate_flexure_parameters(missing_geometry_record)


def test_published_export_method_cannot_be_mislabeled_as_laboratory(golden, published):
    _, base = golden
    _, parameters = published
    mislabeled = copy.deepcopy(base)
    mislabeled["machine"]["displacement_method"] = "published_export"
    with pytest.raises(ValidationError, match="only valid for published"):
        validate_flexure_parameters(mislabeled)

    published_as_direct = copy.deepcopy(parameters)
    published_as_direct["machine"]["displacement_method"] = "direct"
    with pytest.raises(ValidationError, match="must use the published_export method"):
        validate_flexure_parameters(published_as_direct)


def test_published_records_cannot_enter_project_holdout():
    plan = {
        "schema_version": 1,
        "campaign_id": "PUB-DVN-1ARRM2",
        "source_origin": "published",
        "sparse_protocol_id": "published",
        "sparse_protocol_version": "1",
        "rate_mm_min": 2.0,
        "coupons": [],
        "force_levels_n": [1.0],
    }
    with pytest.raises(ValidationError):
        HoldoutPlan.model_validate(plan)


def test_published_exact_repeated_timestamp_rows_are_opt_in_and_preserved(published):
    source, parameters = published
    raw = source.splitlines(keepends=True)
    raw.insert(5, raw[4])
    source = b"".join(raw)
    parameters.pop("peak_event", None)
    parameters["window"]["loading_end_row"] += 1
    with pytest.raises(ValueError, match="timestamps must increase.*row 6"):
        reduce_flexure(source, parameters)

    parameters["csv"]["allow_exact_time_duplicates"] = True
    result = reduce_flexure(source, parameters)
    assert [point["row"] for point in result["trace"]] == list(range(5, 14))
    assert result["trace"][0]["time_s"] == result["trace"][1]["time_s"] == 0
    assert "published_exact_time_duplicates_preserved" in result["quality_flags"]
    assert result["metrics"]["peak_force_n"]["value"] == pytest.approx(120)
    assert result["metrics"]["flexural_strength_mpa"]["value"] is None

    raw[5] = b"0\t0\t1\r\n"  # Same timestamp, conflicting force.
    with pytest.raises(ValueError, match="timestamps must increase.*row 6"):
        reduce_flexure(b"".join(raw), parameters)

    raw[5] = b"-1\t0\t0\r\n"  # Backward time is still rejected.
    with pytest.raises(ValueError, match="timestamps must increase.*row 6"):
        reduce_flexure(b"".join(raw), parameters)


@pytest.mark.parametrize("origin", ["laboratory", "synthetic"])
def test_other_origins_cannot_opt_in_to_repeated_timestamp_rows(golden, origin):
    source, parameters = golden
    parameters["source_origin"] = origin
    parameters["csv"]["allow_exact_time_duplicates"] = True
    with pytest.raises(ValidationError, match="only be allowed for published"):
        reduce_flexure(source, parameters)
