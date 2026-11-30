"""Elastic beam statics and a predeclared, independently evaluated sparse holdout."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from math import isfinite
from pathlib import Path
from statistics import mean, stdev
from typing import Annotated, Literal

import numpy as np
from pydantic import Field, model_validator

from fdm_strength.flexure import (
    Nonnegative,
    Positive,
    Record,
    Text,
    canonical_json,
    measurement_setup,
)
from fdm_strength.flexure_bundle import replay_bundle

MODEL_VERSION = "shell-core-proportional-v1"


class Section(Record):
    width_mm: Positive
    depth_mm: Positive
    core_width_mm: Nonnegative
    core_depth_mm: Nonnegative
    infill_fraction: Annotated[float, Field(ge=0, le=1)]
    section_evidence_id: Text

    @model_validator(mode="after")
    def core_inside_outline(self) -> Section:
        if self.core_width_mm > self.width_mm or self.core_depth_mm > self.depth_mm:
            raise ValueError("core dimensions must lie inside the measured outline")
        return self

    @property
    def inertia(self) -> tuple[float, float]:
        outer = self.width_mm * self.depth_mm**3 / 12
        core = self.core_width_mm * self.core_depth_mm**3 / 12
        return outer - core, core


class HoldoutCoupon(Section):
    specimen_id: Text
    configuration_id: Text
    print_run_id: Text
    orientation: Literal["flat", "upright"]
    span_mm: Positive
    inspection_id: Text


class HoldoutPlan(Record):
    schema_version: Literal[1]
    campaign_id: Text
    source_origin: Literal["synthetic", "laboratory"]
    sparse_protocol_id: Text
    sparse_protocol_version: Text
    rate_mm_min: Positive
    coupons: Annotated[list[HoldoutCoupon], Field(min_length=1)]
    force_levels_n: list[Positive]


def beam_at(force_n: float, span_mm: float, rigidity_n_mm2: float, x_mm: float) -> dict:
    """Ideal pin/roller statics; shear is shown on both sides of the centre jump."""
    if not all(isfinite(value) for value in (force_n, span_mm, rigidity_n_mm2, x_mm)):
        raise ValueError("beam inputs must be finite")
    if force_n < 0 or span_mm <= 0 or rigidity_n_mm2 <= 0 or not 0 <= x_mm <= span_mm:
        raise ValueError("invalid force, span, rigidity or beam position")
    distance = min(x_mm, span_mm - x_mm)
    reaction = force_n / 2
    shear_left = reaction if x_mm <= span_mm / 2 else -reaction
    shear_right = reaction if x_mm < span_mm / 2 else -reaction
    return {
        "reaction_left_n": reaction,
        "reaction_right_n": reaction,
        "axial_n": 0,
        "shear_left_n": shear_left if x_mm > 0 else 0,
        "shear_right_n": shear_right if x_mm < span_mm else 0,
        "moment_n_mm": reaction * distance,
        "deflection_mm": force_n
        * distance
        * (3 * span_mm**2 - 4 * distance**2)
        / (48 * rigidity_n_mm2),
    }


def shell_predictions(section: Section, e_shell_mpa: float, k_core_mpa: float) -> dict:
    """Use infill fraction once, as a core modulus scale."""
    if not all(isfinite(value) and value > 0 for value in (e_shell_mpa, k_core_mpa)):
        raise ValueError("shell modulus and core coefficient must be finite and positive")
    shell, core = section.inertia
    dense = e_shell_mpa * (shell + core)
    sparse = e_shell_mpa * shell + k_core_mpa * section.infill_fraction * core
    if sparse <= 0:
        raise ValueError("section has zero predicted rigidity")
    return {
        "shell_core_n_mm2": sparse,
        "dense_outline_n_mm2": dense,
        "core_inertia_fraction": core / (core + shell),
        "fractional_decline_vs_dense": (dense - sparse) / dense,
    }


def freeze_holdout(plan: dict, calibration: list[Path]) -> dict:
    parsed = HoldoutPlan.model_validate(plan)
    held_ids = {coupon.specimen_id for coupon in parsed.coupons}
    held_batches = {coupon.print_run_id for coupon in parsed.coupons}
    if len(held_ids) != len(parsed.coupons):
        raise ValueError("holdout specimen IDs must be unique")
    dense = defaultdict(list)
    sources = []
    seen = set()
    seen_hashes = set()
    for directory in calibration:
        result = replay_bundle(directory)
        meta, modulus = result["metadata"], result["metrics"]["modulus_mpa"]
        specimen = meta["specimen_id"]
        if specimen in held_ids or meta["print_run_id"] in held_batches:
            raise ValueError(
                "calibration and holdout must have independent specimens and print runs"
            )
        if specimen in seen or result["raw_sha256"] in seen_hashes:
            raise ValueError("calibration cannot include a specimen or raw source twice")
        seen.add(specimen)
        seen_hashes.add(result["raw_sha256"])
        if (
            modulus["value"] is None
            or modulus["reason"] is not None
            or meta["profile"] != "dense"
            or meta["campaign_id"] != parsed.campaign_id
            or meta["source_origin"] != parsed.source_origin
            or meta["rate_mm_min"] != parsed.rate_mm_min
        ):
            raise ValueError(
                "calibration must be eligible dense modulus under the declared conditions"
            )
        sources.append(
            {
                "specimen_id": specimen,
                "processing_id": result["processing_id"],
                "raw_sha256": result["raw_sha256"],
                "orientation": meta["orientation"],
                "print_run_id": meta["print_run_id"],
                "configuration_id": meta["configuration_id"],
                "protocol_id": meta["protocol_id"],
                "protocol_version": meta["protocol_version"],
                "span_mm": meta["span_mm"],
                "measurement_setup": measurement_setup(meta),
                "modulus_mpa": modulus["value"],
            }
        )
        dense[meta["orientation"]].append(sources[-1])
    predictions = {}
    for coupon in parsed.coupons:
        candidates = dense[coupon.orientation]
        if not candidates:
            raise ValueError(f"no independent dense calibration for {coupon.orientation}")
        protocols = {
            (
                row["configuration_id"],
                row["protocol_id"],
                row["protocol_version"],
                canonical_json(row["measurement_setup"]),
            )
            for row in candidates
        }
        if len(protocols) != 1:
            raise ValueError(
                "dense calibration must use comparable method and recipe per orientation"
            )
        setup = candidates[0]["measurement_setup"]
        if coupon.span_mm != setup["span_mm"]:
            raise ValueError("holdout support span must match the dense calibration setup")
        modulus_values = [row["modulus_mpa"] for row in candidates]
        modulus = mean(modulus_values)
        predictions[coupon.specimen_id] = {
            **shell_predictions(coupon, modulus, modulus),
            "dense_apparent_modulus_mpa": modulus,
            "dense_n": len(modulus_values),
            "dense_span_range_mm": [
                min(row["span_mm"] for row in candidates),
                max(row["span_mm"] for row in candidates),
            ],
            "dense_sample_sd_mpa": stdev(modulus_values) if len(modulus_values) > 1 else None,
            "measurement_setup": setup,
        }
    freeze = {
        "model_version": MODEL_VERSION,
        "score": "per-specimen relative rigidity error",
        "plan": parsed.model_dump(mode="json"),
        "calibration": sources,
        "predictions": predictions,
    }
    return {"frozen_sha256": hashlib.sha256(canonical_json(freeze)).hexdigest(), **freeze}


def _measured_deflection(result: dict, force: float) -> float | None:
    evidence = result["metrics"]["rigidity_n_mm2"]["rows"]
    low, high = result["chord_targets_mm"]
    support = [point for point in result["trace"] if min(evidence) <= point["row"] <= max(evidence)]
    forces = [point["force_n"] for point in support]
    if any(right < left for left, right in zip(forces, forces[1:])):
        return None
    for first, last in zip(support, support[1:]):
        f1, f2 = first["force_n"], last["force_n"]
        if f1 == f2 or not f1 <= force <= f2:
            continue
        d1, d2 = first["deflection_mm"], last["deflection_mm"]
        d = d1 + (d2 - d1) * ((force - f1) / (f2 - f1))
        if low <= d <= high:
            return d
    return None


def evaluate_holdout(frozen: dict, expected_sha256: str, outcomes: list[Path]) -> dict:
    digest = frozen.get("frozen_sha256")
    payload = {key: value for key, value in frozen.items() if key != "frozen_sha256"}
    if (
        digest != expected_sha256
        or digest != hashlib.sha256(canonical_json(payload)).hexdigest()
        or payload.get("model_version") != MODEL_VERSION
    ):
        raise ValueError("holdout manifest differs from the recorded freeze")
    plan = HoldoutPlan.model_validate(payload["plan"])
    if any("measurement_setup" not in prediction for prediction in payload["predictions"].values()):
        raise ValueError("holdout freeze predates measurement setup; freeze again before review")
    coupons = {coupon.specimen_id: coupon for coupon in plan.coupons}
    seen = set()
    calibration_hashes = {row["raw_sha256"] for row in payload["calibration"]}
    rows = []
    for directory in outcomes:
        result = replay_bundle(directory)
        meta = result["metadata"]
        specimen = meta["specimen_id"]
        coupon = coupons.get(specimen)
        if coupon is None or specimen in seen or result["raw_sha256"] in calibration_hashes:
            raise ValueError(
                "outcome must be a unique, declared and independently acquired holdout"
            )
        seen.add(specimen)
        calibration_hashes.add(result["raw_sha256"])
        compared = (
            "configuration_id",
            "print_run_id",
            "orientation",
            "span_mm",
            "width_mm",
            "depth_mm",
        )
        if any(meta[key] != getattr(coupon, key) for key in compared) or (
            meta["campaign_id"],
            meta["source_origin"],
            meta["protocol_id"],
            meta["protocol_version"],
            meta["rate_mm_min"],
            meta["profile"],
        ) != (
            plan.campaign_id,
            plan.source_origin,
            plan.sparse_protocol_id,
            plan.sparse_protocol_version,
            plan.rate_mm_min,
            "sparse",
        ):
            raise ValueError(f"holdout {specimen} differs from its frozen specimen/protocol")
        if measurement_setup(meta) != payload["predictions"][specimen]["measurement_setup"]:
            raise ValueError(f"holdout {specimen} differs from its frozen measurement setup")
        metric = result["metrics"]["rigidity_n_mm2"]
        actual = metric["value"] if metric["reason"] is None else None
        row = {
            "specimen_id": specimen,
            "orientation": meta["orientation"],
            "processing_id": result["processing_id"],
            "measured_n_mm2": actual,
            "reason": metric["reason"],
            "models": {},
        }
        for model in ("shell_core_n_mm2", "dense_outline_n_mm2"):
            predicted = payload["predictions"][specimen][model]
            error = (predicted - actual) / actual * 100 if actual else None
            rows_at_force = []
            for force in plan.force_levels_n:
                x = coupon.span_mm / 2
                measured = _measured_deflection(result, force) if actual else None
                deflection = beam_at(force, coupon.span_mm, predicted, x)["deflection_mm"]
                rows_at_force.append(
                    {"force_n": force, "predicted_mm": deflection, "measured_mm": measured}
                )
            row["models"][model] = {
                "predicted_n_mm2": predicted,
                "signed_error_percent": error,
                "absolute_error_percent": abs(error) if error is not None else None,
                "elastic_curve": rows_at_force,
            }
        rows.append(row)
    summary = []
    for orientation in sorted({coupon.orientation for coupon in plan.coupons}):
        for model in ("shell_core_n_mm2", "dense_outline_n_mm2"):
            errors = [
                row["models"][model]["signed_error_percent"]
                for row in rows
                if row["orientation"] == orientation and row["measured_n_mm2"] is not None
            ]
            summary.append(
                {
                    "orientation": orientation,
                    "model": model,
                    "n": len(errors),
                    "mean_signed_error_percent": mean(errors) if errors else None,
                    "mean_absolute_error_percent": mean(map(abs, errors)) if errors else None,
                    "sample_sd_signed_error_percent": stdev(errors) if len(errors) > 1 else None,
                }
            )
    return {
        "frozen_sha256": digest,
        "outcomes": rows,
        "unmeasured_specimen_ids": sorted(set(coupons) - seen),
        "summary": summary,
    }


def fit_shell_core(calibration: list[tuple[Section, float]]) -> dict:
    """Exploratory two-coefficient fit. Report raw estimates and conditioning."""
    if len(calibration) < 2:
        raise ValueError("two independent calibration configurations are required")
    design = np.array([[s.inertia[0], s.infill_fraction * s.inertia[1]] for s, _ in calibration])
    outcomes = np.array([rigidity for _, rigidity in calibration])
    if not np.all(np.isfinite(outcomes)) or np.any(outcomes <= 0):
        raise ValueError("calibration rigidities must be finite and positive")
    values, _, rank, singular = np.linalg.lstsq(design, outcomes, rcond=None)
    return {
        "rank": int(rank),
        "condition_number": float(singular[0] / singular[-1]) if rank == 2 else None,
        "residuals_n_mm2": (design @ values - outcomes).tolist(),
        "e_shell_mpa": float(values[0]) if rank == 2 else None,
        "k_core_mpa": float(values[1]) if rank == 2 else None,
        "physical_estimates": bool(rank == 2 and np.all(values > 0)),
    }


def span_diagnostic(samples: list[tuple[float, float]]) -> dict:
    """Fit compliance versus span after independently correcting fixture movement."""
    if len({span for span, _ in samples}) < 3:
        raise ValueError("at least three distinct usable spans are needed for a residual check")
    if not all(
        isfinite(span) and isfinite(slope) and span > 0 and slope > 0 for span, slope in samples
    ):
        raise ValueError("spans and slopes must be finite and positive")
    design = np.array([[span**3 / 48, span / 4] for span, _ in samples])
    observed = np.array([1 / slope for _, slope in samples])
    values, _, rank, singular = np.linalg.lstsq(design, observed, rcond=None)
    return {
        "rank": int(rank),
        "condition_number": float(singular[0] / singular[-1]) if rank == 2 else None,
        "inverse_rigidity": float(values[0]) if rank == 2 else None,
        "inverse_shear_rigidity": float(values[1]) if rank == 2 else None,
        "residuals_mm_per_n": (design @ values - observed).tolist(),
        "physical_estimates": bool(rank == 2 and np.all(values > 0)),
    }
