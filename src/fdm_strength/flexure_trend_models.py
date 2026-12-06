"""Lightweight cohort and factor schema for conditional flexure response requests."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

NUMERIC_FACTORS = {
    "width_mm",
    "depth_mm",
    "span_mm",
    "rate_mm_min",
    "nozzle_diameter_mm",
    "layer_height_mm",
    "infill_percent",
    "wall_count",
    "top_layers",
    "bottom_layers",
    "nozzle_temperature_c",
    "bed_temperature_c",
    "print_speed_mm_s",
    "conditioning_temperature_c",
    "conditioning_relative_humidity_pct",
    "conditioning_duration_hours",
}
COUNT_FACTORS = {"wall_count", "top_layers", "bottom_layers"}
CATEGORICAL_FACTORS = {
    "orientation",
    "profile",
    "material_name",
    "material_batch_id",
    "infill_pattern",
    "conditioning_id",
}
OUTCOME_UNITS = {
    "peak_force_n": "N",
    "peak_moment_n_mm": "N·mm",
    "peak_nominal_stress_mpa": "MPa",
    "break_force_n": "N",
    "break_moment_n_mm": "N·mm",
    "break_stress_mpa": "MPa",
    "conventional_force_n": "N",
    "conventional_moment_n_mm": "N·mm",
    "conventional_stress_mpa": "MPa",
    "flexural_strength_mpa": "MPa",
    "slope_n_per_mm": "N/mm",
    "rigidity_n_mm2": "N·mm²",
    "modulus_mpa": "MPa",
}
MATERIAL_FORMS = {
    "solid_fdm",
    "modified_pla",
    "injection_moulded",
    "lattice",
    "other",
}


class TrendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    schema_version: Literal[1]
    title: str = Field(min_length=1, max_length=160)
    campaign_id: str = Field(min_length=1, max_length=256)
    source_origin: Literal["laboratory", "published", "synthetic"]
    material_form: str = Field(min_length=1, max_length=64)
    evidence_type: Literal["raw_measurement", "digitized_trace"]
    outcome: str = Field(min_length=1, max_length=80)
    focal_factor: str = Field(min_length=1, max_length=80)
    moderator_factor: str = Field(min_length=1, max_length=80)
    covariates: list[str] = Field(default_factory=list, max_length=8)
    effect_step: float = Field(default=1.0, gt=0, allow_inf_nan=False)
    grid_points: int = Field(default=5, ge=3, le=9)
    minimum_specimens: int = Field(default=12, ge=8, le=10000)
    include_print_batch_fixed_effects: bool = True

    @model_validator(mode="after")
    def validate_request(self) -> TrendRequest:
        if self.material_form not in MATERIAL_FORMS:
            raise ValueError(f"material_form must be one of {sorted(MATERIAL_FORMS)}")
        if self.outcome not in OUTCOME_UNITS:
            raise ValueError(f"outcome must be one of {sorted(OUTCOME_UNITS)}")
        for factor in (self.focal_factor, self.moderator_factor):
            if factor not in NUMERIC_FACTORS:
                raise ValueError(f"response-surface factors must be numeric: {factor}")
        if self.focal_factor == self.moderator_factor:
            raise ValueError("choose two different response-surface factors")
        if len(set(self.covariates)) != len(self.covariates):
            raise ValueError("covariates must be unique")
        if any(name not in NUMERIC_FACTORS | CATEGORICAL_FACTORS for name in self.covariates):
            raise ValueError("one or more covariates are not in the canonical flexure schema")
        if {self.focal_factor, self.moderator_factor} & set(self.covariates):
            raise ValueError("response-surface factors must not be repeated as covariates")
        if "print_run_id" in self.covariates:
            raise ValueError("print batch is controlled through its dedicated fixed-effect option")
        return self
