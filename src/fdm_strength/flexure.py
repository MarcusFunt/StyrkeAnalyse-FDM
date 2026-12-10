"""Versioned, acquisition-order reduction for generic three-point bend coupons."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from math import isclose, isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, model_validator

from fdm_strength.analytical import three_point_bend_modulus_mpa, three_point_bend_stress_mpa

REDUCER_VERSION = "1.4.0"
MAX_SOURCE_BYTES = 24 * 1024**2
MAX_SAMPLES = 500_000
CHORD_STRAINS = (0.0005, 0.0025)
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Nonnegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Row = Annotated[int, Field(ge=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CsvFormat(Record):
    encoding: Literal["utf-8-sig", "cp1252"] = "utf-8-sig"
    delimiter: Literal[",", ";", "\t"]
    decimal: Literal[".", ","]
    header_line: Row = 1
    unit_row: Row | None = None
    time_column: Text
    time_unit: Literal["s", "ms"]
    force_column: Text
    force_unit: Literal["N", "kN"]
    compression: Literal["positive", "negative"]
    direct_column: Text | None = None
    crosshead_column: Text | None = None
    displacement_unit: Literal["mm", "um", "cm"]
    downward: Literal["positive", "negative"]

    @model_validator(mode="after")
    def distinct_columns(self) -> CsvFormat:
        names = [self.time_column, self.force_column, self.direct_column, self.crosshead_column]
        mapped = [name for name in names if name is not None]
        if len(set(mapped)) != len(mapped):
            raise ValueError("mapped channels must use distinct source columns")
        if self.unit_row is not None and self.unit_row != self.header_line + 1:
            raise ValueError("the declared unit row must immediately follow the header row")
        return self


class PublishedSource(Record):
    citation: Text
    dataset_uri: HttpUrl
    record_id: Text
    license_status: Literal["verified", "unverified", "unknown"]
    license_identifier: Text | None = None

    @model_validator(mode="after")
    def verified_license_has_identifier(self) -> PublishedSource:
        if self.license_status == "verified" and self.license_identifier is None:
            raise ValueError("a verified dataset license requires its license identifier")
        return self


class Machine(Record):
    instrument_id: Text
    fixture_id: Text
    displacement_method: Literal["direct", "corrected_crosshead", "force_only", "published_export"]
    displacement_reference: Text
    force_calibration_id: Text | None = None
    force_min_n: Nonnegative | None = None
    force_max_n: Positive | None = None
    displacement_calibration_id: Text | None = None
    displacement_change_accuracy_mm: Positive | None = None
    endpoint_deflection_verified: bool = False
    compliance_mm_per_n: Nonnegative | None = None
    compliance_calibration_id: Text | None = None
    compliance_residual_mm: Nonnegative | None = None
    sample_rate_hz: Positive | None = None
    filter_description: Text | None = None
    sampling_evidence_id: Text | None = None
    peak_validation_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = (
        None
    )
    peak_validation_reference_instrument: Text | None = None
    peak_validation_scope: Text | None = None
    peak_validation_reviewer: Text | None = None
    peak_validation_trials: Annotated[int, Field(ge=2)] | None = None
    peak_validation_limit_n: Positive | None = None
    peak_validation_max_error_n: Nonnegative | None = None

    @model_validator(mode="after")
    def force_range(self) -> Machine:
        if (self.force_min_n is None) != (self.force_max_n is None):
            raise ValueError("provide both force range bounds")
        if self.force_min_n is not None and self.force_max_n <= self.force_min_n:
            raise ValueError("force_max_n must exceed force_min_n")
        return self


class Window(Record):
    contact_row: Row
    origin_row: Row
    loading_start_row: Row
    loading_end_row: Row
    stop_reason: Literal[
        "break",
        "conventional_deflection",
        "operator_stop",
        "travel_limit",
        "force_limit",
        "unload",
        "acquisition_ended",
        "rig_fault",
    ]
    tare_row: Row | None = None
    toe_offset_mm: Annotated[float, Field(allow_inf_nan=False)] = 0.0
    toe_method: Text | None = None
    max_gap_s: Positive
    displacement_tolerance_mm: Nonnegative = 0.0
    force_drop_n: Positive
    max_chord_residual_fraction: Annotated[float, Field(gt=0, lt=1)]
    max_chord_error_fraction: Annotated[float, Field(gt=0, lt=1)]

    @model_validator(mode="after")
    def ordered_rows(self) -> Window:
        if (
            not self.contact_row
            <= self.origin_row
            <= self.loading_start_row
            <= self.loading_end_row
        ):
            raise ValueError("contact, origin and valid loading bounds must be in order")
        if self.tare_row is not None and self.tare_row >= self.contact_row:
            raise ValueError("electronic tare row must precede physical contact")
        if self.toe_offset_mm and self.toe_method is None:
            raise ValueError("record the method when applying a toe correction")
        return self


class MaterialEvent(Record):
    event_id: Text
    row: Row
    mode: Text
    location: Text
    evidence_id: Text


class FlexureParameters(Record):
    schema_version: Literal[1]
    test_type: Literal["flexural"]
    source_origin: Literal["synthetic", "laboratory", "published"]
    campaign_id: Text
    raw_run_id: Text
    specimen_id: Text
    print_run_id: Text
    configuration_id: Text
    orientation: Literal["flat", "upright", "unknown"]
    profile: Literal["dense", "sparse", "span_diagnostic", "unknown"]
    protocol_id: Text
    protocol_version: Text
    width_mm: Positive
    depth_mm: Positive
    span_mm: Positive
    rate_mm_min: Positive
    specimen_record_id: Text
    geometry_basis: Literal["measured", "publication_reported", "inferred"] | None = None
    geometry_evidence_id: Text | None = None
    evidence_type: Literal["raw_measurement", "digitized_trace"] = "raw_measurement"
    study_id: Text | None = None
    group_id: Text | None = None
    material_form: Literal[
        "solid_fdm", "modified_pla", "injection_moulded", "lattice", "other", "unknown"
    ] = "unknown"
    material_name: Text | None = None
    material_batch_id: Text | None = None
    nozzle_diameter_mm: Positive | None = None
    layer_height_mm: Positive | None = None
    infill_percent: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)] | None = None
    infill_pattern: Text | None = None
    wall_count: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    top_layers: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    bottom_layers: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    nozzle_temperature_c: Annotated[float, Field(allow_inf_nan=False)] | None = None
    bed_temperature_c: Annotated[float, Field(allow_inf_nan=False)] | None = None
    print_speed_mm_s: Positive | None = None
    conditioning_id: Text | None = None
    conditioning_temperature_c: Annotated[float, Field(allow_inf_nan=False)] | None = None
    conditioning_relative_humidity_pct: (
        Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)] | None
    ) = None
    conditioning_duration_hours: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    source_location: Text | None = None
    source_record_id: Text | None = None
    published_source: PublishedSource | None = None
    csv: CsvFormat
    machine: Machine
    window: Window
    break_event: MaterialEvent | None = None
    peak_event: MaterialEvent | None = None
    exclusion_reason: Text | None = None

    @model_validator(mode="after")
    def compatible_inputs(self) -> FlexureParameters:
        method = self.machine.displacement_method
        if method == "direct" and self.csv.direct_column is None:
            raise ValueError("direct displacement requires an explicitly mapped midspan channel")
        if method == "corrected_crosshead" and self.csv.crosshead_column is None:
            raise ValueError("corrected crosshead requires an explicitly mapped crosshead channel")
        if method == "published_export":
            if self.source_origin != "published":
                raise ValueError("published_export is only valid for published source data")
            if self.csv.direct_column is None:
                raise ValueError(
                    "published_export requires an explicitly mapped source displacement column"
                )
        if self.source_origin == "published":
            if self.published_source is None:
                raise ValueError("published source citation and dataset record are required")
            if self.geometry_basis is None:
                raise ValueError("published source geometry basis is required")
            if self.geometry_evidence_id is None:
                raise ValueError("published source geometry evidence is required")
            if method not in ("published_export", "force_only"):
                raise ValueError("published displacement must use the published_export method")
        elif self.published_source is not None:
            raise ValueError("published source metadata is only valid for published data")
        if self.source_origin != "published" and (
            self.orientation == "unknown" or self.profile == "unknown"
        ):
            raise ValueError("unknown orientation or profile is only valid for published data")
        for event in (self.break_event, self.peak_event):
            if event and not (
                self.window.loading_start_row <= event.row <= self.window.loading_end_row
            ):
                raise ValueError(
                    "material event force row must be inside the declared loading window"
                )
        if self.break_event and self.peak_event and self.break_event.row < self.peak_event.row:
            raise ValueError("material peak cannot follow the documented break")
        if self.window.stop_reason == "break" and self.break_event is None:
            raise ValueError("break stop requires a documented break event")
        return self


def validate_flexure_parameters(parameters: dict) -> FlexureParameters:
    return FlexureParameters.model_validate(parameters)


PEAK_DEPENDENT_METRICS = frozenset(
    ("peak_force_n", "peak_moment_n_mm", "peak_nominal_stress_mpa", "flexural_strength_mpa")
)


def peak_capture_assessment(parameters: dict) -> str:
    """Classify declared evidence; this does not authenticate or inspect the referenced report."""
    if parameters.get("source_origin") == "synthetic" and not str(
        parameters.get("source_location") or ""
    ).startswith("rig-capture SHA-256 "):
        return "synthetic"
    machine = parameters.get("machine")
    if not isinstance(machine, dict):
        return "unverified"
    for key in (
        "sampling_evidence_id",
        "peak_validation_reference_instrument",
        "peak_validation_scope",
        "peak_validation_reviewer",
    ):
        if not isinstance(machine.get(key), str) or not machine[key].strip():
            return "unverified"
    digest = machine.get("peak_validation_sha256")
    trials = machine.get("peak_validation_trials")
    limit = machine.get("peak_validation_limit_n")
    error = machine.get("peak_validation_max_error_n")
    if (
        not isinstance(digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", digest) is None
        or type(trials) is not int
        or trials < 2
        or type(limit) not in (int, float)
        or type(error) not in (int, float)
        or not isfinite(limit)
        or not isfinite(error)
        or not 0 <= error <= limit
        or limit <= 0
    ):
        return "unverified"
    return "attested"


def measurement_setup(metadata: dict) -> dict:
    machine = metadata["machine"]
    return {
        "span_mm": metadata["span_mm"],
        **{
            field: machine[field]
            for field in (
                "instrument_id",
                "fixture_id",
                "displacement_method",
                "displacement_reference",
            )
        },
    }


@dataclass
class Sample:
    row: int
    time_s: float | None
    force_n: float | None
    direct_mm: float | None
    crosshead_mm: float | None

    def channel(self, method: str) -> float | None:
        if method in ("direct", "published_export"):
            return self.direct_mm
        if method == "corrected_crosshead":
            return self.crosshead_mm
        return None


def _parse_source(
    source: bytes, settings: CsvFormat, *, allow_time_ties: bool = False
) -> list[Sample]:
    if len(source) > MAX_SOURCE_BYTES:
        raise ValueError(f"flexure source exceeds {MAX_SOURCE_BYTES} bytes")
    stream = io.StringIO(source.decode(settings.encoding), newline="")
    for _ in range(settings.header_line - 1):
        if not stream.readline():
            raise ValueError("declared header lies beyond the file")
    reader = csv.reader(stream, delimiter=settings.delimiter, strict=True)
    try:
        headings = [column.strip() for column in next(reader, [])]
        if not headings or len(headings) != len(set(headings)):
            raise ValueError("source requires distinct column headings at the declared header")
        previous_time = None
        names = (
            settings.time_column,
            settings.force_column,
            settings.direct_column,
            settings.crosshead_column,
        )
        indices = [headings.index(name) if name is not None else None for name in names]
        if settings.unit_row is not None:
            unit_row_number = settings.header_line + reader.line_num
            unit_values = next(reader, None)
            if unit_row_number != settings.unit_row or unit_values is None:
                raise ValueError("declared unit row is missing from the source")
            if len(unit_values) != len(headings):
                raise ValueError(
                    f"CSV unit row {settings.unit_row} has the wrong number of columns"
                )
            expected_units = {
                indices[0]: settings.time_unit,
                indices[1]: settings.force_unit,
                indices[2]: settings.displacement_unit,
                indices[3]: settings.displacement_unit,
            }
            for index, expected in expected_units.items():
                if index is None:
                    continue
                actual = unit_values[index].strip().casefold()
                if actual != expected.casefold():
                    raise ValueError(
                        f"CSV unit row {settings.unit_row} has {actual!r} for "
                        f"{headings[index]!r}; expected {expected!r}"
                    )
        force_scale = 1000 if settings.force_unit == "kN" else 1
        force_scale *= -1 if settings.compression == "negative" else 1
        displacement_scale = {"um": 0.001, "mm": 1, "cm": 10}[settings.displacement_unit]
        displacement_scale *= -1 if settings.downward == "negative" else 1
        scales = (
            0.001 if settings.time_unit == "ms" else 1,
            force_scale,
            displacement_scale,
            displacement_scale,
        )
        decimal = re.escape(settings.decimal)
        pattern = re.compile(rf"[+-]?(?:\d+(?:{decimal}\d*)?|{decimal}\d+)(?:[eE][+-]?\d+)?")
        samples = []
        while len(samples) <= MAX_SAMPLES:
            row = settings.header_line + reader.line_num
            values = next(reader, None)
            if values is None:
                return samples
            if not values or all(not value.strip() for value in values):
                continue
            if len(values) != len(headings):
                raise ValueError(f"CSV row {row} has the wrong number of columns")
            normalized = []
            for index, scale in zip(indices, scales):
                value = "" if index is None else values[index].strip()
                number = (
                    float(value.replace(settings.decimal, ".")) * scale
                    if pattern.fullmatch(value)
                    else None
                )
                normalized.append(number if number is not None and isfinite(number) else None)
            time_s = normalized[0]
            if time_s is not None:
                if previous_time is not None and (
                    time_s < previous_time or (not allow_time_ties and time_s == previous_time)
                ):
                    raise ValueError(f"timestamps must increase in acquisition order at row {row}")
                previous_time = time_s
            samples.append(Sample(row, *normalized))
    except csv.Error as error:
        raise ValueError(f"invalid native CSV: {error}") from error
    raise ValueError(f"flexure source exceeds {MAX_SAMPLES} samples")


def _result_metric(unit: str, value=None, *, rows=(), reason=None) -> dict:
    return {"value": value, "unit": unit, "rows": list(rows), "reason": reason}


METRIC_UNITS = {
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


def _crossing(trace: list[dict], target: float) -> tuple[int, float, tuple[int, ...]] | None:
    """Return the first observed upward crossing and its original source rows."""
    for i, point in enumerate(trace):
        d = point["deflection_mm"]
        if not i or d is None or point["force_n"] is None or point["time_s"] is None:
            continue
        previous = trace[i - 1]
        before = previous["deflection_mm"]
        if (
            before is None
            or before >= min(d, target)
            or isclose(before, target, rel_tol=1e-12, abs_tol=1e-12)
        ):
            continue
        if isclose(d, target, rel_tol=1e-12, abs_tol=1e-12):
            return i, point["force_n"], (point["row"],)
        force = previous["force_n"]
        if d > target and force is not None:
            value = force + (point["force_n"] - force) * (target - before) / (d - before)
            return i, value, (previous["row"], point["row"])
    return None


def _gap(trace: list[dict], max_gap_s: float, *, deflection: bool = False) -> bool:
    required = ["time_s", "force_n"] + (["deflection_mm"] if deflection else [])
    return any(point[key] is None for point in trace for key in required) or any(
        right["time_s"] - left["time_s"] > max_gap_s for left, right in zip(trace, trace[1:])
    )


def _within_force_range(force: float, settings: FlexureParameters) -> bool:
    machine = settings.machine
    if settings.source_origin == "laboratory" and (
        not machine.force_calibration_id or machine.force_min_n is None
    ):
        return False
    return machine.force_min_n is None or machine.force_min_n <= force <= machine.force_max_n


def _displacement_status(settings: FlexureParameters) -> str | None:
    machine = settings.machine
    method = machine.displacement_method
    if method == "force_only":
        return "force_only"
    if method == "corrected_crosshead" and (
        machine.compliance_calibration_id is None
        or machine.compliance_mm_per_n is None
        or machine.compliance_residual_mm is None
    ):
        return "missing_fixture_compliance_evidence"
    if settings.source_origin == "laboratory" and not machine.displacement_calibration_id:
        return "missing_displacement_calibration"
    return None


def _normalise(
    source: bytes, settings: FlexureParameters, *, verified_rig_capture: bool = False
) -> tuple[list[dict], dict, str | None]:
    samples = _parse_source(
        source,
        settings.csv,
        allow_time_ties=verified_rig_capture
        and settings.machine.displacement_method == "force_only",
    )
    rows = {sample.row: sample for sample in samples}
    window, machine = settings.window, settings.machine
    try:
        origin = rows[window.origin_row]
        contact = rows[window.contact_row]
        rows[window.loading_start_row], rows[window.loading_end_row]
        tare = rows[window.tare_row] if window.tare_row is not None else None
        for event in (settings.break_event, settings.peak_event):
            if event:
                rows[event.row]
    except KeyError as error:
        raise ValueError(f"declared source row {error.args[0]} is missing") from error
    tare_force = 0.0 if tare is None else tare.force_n
    if tare_force is None:
        raise ValueError("declared tare has no usable force sample")
    method = machine.displacement_method
    displacement_status = _displacement_status(settings)
    origin_displacement = origin.channel(method)
    if displacement_status is None and (origin_displacement is None or origin.force_n is None):
        displacement_status = "missing_deflection_origin"
    trace = []
    for sample in samples:
        force = None if sample.force_n is None else sample.force_n - tare_force
        raw_displacement = sample.channel(method)
        deflection = None
        if displacement_status is None and raw_displacement is not None:
            deflection = raw_displacement - origin_displacement - window.toe_offset_mm
            if method == "corrected_crosshead":
                deflection = (
                    None
                    if sample.force_n is None
                    else (
                        deflection - machine.compliance_mm_per_n * (sample.force_n - origin.force_n)
                    )
                )
        if force is not None and not isfinite(force):
            raise ValueError(f"normalised force is outside finite range at row {sample.row}")
        if deflection is not None and not isfinite(deflection):
            raise ValueError(f"normalised displacement is outside finite range at row {sample.row}")
        trace.append(
            {
                "row": sample.row,
                "time_s": sample.time_s,
                "force_n": force,
                "signed_force_before_tare_n": sample.force_n,
                "deflection_mm": deflection,
                "direct_mm": sample.direct_mm,
                "crosshead_mm": sample.crosshead_mm,
            }
        )
    zero = {
        "tare_row": window.tare_row,
        "tare_force_n": tare_force,
        "tare_time_s": tare.time_s if tare else None,
        "contact_row": contact.row,
        "contact_time_s": contact.time_s,
        "contact_force_n": None if contact.force_n is None else contact.force_n - tare_force,
        "origin_row": origin.row,
        "origin_time_s": origin.time_s,
        "origin_channel_mm": origin_displacement,
    }
    return trace, zero, displacement_status


def _chord(
    trace: list[dict],
    settings: FlexureParameters,
    targets: tuple[float, float],
    status: str | None,
    metrics: dict,
) -> None:
    keys = ("slope_n_per_mm", "rigidity_n_mm2", "modulus_mpa")
    if status is None:
        status = _measure_chord(trace, settings, targets, metrics)
    if status is not None:
        for key in keys:
            metrics[key]["reason"] = status


def _measure_chord(
    trace: list[dict], settings: FlexureParameters, targets: tuple[float, float], metrics: dict
) -> str | None:
    d1, d2 = targets
    first, last = (_crossing(trace, d) for d in targets)
    window, machine = settings.window, settings.machine
    if first is None:
        candidate = next(
            (
                index
                for index, point in enumerate(trace)
                if point["deflection_mm"] is not None and point["deflection_mm"] >= d1
            ),
            None,
        )
        if candidate is not None and _gap(
            trace[: candidate + 1], window.max_gap_s, deflection=True
        ):
            return "missing_or_interrupted_chord_samples"
        return "chord_not_covered"
    if last is None:
        candidate = next(
            (
                index
                for index, point in enumerate(trace)
                if point["deflection_mm"] is not None and point["deflection_mm"] >= d2
            ),
            None,
        )
        if candidate is not None and _gap(
            trace[: candidate + 1], window.max_gap_s, deflection=True
        ):
            return "missing_or_interrupted_chord_samples"
        return "chord_not_covered"
    if last[0] < first[0]:
        return "chord_not_covered"
    start, f1, rows1 = first
    end, f2, rows2 = last
    # The crossing index points at its current sample for both exact and
    # interpolated hits. Always retain its predecessor for validation, while
    # keeping the metric row references limited to the reported crossing rows.
    support = trace[max(0, start - 1) : end + 1]
    if _gap(trace[: start + 1], window.max_gap_s, deflection=True) or _gap(
        support, window.max_gap_s, deflection=True
    ):
        return "missing_or_interrupted_chord_samples"
    # Check acquisition order over the chord itself. A later unload is irrelevant.
    highest = support[0]["deflection_mm"]
    for point in support[1:]:
        d = point["deflection_mm"]
        if highest - d > window.displacement_tolerance_mm:
            return "displacement_reversal_in_chord"
        highest = max(highest, d)
    if f2 <= f1:
        return "nonpositive_chord"
    crossing_rows = set(rows1 + rows2)
    force_evidence = [
        point
        for point in support
        if point["row"] in crossing_rows or d1 <= point["deflection_mm"] <= d2
    ]
    if not all(_within_force_range(point["force_n"], settings) for point in force_evidence):
        return "chord_force_outside_verified_range"
    interior = [point for point in support if d1 + 1e-12 < point["deflection_mm"] < d2 - 1e-12]
    if not interior:
        return "insufficient_independent_chord_samples"
    span = d2 - d1
    error = machine.displacement_change_accuracy_mm
    if error is None and settings.source_origin == "laboratory":
        return "missing_installed_displacement_accuracy"
    if error is not None:
        # Compare as declared decimal measurements. Subtracting the binary
        # chord targets can round the inclusive boundary down.
        total_error = Decimal(str(error)) + Decimal(str(machine.compliance_residual_mm or 0))
        length = Decimal(str(settings.span_mm))
        depth = Decimal(str(settings.depth_mm))
        error_fraction = Decimal(str(window.max_chord_error_fraction))
        low_strain, high_strain = (Decimal(str(strain)) for strain in CHORD_STRAINS)
        if total_error * 6 * depth > (high_strain - low_strain) * length**2 * error_fraction:
            return "installed_displacement_error_exceeds_chord_budget"
    slope = (f2 - f1) / span
    for point in support:
        d = point["deflection_mm"]
        if d1 <= d <= d2:
            if abs(point["force_n"] - (f1 + slope * (d - d1))) > (
                window.max_chord_residual_fraction * (f2 - f1)
            ):
                return "chord_nonlinear_or_unstable"
    length, width, depth = settings.span_mm, settings.width_mm, settings.depth_mm
    for key, value in (
        ("slope_n_per_mm", slope),
        ("rigidity_n_mm2", slope * length**3 / 48),
        ("modulus_mpa", three_point_bend_modulus_mpa(slope, length, width, depth)),
    ):
        metrics[key] = _result_metric(METRIC_UNITS[key], value, rows=(*rows1, *rows2))
    return None


def _record_force(
    metrics: dict, prefix: str, force: float, rows: tuple[int, ...], settings: FlexureParameters
) -> None:
    stress = (
        0.0
        if force == 0
        else three_point_bend_stress_mpa(
            force, settings.span_mm, settings.width_mm, settings.depth_mm
        )
    )
    stress_key = f"{prefix}_{'nominal_' if prefix == 'peak' else ''}stress_mpa"
    metrics[f"{prefix}_force_n"] = _result_metric("N", force, rows=rows)
    metrics[stress_key] = _result_metric("MPa", stress, rows=rows)
    metrics[f"{prefix}_moment_n_mm"] = _result_metric(
        "N·mm", force * settings.span_mm / 4, rows=rows
    )


def _qualify_peak(
    loading: list[dict],
    history: list[dict],
    settings: FlexureParameters,
    conventional_mm: float,
) -> dict:
    window, event = settings.window, settings.break_event
    if window.stop_reason == "unload":
        return _result_metric("MPa", reason="material_peak_not_confirmed")

    observed = [
        point
        for point in loading
        if (point["force_n"] is not None and point["time_s"] is not None and point["force_n"] >= 0)
    ]
    candidate = max(observed, key=lambda point: point["force_n"], default=None)
    if candidate is None or candidate["deflection_mm"] is None:
        return _result_metric("MPa", reason="incomplete_peak_force_or_deflection")

    # Establish the first limit crossing from the declared origin, not from the
    # user-selected loading slice. Missing or sparse samples cannot prove that
    # no earlier exceedance occurred.
    crossing = _crossing(history, conventional_mm)
    if crossing is None:
        coordinates_missing = any(
            point["time_s"] is None or point["deflection_mm"] is None for point in history
        )
        sampling_gap = any(
            left["time_s"] is not None
            and right["time_s"] is not None
            and right["time_s"] - left["time_s"] > window.max_gap_s
            for left, right in zip(history, history[1:])
        )
        limit_reached = any(
            point["deflection_mm"] is not None and point["deflection_mm"] >= conventional_mm - 1e-12
            for point in history
        )
        force_gap_near_limit = limit_reached and _gap(history, window.max_gap_s, deflection=True)
        if coordinates_missing or sampling_gap or force_gap_near_limit:
            return _result_metric("MPa", reason="missing_or_interrupted_conventional_samples")
        limit_row = None
    else:
        crossing_index = crossing[0]
        if _gap(history[: crossing_index + 1], window.max_gap_s, deflection=True):
            return _result_metric("MPa", reason="missing_or_interrupted_conventional_samples")
        limit_row = history[crossing_index]["row"]

    force, row = candidate["force_n"], candidate["row"]
    if (
        (limit_row is not None and row > limit_row)
        or candidate["deflection_mm"] < 0
        or candidate["deflection_mm"] > conventional_mm + 1e-12
    ):
        return _result_metric("MPa", reason="peak_outside_verified_deflection_limit")

    # Evidence after the limit is not needed to qualify a peak that occurred
    # before it. Keep the existing gap and event rules through the first limit
    # bracket, or through the selected window when no limit was reached.
    qualification_end = limit_row or (loading[-1]["row"] if loading else row)
    eligible = [point for point in loading if point["row"] <= qualification_end]
    if _gap(eligible, window.max_gap_s, deflection=True):
        return _result_metric("MPa", reason="incomplete_peak_force_or_deflection")
    if force <= 0 or not _within_force_range(force, settings):
        return _result_metric("MPa", reason="peak_force_outside_verified_range")
    if peak_capture_assessment(settings.model_dump(mode="json")) == "unverified":
        return _result_metric("MPa", reason="peak_capture_unverified")
    after = [point for point in eligible if point["row"] > row]
    documented_drop = (
        settings.peak_event is not None
        and settings.peak_event.row == row
        and len(after) >= 2
        and all(
            0 <= point["force_n"] <= force - window.force_drop_n
            and _within_force_range(point["force_n"], settings)
            for point in after[-2:]
        )
    )
    documented_break = (
        event is not None
        and bool(eligible)
        and eligible[-1]["row"] == event.row
        and _within_force_range(eligible[-1]["force_n"], settings)
    )
    if not (documented_drop or documented_break):
        return _result_metric("MPa", reason="material_peak_not_confirmed")
    stress = three_point_bend_stress_mpa(
        force, settings.span_mm, settings.width_mm, settings.depth_mm
    )
    return _result_metric("MPa", stress, rows=(row,))


def _endpoints(
    loading: list[dict],
    material_loading: list[dict],
    strength_history: list[dict],
    settings: FlexureParameters,
    metrics: dict,
    conventional_mm: float,
    displacement_status: str | None,
) -> dict:
    window = settings.window
    observed = [
        point
        for point in loading
        if point["force_n"] is not None and point["time_s"] is not None and point["force_n"] >= 0
    ]
    peak = max(observed, key=lambda point: point["force_n"], default=None)
    gap = _gap(loading, window.max_gap_s)
    if peak and _within_force_range(peak["force_n"], settings):
        _record_force(metrics, "peak", peak["force_n"], (peak["row"],), settings)
        if gap:
            for key in ("peak_force_n", "peak_moment_n_mm", "peak_nominal_stress_mpa"):
                metrics[key]["reason"] = "observed_samples_only_incomplete_loading"
        elif peak_capture_assessment(settings.model_dump(mode="json")) == "unverified":
            for key in ("peak_force_n", "peak_moment_n_mm", "peak_nominal_stress_mpa"):
                metrics[key]["reason"] = "peak_capture_unverified"
    else:
        for key in ("peak_force_n", "peak_moment_n_mm", "peak_nominal_stress_mpa"):
            metrics[key]["reason"] = "missing_peak_or_force_outside_verified_range"
    event = settings.break_event
    break_point = None
    if event:
        break_point = next((point for point in loading if point["row"] == event.row), None)
        point = next((point for point in observed if point["row"] == event.row), None)
        if point is not None and _within_force_range(point["force_n"], settings):
            _record_force(metrics, "break", point["force_n"], (point["row"],), settings)
        else:
            for key in ("break_force_n", "break_stress_mpa", "break_moment_n_mm"):
                metrics[key]["reason"] = "break_row_has_no_valid_force"
    deflection_verified = (
        settings.source_origin != "published"
        and displacement_status is None
        and (settings.machine.endpoint_deflection_verified or settings.source_origin == "synthetic")
    )
    conventional = _crossing(material_loading, conventional_mm) if deflection_verified else None
    conventional_reason = displacement_status or "endpoint_deflection_unverified"
    if deflection_verified:
        conventional_reason = "endpoint_not_observed"
    if conventional is not None:
        index, force, rows = conventional
        if _gap(material_loading[: index + 1], window.max_gap_s, deflection=True):
            conventional_reason = "missing_or_interrupted_conventional_samples"
        elif any(
            point["force_n"] < 0 or not _within_force_range(point["force_n"], settings)
            for point in material_loading[index + 1 - len(rows) : index + 1]
        ):
            conventional_reason = "conventional_force_outside_verified_range"
        else:
            _record_force(metrics, "conventional", force, rows, settings)
            conventional_reason = None
    if conventional_reason:
        for key in ("conventional_force_n", "conventional_stress_mpa", "conventional_moment_n_mm"):
            metrics[key]["reason"] = conventional_reason
    if settings.source_origin == "published":
        strength = _result_metric("MPa", reason="published_data_not_eligible_for_project_strength")
    elif deflection_verified:
        strength = _qualify_peak(material_loading, strength_history, settings, conventional_mm)
    else:
        strength = _result_metric(
            "MPa", reason=displacement_status or "endpoint_deflection_unverified"
        )
    metrics["flexural_strength_mpa"] = strength
    return {
        "stop_reason": window.stop_reason,
        "observed_peak_row": peak["row"] if peak else None,
        "observed_peak_time_s": peak["time_s"] if peak else None,
        "loading_has_gap": gap,
        "break_time_s": break_point["time_s"] if break_point else None,
        "qualified_strength_row": strength["rows"][0] if strength["rows"] else None,
    }


def reduce_flexure(source: bytes, parameters: dict, *, verified_rig_capture: bool = False) -> dict:
    """Reduce a sealed native CSV and declared metadata into independent flexure metrics."""
    settings = validate_flexure_parameters(parameters)
    trace, zero, displacement_status = _normalise(
        source, settings, verified_rig_capture=verified_rig_capture
    )
    window = settings.window
    loading = [
        point
        for point in trace
        if window.loading_start_row <= point["row"] <= window.loading_end_row
    ]
    chord_targets = tuple(
        strain * settings.span_mm**2 / (6 * settings.depth_mm) for strain in CHORD_STRAINS
    )
    conventional_mm = 1.5 * settings.depth_mm
    metrics = {
        key: _result_metric(unit, reason="endpoint_not_observed")
        for key, unit in METRIC_UNITS.items()
    }
    excluded = settings.exclusion_reason or (
        "rig_fault" if window.stop_reason == "rig_fault" else None
    )
    endpoints = {"stop_reason": window.stop_reason}
    if excluded:
        for metric in metrics.values():
            metric["reason"] = excluded
    else:
        material_end = settings.break_event.row if settings.break_event else window.loading_end_row
        material_loading = [point for point in loading if point["row"] <= material_end]
        strength_history = [
            point for point in trace if window.origin_row <= point["row"] <= material_end
        ]
        endpoints = _endpoints(
            loading,
            material_loading,
            strength_history,
            settings,
            metrics,
            conventional_mm,
            displacement_status,
        )
        _chord(material_loading, settings, chord_targets, displacement_status, metrics)
    metadata = settings.model_dump(mode="json")
    raw_sha256 = hashlib.sha256(source).hexdigest()
    identity = canonical_json([REDUCER_VERSION, raw_sha256, metadata])
    return {
        "schema_version": 1,
        "operation": "flexural",
        "reducer_version": REDUCER_VERSION,
        "processing_id": hashlib.sha256(identity).hexdigest(),
        "raw_sha256": raw_sha256,
        "metadata": metadata,
        "trace": trace,
        "metrics": metrics,
        "zero": zero,
        "endpoints": endpoints,
        "chord_targets_mm": list(chord_targets),
        "conventional_target_mm": conventional_mm,
        "exclusion_reason": excluded,
        "quality_flags": [
            flag
            for flag in (
                displacement_status,
                "peak_capture_unverified"
                if peak_capture_assessment(metadata) == "unverified"
                else None,
                "peak_capture_validation_attested"
                if peak_capture_assessment(metadata) == "attested"
                else None,
                "sparse_gross_section_nominal_stress" if settings.profile == "sparse" else None,
                "published_reference_not_project_validation"
                if settings.source_origin == "published"
                else None,
                "published_displacement_not_project_calibrated"
                if settings.machine.displacement_method == "published_export"
                else None,
                "published_license_unverified"
                if settings.source_origin == "published"
                and settings.published_source.license_status != "verified"
                else None,
                "published_geometry_reported"
                if settings.source_origin == "published"
                and settings.geometry_basis == "publication_reported"
                else None,
                "published_geometry_inferred"
                if settings.source_origin == "published" and settings.geometry_basis == "inferred"
                else None,
                "published_orientation_unknown"
                if settings.source_origin == "published" and settings.orientation == "unknown"
                else None,
                "published_profile_unknown"
                if settings.source_origin == "published" and settings.profile == "unknown"
                else None,
            )
            if flag
        ],
    }


def canonical_json(value: object) -> bytes:
    return (
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        )
        + "\n"
    ).encode()
