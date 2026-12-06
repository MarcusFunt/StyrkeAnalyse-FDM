"""Dataset-agnostic, specimen-level first-order flexure response-surface analysis."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

import numpy as np
from pydantic import ValidationError
from scipy.spatial import Delaunay, QhullError
from scipy.stats import t as student_t

from fdm_strength.flexure_trend_models import (
    CATEGORICAL_FACTORS,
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
    return {
        "run_id": run_id,
        "campaign_id": parameters.get("campaign_id"),
        "study_id": parameters.get("study_id") or parameters.get("campaign_id"),
        "group_id": parameters.get("group_id") or parameters.get("configuration_id"),
        "configuration_id": parameters.get("configuration_id"),
        "specimen_id": parameters.get("specimen_id"),
        "specimen_record_id": parameters.get("specimen_record_id"),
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
        "raw_sha256": entry.get("raw_sha256"),
        "result_artifact_sha256": entry.get("result_artifact_sha256"),
        "processing_id": result.get("processing_id"),
        "quality_flags": result.get("quality_flags", []),
        "outcome": outcome,
        "value": _finite_number(metric.get("value")),
        "unit": metric.get("unit"),
        "eligible": metric.get("value") is not None and metric.get("reason") is None,
        "exclusion_reason": metric.get("reason"),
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


def _row_for_grid(
    focal: float,
    moderator: float,
    request: TrendRequest,
    rows: list[dict[str, Any]],
    encoding: dict[str, Any],
    batch_levels: list[str],
) -> dict[str, Any]:
    row: dict[str, Any] = {}
    for name in NUMERIC_FACTORS:
        values = [_finite_number(item.get(name)) for item in rows]
        observed = [value for value in values if value is not None]
        row[name] = float(np.mean(observed)) if observed else None
    row[request.focal_factor] = focal
    row[request.moderator_factor] = moderator
    for name in CATEGORICAL_FACTORS:
        values = [str(item.get(name)) for item in rows if item.get(name) is not None]
        row[name] = Counter(values).most_common(1)[0][0] if values else "unknown"
    row["print_run_id"] = (
        Counter(str(item.get("print_run_id")) for item in rows).most_common(1)[0][0]
        if batch_levels
        else ""
    )
    return row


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
    identity_seen: dict[tuple[str, str, str], str] = {}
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
        if row["specimen_id"] is None or row["print_run_id"] is None:
            excluded.append(
                {"run_id": row["run_id"], "reason": "missing_specimen_or_print_batch_id"}
            )
            continue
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
        duplicate_key = (
            str(row["source_origin"]),
            str(row["campaign_id"]),
            str(row["specimen_id"]),
        )
        previous = identity_seen.get(duplicate_key)
        if previous is not None:
            raise ValueError(
                f"specimen {row['specimen_id']} has multiple primary Runs "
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
            if name in NUMERIC_FACTORS and _finite_number(row.get(name)) is None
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

    batch_levels = sorted({str(row["print_run_id"]) for row in included})
    X, term_names, encoding = _design_matrix(
        included,
        request,
        batch_levels=batch_levels,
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
    bread = np.linalg.pinv(X.T @ X)
    leverage = np.clip(np.diag(X @ bread @ X.T), 0.0, 0.999999)
    adjusted = residual / (1.0 - leverage)
    if len(batch_levels) >= 10:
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
        meat = X.T @ (X * (adjusted**2)[:, None])
        covariance = bread @ meat @ bread
        uncertainty_method = "HC3 heteroskedasticity-robust; t intervals with residual df"
        uncertainty_df = df
        batch_uncertainty = "not estimated; fewer than 10 independent print batches"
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
        "effects unless the campaign design supports that interpretation."
    ]
    if len(batch_levels) < 10:
        warnings.append(
            f"Only {len(batch_levels)} independent print batches are represented; "
            "intervals use HC3 specimen-level uncertainty and do not estimate "
            "batch-to-batch variation."
        )
    if condition_number > 1000:
        warnings.append(
            "The design matrix is poorly conditioned; inspect factor scaling and confounding."
        )
    focal_values = np.asarray([row[request.focal_factor] for row in included], dtype=float)
    moderator_values = np.asarray([row[request.moderator_factor] for row in included], dtype=float)
    focal_grid = np.linspace(
        float(focal_values.min()), float(focal_values.max()), request.grid_points
    )
    moderator_grid = np.linspace(
        float(moderator_values.min()), float(moderator_values.max()), request.grid_points
    )
    points = np.column_stack((focal_values, moderator_values))
    if np.linalg.matrix_rank(points - points.mean(axis=0)) != 2:
        raise ValueError("the two requested factors do not span a two-dimensional design")
    try:
        support_hull = Delaunay(points)
    except QhullError as error:
        raise ValueError(
            "the selected factors do not define a usable common-support region"
        ) from error
    reference_batch = Counter(str(row["print_run_id"]) for row in included).most_common(1)[0][0]
    prediction_grid = []
    for moderator in moderator_grid:
        for focal in focal_grid:
            point = np.asarray([[focal, moderator]])
            if int(support_hull.find_simplex(point)[0]) < 0:
                continue
            row = _row_for_grid(
                float(focal), float(moderator), request, included, encoding, batch_levels
            )
            row["print_run_id"] = reference_batch
            vector = _grid_vector(row, request, term_names, encoding, batch_levels)
            estimate = float(vector @ beta)
            variance = float(vector @ covariance @ vector)
            error = math.sqrt(max(variance, 0.0))
            prediction_grid.append(
                {
                    request.focal_factor: float(focal),
                    request.moderator_factor: float(moderator),
                    "predicted_geometric_mean": math.exp(estimate),
                    "ci_low": math.exp(estimate - critical * error),
                    "ci_high": math.exp(estimate + critical * error),
                    "unit": OUTCOME_UNITS[request.outcome],
                }
            )
    conditional_effects = []
    focal_scale = encoding["scales"][request.focal_factor]
    moderator_center = encoding["centers"][request.moderator_factor]
    moderator_scale = encoding["scales"][request.moderator_factor]
    focal_center = (
        float(focal_values.min()) + float(focal_values.max()) - request.effect_step
    ) / 2.0
    effect_z = request.effect_step / focal_scale
    if focal_center < float(focal_values.min()) or focal_center + request.effect_step > float(
        focal_values.max()
    ):
        raise ValueError("the declared focal-factor step exceeds the observed factor range")
    for moderator in moderator_grid:
        # Evaluate the finite contrast across exactly the declared step.
        support_points = np.asarray(
            [
                [focal_center, float(moderator)],
                [focal_center + request.effect_step, float(moderator)],
            ]
        )
        if (support_hull.find_simplex(support_points) < 0).any():
            continue
        row = _row_for_grid(
            float(focal_center), float(moderator), request, included, encoding, batch_levels
        )
        row["print_run_id"] = reference_batch
        vector = _grid_vector(row, request, term_names, encoding, batch_levels)
        contrast = np.zeros(len(beta), dtype=float)
        contrast[term_names.index(f"{request.focal_factor} [standardized]")] = effect_z
        contrast[term_names.index(f"{request.focal_factor} × {request.moderator_factor}")] = (
            effect_z * (float(moderator) - moderator_center) / moderator_scale
        )
        log_effect = float(contrast @ beta)
        error = math.sqrt(max(float(contrast @ covariance @ contrast), 0.0))
        conditional_effects.append(
            {
                "moderator_value": float(moderator),
                "focal_step": request.effect_step,
                "percent_change": 100.0 * (math.exp(log_effect) - 1.0),
                "ci_low_percent": 100.0 * (math.exp(log_effect - critical * error) - 1.0),
                "ci_high_percent": 100.0 * (math.exp(log_effect + critical * error) - 1.0),
            }
        )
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
            "print_batch_fixed_effects": request.include_print_batch_fixed_effects,
            "prediction_grid_point_count": len(prediction_grid),
        },
        "conditional_effects": conditional_effects,
        "prediction_grid": prediction_grid,
        "warnings": warnings,
    }
