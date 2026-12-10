"""Dataset-agnostic, specimen-level first-order flexure response-surface analysis."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any
from urllib.parse import unquote, urlsplit, urlunsplit

import numpy as np
from pydantic import ValidationError
from scipy.optimize import linprog
from scipy.stats import t as student_t

from fdm_strength.flexure import PEAK_DEPENDENT_METRICS, peak_capture_assessment
from fdm_strength.flexure_trend_models import (
    CATEGORICAL_FACTORS,
    COUNT_FACTORS,
    NUMERIC_FACTORS,
    OUTCOME_UNITS,
    TrendRequest,
)


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _canonical_row(run_id: str, entry: dict[str, Any], outcome: str) -> dict[str, Any]:
    parameters = entry.get("parameters")
    result = entry.get("result")
    if not isinstance(parameters, dict) or not isinstance(result, dict):
        raise ValueError(f"upstream run {run_id} has invalid flexure data")
    metrics = result.get("metrics")
    metric = metrics.get(outcome) if isinstance(metrics, dict) else None
    if not isinstance(metric, dict):
        raise ValueError(f"upstream run {run_id} has no {outcome} metric")
    source_origin = parameters.get("source_origin", "unknown")
    published_source = parameters.get("published_source")
    if not isinstance(published_source, dict):
        published_source = {}
    machine = parameters.get("machine")
    if not isinstance(machine, dict):
        machine = {}
    window = parameters.get("window")
    if not isinstance(window, dict):
        window = {}
    reason = metric.get("reason")
    if outcome in PEAK_DEPENDENT_METRICS and peak_capture_assessment(parameters) == "unverified":
        reason = reason or "peak_capture_unverified"
    return {
        "run_id": run_id,
        "campaign_id": parameters.get("campaign_id"),
        "study_id": parameters.get("study_id")
        or published_source.get("dataset_uri")
        or parameters.get("campaign_id"),
        "published_dataset_id": published_source.get("dataset_uri"),
        "published_citation": published_source.get("citation"),
        "group_id": parameters.get("group_id") or parameters.get("configuration_id"),
        "configuration_id": parameters.get("configuration_id"),
        "specimen_id": parameters.get("specimen_id"),
        "specimen_record_id": parameters.get("specimen_record_id"),
        "raw_run_id": parameters.get("raw_run_id"),
        "print_run_id": parameters.get("print_run_id"),
        "source_origin": source_origin,
        "evidence_type": parameters.get("evidence_type", "unknown"),
        "material_form": parameters.get("material_form", "unknown"),
        "geometry_basis": parameters.get("geometry_basis"),
        "geometry_evidence_id": parameters.get("geometry_evidence_id"),
        "width_mm": parameters.get("width_mm"),
        "depth_mm": parameters.get("depth_mm"),
        "span_mm": parameters.get("span_mm"),
        "rate_mm_min": parameters.get("rate_mm_min"),
        "protocol_id": parameters.get("protocol_id"),
        "protocol_version": parameters.get("protocol_version"),
        "instrument_id": machine.get("instrument_id"),
        "fixture_id": machine.get("fixture_id"),
        "displacement_method": machine.get("displacement_method"),
        "displacement_reference": machine.get("displacement_reference"),
        "loading_stop_reason": window.get("stop_reason"),
        "orientation": parameters.get("orientation"),
        "profile": parameters.get("profile"),
        "material_name": parameters.get("material_name"),
        "material_batch_id": parameters.get("material_batch_id"),
        "nozzle_diameter_mm": parameters.get("nozzle_diameter_mm"),
        "layer_height_mm": parameters.get("layer_height_mm"),
        "infill_percent": parameters.get("infill_percent"),
        "infill_pattern": parameters.get("infill_pattern"),
        "wall_count": parameters.get("wall_count"),
        "top_layers": parameters.get("top_layers"),
        "bottom_layers": parameters.get("bottom_layers"),
        "nozzle_temperature_c": parameters.get("nozzle_temperature_c"),
        "bed_temperature_c": parameters.get("bed_temperature_c"),
        "print_speed_mm_s": parameters.get("print_speed_mm_s"),
        "conditioning_id": parameters.get("conditioning_id"),
        "conditioning_temperature_c": parameters.get("conditioning_temperature_c"),
        "conditioning_relative_humidity_pct": parameters.get("conditioning_relative_humidity_pct"),
        "conditioning_duration_hours": parameters.get("conditioning_duration_hours"),
        "source_location": parameters.get("source_location")
        or parameters.get("_source_filename")
        or published_source.get("dataset_uri")
        or published_source.get("citation"),
        "source_record_id": parameters.get("source_record_id") or published_source.get("record_id"),
        "declared_source_record_id": parameters.get("source_record_id"),
        "published_record_id": published_source.get("record_id"),
        "raw_sha256": entry.get("raw_sha256"),
        "result_artifact_sha256": entry.get("result_artifact_sha256"),
        "processing_id": result.get("processing_id"),
        "quality_flags": result.get("quality_flags", []),
        "outcome": outcome,
        "value": _finite_number(metric.get("value")),
        "unit": metric.get("unit"),
        "eligible": metric.get("value") is not None and reason is None,
        "exclusion_reason": reason,
    }


def _design_matrix(
    rows: list[dict[str, Any]],
    request: TrendRequest,
    *,
    centers: dict[str, float] | None = None,
    scales: dict[str, float] | None = None,
    categories: dict[str, list[str]] | None = None,
    batch_levels: list[str] | None = None,
) -> tuple[np.ndarray, list[str], dict[str, Any]]:
    centers = {} if centers is None else centers
    scales = {} if scales is None else scales
    categories = {} if categories is None else categories
    batch_levels = [] if batch_levels is None else batch_levels
    numeric = [request.focal_factor, request.moderator_factor] + [
        item for item in request.covariates if item in NUMERIC_FACTORS
    ]
    categorical = [item for item in request.covariates if item in CATEGORICAL_FACTORS]
    if request.include_print_batch_fixed_effects and len(batch_levels) > 1:
        categorical.append("print_run_id")
        categories["print_run_id"] = batch_levels
    for name in numeric:
        values = np.asarray([float(row[name]) for row in rows], dtype=float)
        centers.setdefault(name, float(values.mean()))
        scales.setdefault(name, float(values.std(ddof=0)))
        if not math.isfinite(scales[name]) or scales[name] <= 0:
            raise ValueError(f"factor {name} has no measurable variation")
    for name in categorical:
        if name not in categories:
            categories[name] = sorted({str(row[name]) for row in rows})
    columns: list[np.ndarray] = [np.ones(len(rows), dtype=float)]
    names = ["Intercept"]
    z_scores: dict[str, np.ndarray] = {}
    for name in numeric:
        z = (np.asarray([float(row[name]) for row in rows]) - centers[name]) / scales[name]
        z_scores[name] = z
        columns.append(z)
        names.append(f"{name} [standardized]")
    focal_z = z_scores[request.focal_factor]
    moderator_z = z_scores[request.moderator_factor]
    columns.append(focal_z * moderator_z)
    names.append(f"{request.focal_factor} × {request.moderator_factor}")
    for name in categorical:
        levels = categories[name]
        for level in levels[1:]:
            columns.append(np.asarray([float(str(row[name]) == level) for row in rows]))
            names.append(f"{name} = {level}")
    matrix = np.column_stack(columns)
    return matrix, names, {"centers": centers, "scales": scales, "categories": categories}


def _identity_text(value: Any) -> str:
    return str(value).strip().casefold() if value is not None else ""


def _known(value: Any) -> bool:
    words = re.split(r"[^a-z0-9]+", _identity_text(value))
    return (
        any(words)
        and not ({"unknown", "unrecorded", "unspecified"} & set(words))
        and (_identity_text(value) not in {"na", "n/a", "none", "not recorded"})
    )


def _identity_keys(row: dict[str, Any]) -> list[tuple[str, ...]]:
    study = _comparison_value("study_id", row["study_id"])
    origin = row["source_origin"]
    campaign = _identity_text(row["campaign_id"])
    keys = [("specimen id", origin, campaign, _identity_text(row["specimen_id"]))]
    if _known(row["specimen_record_id"]):
        keys.append(
            ("specimen_record_id", origin, study, _identity_text(row["specimen_record_id"]))
        )
    for field in ("declared_source_record_id", "published_record_id"):
        if _known(row[field]):
            keys.append(("source_record_id", origin, study, _identity_text(row[field])))
    # Sealed flexure Runs each consume a single specimen trace; shared files require
    # a distinct, audited source slice before import. Synthetic fixtures may use the
    # same invented bytes to exercise alternate software inputs, but not one ID.
    if origin != "synthetic":
        if _known(row["raw_sha256"]):
            keys.append(("raw trace hash", origin, _identity_text(row["raw_sha256"])))
        if _known(row["raw_run_id"]):
            keys.append(("native test id", origin, study, _identity_text(row["raw_run_id"])))
    return list(dict.fromkeys(keys))


def _comparison_value(field: str, value: Any) -> str:
    text = _identity_text(value)
    if field in {"study_id", "published_dataset_id", "published_citation"}:
        text = unquote(text).strip()
        match = re.search(r"10\.\d{4,9}/[^\s?#<>\]\"']+", text)
        if match:
            return match.group().rstrip(".,;:)/")
        if field in {"study_id", "published_dataset_id"}:
            url = urlsplit(str(value).strip())
            if url.scheme and url.netloc:
                return urlunsplit(
                    (
                        url.scheme.casefold(),
                        url.netloc.casefold(),
                        url.path.rstrip("/"),
                        url.query,
                        url.fragment,
                    )
                )
            return text.rstrip("/")
    return text


def _validate_comparability(rows: list[dict[str, Any]], request: TrendRequest) -> list[str]:
    measured = request.source_origin != "synthetic"
    designed = {request.focal_factor, request.moderator_factor, *request.covariates}
    invariants = [
        "study_id",
        "published_dataset_id",
        "published_citation",
        "material_name",
        "protocol_id",
        "protocol_version",
        "instrument_id",
        "fixture_id",
        "displacement_method",
        "displacement_reference",
        "geometry_basis",
        "orientation",
        "profile",
        "span_mm",
        "rate_mm_min",
    ]
    required = (
        {
            "study_id",
            "material_name",
            "protocol_id",
            "protocol_version",
            "instrument_id",
            "fixture_id",
            "displacement_method",
        }
        if measured
        else set()
    )
    if request.source_origin == "published":
        required.update(("published_dataset_id", "published_citation", "geometry_basis"))
    warnings = []
    for field in invariants:
        if field in designed and field not in {"material_name"}:
            continue
        unknowns = sum(not _known(row[field]) for row in rows)
        values = {_comparison_value(field, row[field]) for row in rows if _known(row[field])}
        if field in required and unknowns:
            raise ValueError(f"comparable specimen cohort requires known {field} for each run")
        if len(values) > 1 or (values and unknowns):
            raise ValueError(
                f"specimen cohort mixes incompatible or unknown {field} values; "
                "choose one comparable study, material and test setup"
            )
        if measured and unknowns and field not in {"published_dataset_id", "published_citation"}:
            warnings.append(f"{field} is unknown for this cohort, not verified equivalent.")
    if request.outcome.startswith("peak_"):
        stop_counts = Counter(
            _identity_text(row["loading_stop_reason"]) or "unknown" for row in rows
        )
        summary = ", ".join(f"{reason}: {count}" for reason, count in sorted(stop_counts.items()))
        if measured and len(stop_counts) > 1:
            raise ValueError(
                f"observed peaks have different loading stop reasons ({summary}); choose a cohort "
                "with comparable loading endpoints"
            )
        warnings.append(
            "Observed peaks are the largest values in the recorded loading windows, "
            f"not qualified failure strength. Loading stops: {summary}."
        )
        if any(reason != "break" for reason in stop_counts):
            warnings.append(
                "A non-break or undocumented stop may truncate the observed peak; confirm "
                "comparable stop rules and do not infer unobserved failure loads."
            )
    unmodeled = sorted((NUMERIC_FACTORS | CATEGORICAL_FACTORS) - designed - set(invariants))
    for field in unmodeled:
        known_values = {_identity_text(row[field]) for row in rows if _known(row[field])}
        if len(known_values) > 1:
            warnings.append(
                f"{field} varies but is not modeled; inspect whether it is associated "
                "with the selected factors and outcome."
            )
        elif known_values and any(not _known(row[field]) for row in rows):
            warnings.append(
                f"{field} is missing for some specimens and is not modeled; "
                "its comparability has not been verified."
            )
    if any(row["geometry_basis"] == "inferred" for row in rows):
        warnings.append("Geometry was inferred for this cohort; do not treat it as measured.")
    return warnings


def _reference_stratum(
    rows: list[dict[str, Any]], request: TrendRequest, batch_levels: list[str]
) -> tuple[list[dict[str, Any]], dict[str, Any], list[str]]:
    categories = [key for key in request.covariates if key in CATEGORICAL_FACTORS]
    if request.include_print_batch_fixed_effects and len(batch_levels) > 1:
        categories.append("print_run_id")
    numeric = [key for key in request.covariates if key in NUMERIC_FACTORS]
    discrete_covariates = [key for key in numeric if key in COUNT_FACTORS]
    joint_keys = [*categories, *discrete_covariates]
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[tuple(str(row[key]) for key in joint_keys)].append(row)
    for key, group in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        points = np.asarray(
            [[row[request.focal_factor], row[request.moderator_factor]] for row in group]
        )
        scale = np.ptp(points, axis=0)
        if np.any(scale <= 0):
            continue
        points = (points - points[0]) / scale
        if np.linalg.matrix_rank(points) != 2:
            continue
        reference: dict[str, Any] = dict(zip(joint_keys, key, strict=True))
        reference.update({name: float(np.mean([row[name] for row in group])) for name in numeric})
        return group, reference, numeric
    raise ValueError(
        "no joint reference category/print batch has two-dimensional support; "
        "use a crossed design or choose a more comparable cohort"
    )


def _support(rows, keys):
    """Test convex support in the joint numeric slice by nonnegative weights."""
    points = np.asarray([[row[key] for key in keys] for row in rows], dtype=float)
    points = np.unique(points, axis=0)
    count_axes = tuple(index for index, key in enumerate(keys) if key in COUNT_FACTORS)
    if count_axes:
        by_count: dict[tuple[float, ...], list[np.ndarray]] = defaultdict(list)
        for point in points:
            by_count[tuple(point[index] for index in count_axes)].append(point)
        classifiers = {key: _convex_support(np.asarray(group)) for key, group in by_count.items()}

        def classify_counts(values):
            classify = classifiers.get(tuple(values[index] for index in count_axes))
            return classify(values) if classify else None

        return classify_counts
    return _convex_support(points)


def _convex_support(points):
    origin = points[0]
    scale = np.ptp(points, axis=0)
    scale[scale == 0] = 1.0
    scaled = (points - origin) / scale
    equalities = np.vstack((np.ones(len(scaled)), scaled.T))
    lo, hi = scaled.min(axis=0), scaled.max(axis=0)

    def classify(values):
        target = (np.asarray(values, dtype=float) - origin) / scale
        if np.any(target < lo - 1e-8) or np.any(target > hi + 1e-8):
            return None
        if np.any(np.max(np.abs(scaled - target), axis=1) < 1e-8):
            return "observed"
        result = linprog(
            np.zeros(len(scaled)),
            A_eq=equalities,
            b_eq=np.r_[1.0, target],
            method="highs",
        )
        return "interpolated" if result.success else None

    return classify


def _mechanics_note(request: TrendRequest) -> dict[str, Any] | None:
    name = request.outcome
    powers: dict[str, int] = {}
    geometry_selected_endpoint = set()
    message = (
        "Selected dimensions are part of the outcome's calculation. The fitted effect "
        "can arise from the normalization itself even at identical measured force or "
        "stiffness. Compare the fixed-direct-outcome arithmetic with the measured response."
    )
    if name.endswith("_moment_n_mm"):
        powers = {"span_mm": 1}
        base = name.replace("_moment_n_mm", "_force_n")
    elif name.endswith("_stress_mpa") or name == "flexural_strength_mpa":
        powers = {"span_mm": 1, "width_mm": -1, "depth_mm": -2}
        base = (
            "peak_force_n"
            if name == "flexural_strength_mpa"
            else name.replace("_nominal", "").replace("_stress_mpa", "_force_n")
        )
    elif name == "rigidity_n_mm2":
        powers = {"span_mm": 3}
        base = "slope_n_per_mm"
    elif name == "modulus_mpa":
        powers = {"span_mm": 3, "width_mm": -1, "depth_mm": -3}
        base = "slope_n_per_mm"
    elif name == "conventional_force_n":
        base = "peak_force_n"
    elif name == "slope_n_per_mm":
        base = "slope_n_per_mm"
    else:
        return None
    if name.startswith("conventional_") or name == "flexural_strength_mpa":
        geometry_selected_endpoint.add("depth_mm")
    if name in {"slope_n_per_mm", "rigidity_n_mm2", "modulus_mpa"}:
        geometry_selected_endpoint.update(("depth_mm", "span_mm"))
    selected = {request.focal_factor, request.moderator_factor, *request.covariates}
    tested = sorted((powers.keys() | geometry_selected_endpoint) & selected)
    if not tested:
        return None
    if selected & geometry_selected_endpoint:
        message += (
            " Geometry also determines a chord, conventional-deflection or qualification "
            "endpoint for this outcome; the fixed-direct arithmetic does not capture "
            "the effect of changing that endpoint."
        )
    return {
        "message": message,
        "dependencies": powers,
        "selected_dependencies": tested,
        "endpoint_geometry_dependencies": sorted(geometry_selected_endpoint),
        "recommended_outcome": base,
        "focal_power_at_fixed_direct_outcome": powers.get(request.focal_factor),
    }


def _grid_vector(
    row: dict[str, Any],
    request: TrendRequest,
    names: list[str],
    encoding: dict[str, Any],
    batch_levels: list[str],
) -> np.ndarray:
    values: list[float] = [1.0]
    numeric = [request.focal_factor, request.moderator_factor] + [
        item for item in request.covariates if item in NUMERIC_FACTORS
    ]
    z: dict[str, float] = {}
    for name in numeric:
        z[name] = (float(row[name]) - encoding["centers"][name]) / encoding["scales"][name]
        values.append(z[name])
    values.append(z[request.focal_factor] * z[request.moderator_factor])
    categorical = [item for item in request.covariates if item in CATEGORICAL_FACTORS]
    if request.include_print_batch_fixed_effects and len(batch_levels) > 1:
        categorical.append("print_run_id")
    for name in categorical:
        for level in encoding["categories"][name][1:]:
            values.append(float(str(row.get(name)) == level))
    if len(values) != len(names):
        raise ValueError("could not construct a complete prediction design row")
    return np.asarray(values, dtype=float)


def analyze_flexure_trends(
    request_payload: dict[str, Any],
    upstream_payload: dict[str, Any],
) -> dict[str, Any]:
    """Fit one interpretable specimen-level log-linear interaction model.

    Raw measurement and digitized specimen-trace evidence are analyzed separately.
    Reported group summaries and derived-geometry records are not treated as specimens.
    """
    try:
        request = TrendRequest.model_validate(request_payload)
    except ValidationError as error:
        raise ValueError(f"invalid flexure trend request: {error}") from error
    if (
        not isinstance(upstream_payload, dict)
        or upstream_payload.get("schema_version") != 1
        or not isinstance(upstream_payload.get("runs"), list)
    ):
        raise ValueError("flexure trend upstream manifest is invalid")
    if len(upstream_payload["runs"]) > 250:
        raise ValueError("a flexure trend run can use at most 250 specimen Runs")

    included: list[dict[str, Any]] = []
    excluded: list[dict[str, str]] = []
    identity_seen: dict[tuple[str, ...], str] = {}
    units: set[str] = set()
    for entry in upstream_payload["runs"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("run_id"), str):
            raise ValueError("flexure trend upstream manifest has an invalid entry")
        row = _canonical_row(entry["run_id"], entry, request.outcome)
        if row["source_origin"] != request.source_origin:
            excluded.append({"run_id": row["run_id"], "reason": "different_source_origin"})
            continue
        if row["campaign_id"] != request.campaign_id:
            excluded.append({"run_id": row["run_id"], "reason": "different_campaign"})
            continue
        if row["material_form"] != request.material_form:
            excluded.append({"run_id": row["run_id"], "reason": "different_material_form"})
            continue
        if row["evidence_type"] != request.evidence_type:
            excluded.append({"run_id": row["run_id"], "reason": "different_evidence_type"})
            continue
        if not _known(row["specimen_id"]) or row["print_run_id"] is None:
            excluded.append(
                {"run_id": row["run_id"], "reason": "missing_specimen_or_print_batch_id"}
            )
            continue
        if request.source_origin != "synthetic" and not re.fullmatch(
            r"[0-9a-f]{64}", _identity_text(row["raw_sha256"])
        ):
            raise ValueError(f"specimen {row['specimen_id']} lacks its sealed raw trace digest")
        if not row["eligible"] or row["value"] is None:
            excluded.append(
                {
                    "run_id": row["run_id"],
                    "reason": str(row["exclusion_reason"] or "outcome_not_eligible"),
                }
            )
            continue
        if row["value"] <= 0:
            excluded.append({"run_id": row["run_id"], "reason": "nonpositive_outcome"})
            continue
        if row["unit"] != OUTCOME_UNITS[request.outcome]:
            raise ValueError(
                f"outcome {request.outcome} has mixed or unexpected units in run {row['run_id']}"
            )
        units.add(str(row["unit"]))
        for duplicate_key in _identity_keys(row):
            previous = identity_seen.get(duplicate_key)
            if previous is not None:
                raise ValueError(
                    f"specimen {row['specimen_id']} repeats {duplicate_key[0]} "
                    f"({previous}, {row['run_id']}); choose one immutable reduction "
                    "per physical coupon"
                )
            identity_seen[duplicate_key] = row["run_id"]
        row["batch_id"] = str(row["print_run_id"])
        included.append(row)

    if len(units) > 1:
        raise ValueError("the selected specimen outcomes do not share one unit")
    if not included:
        raise ValueError("no eligible specimen rows remain for this cohort and evidence class")
    factor_names = [
        request.focal_factor,
        request.moderator_factor,
        *request.covariates,
    ]
    complete: list[dict[str, Any]] = []
    for row in included:
        missing = [name for name in factor_names if row.get(name) is None]
        invalid = [
            name
            for name in factor_names
            if (name in NUMERIC_FACTORS and _finite_number(row.get(name)) is None)
            or (name in CATEGORICAL_FACTORS and not _known(row.get(name)))
            or (
                name in COUNT_FACTORS
                and (count := _finite_number(row.get(name))) is not None
                and not (count >= 0 and count.is_integer())
            )
        ]
        if missing or invalid:
            row["row_exclusion_reason"] = "missing_or_invalid_factor:" + ",".join(
                sorted(set(missing + invalid))
            )
            excluded.append({"run_id": row["run_id"], "reason": row["row_exclusion_reason"]})
            continue
        for name in factor_names:
            if name in NUMERIC_FACTORS:
                row[name] = float(row[name])
            else:
                row[name] = str(row[name])
        complete.append(row)
    included = complete
    if len(included) < request.minimum_specimens:
        raise ValueError(
            f"only {len(included)} complete eligible specimens remain; "
            f"the declared minimum is {request.minimum_specimens}"
        )
    for name in (request.focal_factor, request.moderator_factor):
        if len({row[name] for row in included}) < 2:
            raise ValueError(f"factor {name} does not vary in the selected specimens")

    cohort_warnings = _validate_comparability(included, request)
    batch_unknown = sum(not _known(row["print_run_id"]) for row in included)
    batch_levels = sorted(
        {str(row["print_run_id"]) for row in included if _known(row["print_run_id"])}
    )
    if batch_unknown:
        cohort_warnings.append(
            f"{batch_unknown} specimens lack a known print batch; neither cluster uncertainty "
            "nor optional batch fixed effects can be applied to this cohort."
        )
    modeled_batches = batch_levels if not batch_unknown else []
    mechanics_note = _mechanics_note(request)
    X, term_names, encoding = _design_matrix(
        included,
        request,
        batch_levels=modeled_batches,
    )
    y = np.log(np.asarray([row["value"] for row in included], dtype=float))
    rank = int(np.linalg.matrix_rank(X))
    if rank != X.shape[1]:
        raise ValueError(
            "response model is not identifiable: selected factors are confounded "
            "or the design is rank deficient"
        )
    if len(included) < max(request.minimum_specimens, X.shape[1] + 5):
        raise ValueError(
            f"model has {X.shape[1]} coefficients and {len(included)} specimens; "
            f"at least {max(request.minimum_specimens, X.shape[1] + 5)} are required"
        )
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    residual = y - X @ beta
    df = len(y) - X.shape[1]
    if df < 2:
        raise ValueError("too few residual degrees of freedom for uncertainty estimates")
    inverse_design = np.linalg.pinv(X)
    bread = inverse_design @ inverse_design.T
    leverage = np.einsum("ij,ji->i", X, inverse_design)
    if len(modeled_batches) >= 10:
        meat = np.zeros((X.shape[1], X.shape[1]), dtype=float)
        batch_ids = np.asarray([str(row["print_run_id"]) for row in included])
        for batch in batch_levels:
            mask = batch_ids == batch
            score = X[mask].T @ residual[mask]
            meat += np.outer(score, score)
        correction = (
            len(batch_levels)
            / (len(batch_levels) - 1)
            * (len(included) - 1)
            / (len(included) - X.shape[1])
        )
        covariance = bread @ meat @ bread * correction
        uncertainty_method = (
            "CR1 cluster-robust by print batch; t intervals with batch_count - 1 df"
        )
        uncertainty_df = len(batch_levels) - 1
        batch_uncertainty = "estimated with print-batch clustered CR1 covariance"
    else:
        if np.any(leverage >= 1.0 - 1e-10):
            raise ValueError(
                "HC3 intervals are undefined for a specimen with unit leverage; "
                "add replicated conditions or remove the unsupported adjustment"
            )
        adjusted = residual / (1.0 - leverage)
        meat = X.T @ (X * (adjusted**2)[:, None])
        covariance = bread @ meat @ bread
        uncertainty_method = "HC3 heteroskedasticity-robust; t intervals with residual df"
        uncertainty_df = df
        batch_uncertainty = "not estimated; fewer than 10 complete known print batches"
    standard_errors = np.sqrt(np.maximum(np.diag(covariance), 0.0))
    critical = float(student_t.ppf(0.975, uncertainty_df))
    terms = [
        {
            "term": name,
            "estimate_log_scale": float(coefficient),
            "standard_error_robust": float(error),
            "ci_low_log_scale": float(coefficient - critical * error),
            "ci_high_log_scale": float(coefficient + critical * error),
        }
        for name, coefficient, error in zip(term_names, beta, standard_errors, strict=True)
    ]
    rss = float(residual @ residual)
    tss = float(((y - y.mean()) ** 2).sum())
    r_squared = 1.0 - rss / tss if tss > 0 else None
    condition_number = float(np.linalg.cond(X))
    warnings = [
        "Exploratory association model; interaction coefficients are not causal "
        "effects unless the campaign design supports that interpretation.",
        *cohort_warnings,
    ]
    if len(modeled_batches) < 10:
        warnings.append(
            f"{len(batch_levels)} known print-batch IDs are represented; "
            "intervals use HC3 specimen-level uncertainty and do not estimate "
            "batch-to-batch variation."
        )
    if condition_number > 1000:
        warnings.append(
            "The design matrix is poorly conditioned; inspect factor scaling and confounding."
        )
    reference_rows, reference_values, numeric_covariates = _reference_stratum(
        included, request, modeled_batches
    )
    focal_name, moderator_name = request.focal_factor, request.moderator_factor
    support = _support(reference_rows, [focal_name, moderator_name, *numeric_covariates])
    fixed = [reference_values[key] for key in numeric_covariates]
    focal_values = sorted({float(row[focal_name]) for row in reference_rows})
    moderator_values = sorted({float(row[moderator_name]) for row in reference_rows})
    focal_grid = (
        focal_values
        if focal_name in COUNT_FACTORS
        else np.linspace(focal_values[0], focal_values[-1], request.grid_points)
    )
    moderator_grid = (
        moderator_values
        if moderator_name in COUNT_FACTORS
        else np.linspace(moderator_values[0], moderator_values[-1], request.grid_points)
    )
    observed = Counter((row[focal_name], row[moderator_name]) for row in included)
    reference_ids = {row["run_id"] for row in reference_rows}
    observed_reference = Counter((row[focal_name], row[moderator_name]) for row in reference_rows)
    observed_cells = [
        {
            "focal_value": focal,
            "moderator_value": moderator,
            "specimen_count": count,
            "reference_specimen_count": observed_reference[focal, moderator],
            "in_reference_stratum": (focal, moderator) in observed_reference,
        }
        for (focal, moderator), count in sorted(observed.items())
    ]
    prediction_grid = []
    grid_cells = (
        sorted(observed_reference)
        if focal_name in COUNT_FACTORS and moderator_name in COUNT_FACTORS
        else [(focal, moderator) for moderator in moderator_grid for focal in focal_grid]
    )
    for focal, moderator in grid_cells:
        kind = support([focal, moderator, *fixed])
        if kind is None:
            continue
        row = {**reference_values, focal_name: float(focal), moderator_name: float(moderator)}
        vector = _grid_vector(row, request, term_names, encoding, modeled_batches)
        estimate = float(vector @ beta)
        variance = float(vector @ covariance @ vector)
        error = math.sqrt(max(variance, 0.0))
        prediction_grid.append(
            {
                focal_name: float(focal),
                moderator_name: float(moderator),
                "predicted_geometric_mean": math.exp(estimate),
                "ci_low": math.exp(estimate - critical * error),
                "ci_high": math.exp(estimate + critical * error),
                "unit": OUTCOME_UNITS[request.outcome],
                "reference_factor_cell_count": observed_reference[focal, moderator],
                "observed_specimen_count": (
                    sum(
                        all(
                            math.isclose(item[key], value, rel_tol=1e-8, abs_tol=1e-10)
                            for key, value in zip(
                                (focal_name, moderator_name, *numeric_covariates),
                                (focal, moderator, *fixed),
                                strict=True,
                            )
                        )
                        for item in reference_rows
                    )
                    if kind == "observed"
                    else 0
                ),
                "support_kind": kind,
            }
        )
    conditional_effects = []
    focal_scale = encoding["scales"][focal_name]
    moderator_center = encoding["centers"][moderator_name]
    moderator_scale = encoding["scales"][moderator_name]
    focal_center = (focal_values[0] + focal_values[-1] - request.effect_step) / 2.0
    if request.effect_step > (focal_values[-1] - focal_values[0]) + 1e-10:
        raise ValueError("the declared focal-factor step exceeds the reference factor range")
    if focal_name in COUNT_FACTORS:
        levels = set(focal_values)
        if not request.effect_step.is_integer():
            raise ValueError("the declared step must connect observed levels of the count factor")
        pairs = [
            (lo, lo + request.effect_step)
            for lo in focal_values
            if (lo + request.effect_step) in levels
        ]
        if not pairs:
            raise ValueError("the declared step must connect observed levels of the count factor")
        pairs.sort(key=lambda pair: (abs(pair[0] - focal_center), pair[0]))
    else:
        pairs = [(focal_center, focal_center + request.effect_step)]
    effect_z = request.effect_step / focal_scale
    # Keep one common focal interval. Take the nearest centered interval that has
    # joint support, including observed moderators that a uniform grid might miss.
    moderators = sorted({*map(float, moderator_grid), *moderator_values})
    for focal_start, focal_end in pairs:
        supported = []
        for moderator in moderators:
            kinds = [support([focal, moderator, *fixed]) for focal in (focal_start, focal_end)]
            if None not in kinds:
                supported.append((moderator, kinds))
        if supported:
            break
    for moderator, kinds in supported:
        contrast = np.zeros(len(beta), dtype=float)
        contrast[term_names.index(f"{focal_name} [standardized]")] = effect_z
        contrast[term_names.index(f"{focal_name} × {moderator_name}")] = (
            effect_z * (float(moderator) - moderator_center) / moderator_scale
        )
        log_effect = float(contrast @ beta)
        error = math.sqrt(max(float(contrast @ covariance @ contrast), 0.0))
        result = {
            "moderator_value": float(moderator),
            "focal_step": request.effect_step,
            "focal_start": float(focal_start),
            "focal_end": float(focal_end),
            "support_kind": "interpolated" if "interpolated" in kinds else "observed",
            "percent_change": 100.0 * math.expm1(log_effect),
            "ci_low_percent": 100.0 * math.expm1(log_effect - critical * error),
            "ci_high_percent": 100.0 * math.expm1(log_effect + critical * error),
        }
        if mechanics_note and isinstance(
            mechanics_note["focal_power_at_fixed_direct_outcome"], int
        ):
            power = mechanics_note["focal_power_at_fixed_direct_outcome"]
            if focal_start > 0 and focal_end > 0:
                result["mechanics_fixed_direct_change_percent"] = 100.0 * (
                    (focal_end / focal_start) ** power - 1.0
                )
        conditional_effects.append(result)
    if not conditional_effects or not prediction_grid:
        raise ValueError(
            "the selected factor combinations do not provide common support "
            "for an in-range response surface"
        )
    return {
        "schema_version": 1,
        "analysis_type": "conditional_response_surface",
        "model": "first_order_log_linear_ols",
        "title": request.title,
        "campaign_id": request.campaign_id,
        "source_origin": request.source_origin,
        "evidence_type": request.evidence_type,
        "material_form": request.material_form,
        "outcome": request.outcome,
        "unit": OUTCOME_UNITS[request.outcome],
        "focal_factor": request.focal_factor,
        "moderator_factor": request.moderator_factor,
        "effect_step": request.effect_step,
        "covariates": request.covariates,
        "specimen_count": len(included),
        "excluded_count": len(excluded),
        "print_batch_count": len(batch_levels),
        "included_run_ids": [row["run_id"] for row in included],
        "included_specimens": included,
        "excluded_runs": excluded,
        "terms": terms,
        "mechanics_note": mechanics_note,
        "reference_settings": {
            "covariates": {key: reference_values[key] for key in request.covariates},
            "print_batch_id": reference_values.get("print_run_id"),
            "specimen_count": len(reference_rows),
            "run_ids": sorted(reference_ids),
            "support_policy": (
                "Joint reference stratum of categorical and count adjustments and any batch "
                "fixed effect. Interpolation is constrained to the numeric convex hull at "
                "exact observed count levels and fixed reference covariates."
            ),
        },
        "design_encoding": encoding,
        "observed_cells": observed_cells,
        "fit": {
            "r_squared_log_scale": r_squared,
            "adjusted_r_squared_log_scale": (
                1.0 - (1.0 - r_squared) * (len(included) - 1) / df
                if r_squared is not None
                else None
            ),
            "residual_degrees_of_freedom": df,
            "design_rank": rank,
            "design_columns": len(term_names),
            "condition_number": condition_number,
            "uncertainty": uncertainty_method,
            "uncertainty_degrees_of_freedom": uncertainty_df,
            "prediction_interval_included": False,
            "batch_uncertainty": batch_uncertainty,
            "print_batch_fixed_effects": (
                request.include_print_batch_fixed_effects and len(modeled_batches) > 1
            ),
            "print_batch_fixed_effects_requested": request.include_print_batch_fixed_effects,
            "unknown_print_batch_specimen_count": batch_unknown,
            "prediction_grid_point_count": len(prediction_grid),
        },
        "conditional_effects": conditional_effects,
        "prediction_grid": prediction_grid,
        "warnings": warnings,
    }
