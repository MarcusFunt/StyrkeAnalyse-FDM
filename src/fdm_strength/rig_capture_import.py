"""Verify retained protocol-2 acquisition evidence, without deriving missing measurements."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from math import isclose, isfinite
from typing import Any

RIG_CAPTURE_MEDIA_TYPE = "application/vnd.styrkeanalyse.rig-capture+json"
RIG_CAPTURE_NAME = "rig-capture.json"
MAX_CAPTURE_BYTES = 40 * 1024**2
MAX_COMPACT_TRACE_BYTES = 6 * 1024**2
MAX_CAPTURE_FRAMES = 50_000
COMPACT_COLUMNS = [
    "time_s",
    "device_time_ms",
    "sequence",
    "raw_frame_index",
    "force_total_n_estimate",
]
LOSS_COUNTERS = ("missed", "malformed", "tx_drops", "format_faults", "storage_failures")
UINT32 = (1 << 32) - 1
BOOL_KEYS = (
    "left_new",
    "right_new",
    "left_valid",
    "right_valid",
    "encoder_ok",
    "position_valid",
    "stop_latched",
)
UINT_KEYS = (
    "seq",
    "t_ms",
    "left_t_ms",
    "right_t_ms",
    "left_age_ms",
    "right_age_ms",
    "left_index",
    "right_index",
    "left_faults",
    "right_faults",
    "encoder_t_ms",
    "encoder_reference",
    "tx_dropped",
    "format_faults",
)
INT_RANGES = {
    "left_raw": (-(1 << 23), (1 << 23) - 1),
    "right_raw": (-(1 << 23), (1 << 23) - 1),
    "encoder_raw": (0, 4095),
    "encoder_status": (-1, 255),
    "encoder_delta_counts": (-(1 << 31), (1 << 31) - 1),
}


def is_standalone_rig_trace(source: bytes, csv_settings: dict) -> bool:
    """Recognize the exported v2/v3 headers without trusting user metadata."""
    try:
        stream = io.StringIO(source.decode(csv_settings["encoding"]), newline="")
        for _ in range(csv_settings["header_line"] - 1):
            if not stream.readline():
                return False
        reader = csv.reader(stream, delimiter=csv_settings["delimiter"], strict=True)
        headings = {field.strip() for field in next(reader, [])}
    except (UnicodeDecodeError, csv.Error):
        # The normal CSV parser supplies the actionable format error.
        return False
    return {"time_s", "device_time_ms", "sequence", "force_total_n_estimate"} <= headings and bool(
        {"raw_frame_index", "raw_json"} & headings
    )


def _integer(value: object, lower: int = 0, upper: int = UINT32) -> bool:
    return type(value) is int and lower <= value <= upper


def _finite(value: object) -> bool:
    return type(value) in (float, int) and abs(value) <= 1.7976931348623157e308


def _sample(line: Any) -> bool:
    if not isinstance(line, dict) or line.get("type") != "sample":
        return False
    if not all(type(line.get(key)) is bool for key in BOOL_KEYS):
        return False
    if not all(_integer(line.get(key)) for key in UINT_KEYS):
        return False
    if not all(_integer(line.get(key), *bounds) for key, bounds in INT_RANGES.items()):
        return False
    if line["position_valid"] and not line["encoder_ok"]:
        return False
    if line["encoder_ok"] and (line["encoder_status"] & 0x38) != 0x20:
        return False
    limit_keys = ("lower_endstop_open", "lower_endstop_stable", "lower_endstop_edges")
    return not any(key in line for key in limit_keys) or (
        type(line.get(limit_keys[0])) is bool
        and type(line.get(limit_keys[1])) is bool
        and _integer(line.get(limit_keys[2]))
    )


def _strict_force(sample: dict, calibrations: dict, zero: dict, skew: int) -> float | None:
    if abs(sample["left_age_ms"] - sample["right_age_ms"]) > skew:
        return None
    if not (sample["left_new"] or sample["right_new"]):
        return None
    values = []
    for side in ("left", "right"):
        if (
            not sample[f"{side}_valid"]
            or sample[f"{side}_age_ms"] > 350
            or calibrations[side] is None
            or zero[side] is None
        ):
            return None
        values.append((sample[f"{side}_raw"] - zero[side]) / calibrations[side] * 9.80665)
    total = sum(values)
    return total if isfinite(total) else None


def verify_rig_capture(original: bytes, digest: str, source: bytes, parameters: dict) -> None:
    if not 0 < len(original) <= MAX_CAPTURE_BYTES:
        raise ValueError("Original rig capture must be non-empty and no larger than 40 MiB.")
    if hashlib.sha256(original).hexdigest() != digest:
        raise ValueError("Original rig capture SHA-256 does not match the retained bytes.")
    try:
        bundle = json.loads(original.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as error:
        raise ValueError("Original rig capture is not valid UTF-8 JSON.") from error
    if not isinstance(bundle, dict) or (
        not _integer(bundle.get("schema_version"), 2, 3)
        or bundle.get("experimental_status") != "draft_raw_capture"
        or bundle.get("status") not in ("completed", "incomplete")
        or not isinstance(bundle.get("raw_jsonl"), str)
        or not _integer(bundle.get("frames"))
        or not _integer(bundle.get("frames_committed"), 0, MAX_CAPTURE_FRAMES)
        or type(bundle.get("stored_indices_contiguous")) is not bool
    ):
        raise ValueError("Not a finished protocol-2 Black Pill rig capture bundle.")
    unknown_loss = False
    for key in LOSS_COUNTERS:
        if bundle["schema_version"] == 2 and key not in bundle:
            unknown_loss = True
        elif not _integer(bundle.get(key), upper=(1 << 53) - 1):
            raise ValueError(f"Invalid or missing capture loss counter: {key}.")
    raw = bundle["raw_jsonl"]
    raw_digest = hashlib.sha256(raw.encode()).hexdigest()
    if raw_digest != bundle.get("raw_jsonl_sha256"):
        raise ValueError("Rig capture does not match the retained raw JSONL hash.")
    try:
        context = bundle["context"]
        capture_id = context["id"]
        device_id = context["deviceId"]
        skew = context["pairSkewMs"]
        profile = context["profile"]
        tare = {side: context["zero"][side] for side in ("left", "right")}
        calibration = {
            side: None
            if profile["calibrations"][side] is None
            else profile["calibrations"][side]["countsPerKg"]
            for side in ("left", "right")
        }
        if (
            not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", capture_id)
            or not re.fullmatch(r"[0-9a-f]{24}", device_id)
            or not _integer(skew, 0, 25)
            or any(value is not None and not _finite(value) for value in tare.values())
            or any(
                value is not None and (not _finite(value) or value == 0)
                for value in calibration.values()
            )
        ):
            raise ValueError("invalid calibration, identity or strict skew")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Rig capture lacks valid frozen calibration, tare or strict pairing settings."
        ) from error

    machine, mapping = parameters["machine"], parameters["csv"]
    expected_mapping = {
        "encoding": "utf-8-sig",
        "delimiter": ",",
        "decimal": ".",
        "header_line": 1,
        "unit_row": None,
        "time_column": "time_s",
        "time_unit": "s",
        "force_column": "force_total_n_estimate",
        "force_unit": "N",
        "direct_column": None,
        "crosshead_column": None,
    }
    location = f"rig-capture SHA-256 {digest}; raw JSONL SHA-256 {raw_digest}"
    if (
        parameters["source_origin"] not in ("laboratory", "synthetic")
        or parameters["evidence_type"] != "raw_measurement"
        or parameters["source_record_id"] != capture_id
        or parameters["source_location"] != location
        or machine["instrument_id"] != device_id
        or machine["displacement_method"] != "force_only"
        or machine["displacement_reference"]
        != "Force only; shaft travel is not specimen deflection"
        or any(mapping.get(key) != value for key, value in expected_mapping.items())
    ):
        raise ValueError(
            "Review rig metadata: preserve capture identity and the force-only strict mapping."
        )

    incomplete = (
        bundle["status"] != "completed"
        or not bundle["stored_indices_contiguous"]
        or bundle["frames"] != bundle["frames_committed"]
        or unknown_loss
        or any(bundle.get(key) for key in LOSS_COUNTERS)
    )
    lines = raw.removesuffix("\n").split("\n") if raw else []
    if len(lines) != bundle["frames_committed"]:
        raise ValueError("Committed frame count does not match the retained JSONL.")
    try:
        rows = csv.DictReader(io.StringIO(source.decode("utf-8-sig"), newline=""), strict=True)
        compact = rows.fieldnames == COMPACT_COLUMNS
    except (UnicodeError, csv.Error) as error:
        raise ValueError("Rig capture contains invalid strict CSV values.") from error
    if compact:
        if len(source) > MAX_COMPACT_TRACE_BYTES:
            raise ValueError("The derived strict CSV exceeds the 6 MiB rig analysis limit.")
    else:
        # Keep replay of already sealed v2 runs possible. New imports use a
        # compact projection with explicit frame indices, not duplicated JSON.
        embedded = bundle.get("csv")
        required = (set(COMPACT_COLUMNS) - {"raw_frame_index"}) | {"raw_json"}
        if (
            bundle["schema_version"] != 2
            or not isinstance(embedded, str)
            or embedded.encode() != source
            or not required.issubset(rows.fieldnames or [])
        ):
            raise ValueError("Strict CSV does not match the supported rig analysis format.")
    previous = None
    elapsed = good_loading = 0
    start, end = (parameters["window"][key] for key in ("loading_start_row", "loading_end_row"))
    try:
        for raw_index, line in enumerate(lines):
            try:
                frame = json.loads(line)
            except ValueError:
                frame = None
            if not _sample(frame):
                if not (
                    isinstance(frame, dict)
                    and frame.get("type") == "hello"
                    and frame.get("protocol") == "fdm-loadrig"
                    and frame.get("protocol_version") == 2
                    and frame.get("motion_enabled") is False
                    and frame.get("device_id") == device_id
                    and frame.get("firmware_version") == context.get("firmware")
                ):
                    incomplete = True
                continue
            if previous is not None:
                delta = (frame["t_ms"] - previous["t_ms"]) & UINT32
                seq = (frame["seq"] - previous["seq"]) & UINT32
                if (
                    delta > 10000
                    or not 0 < seq < (1 << 31)
                    or (frame["encoder_reference"] != previous["encoder_reference"])
                ):
                    raise ValueError("Rig capture timing/reference is interrupted.")
                elapsed += delta
                incomplete |= (
                    seq != 1
                    or frame["tx_dropped"] != previous["tx_dropped"]
                    or frame["format_faults"] != previous["format_faults"]
                )
            previous = frame
            row = next(rows, None)
            if (
                row is None
                or None in row
                or not (
                    (
                        row["raw_frame_index"] == str(raw_index)
                        if compact
                        else row["raw_json"] == line
                    )
                    and row["sequence"] == str(frame["seq"])
                    and row["device_time_ms"] == str(frame["t_ms"])
                    and float(row["time_s"]) == elapsed / 1000
                )
            ):
                raise ValueError("Strict CSV rows do not match the retained acquisition order.")
            force = _strict_force(frame, calibration, tare, skew)
            text = row["force_total_n_estimate"]
            if force is None:
                if text != "":
                    raise ValueError("An unpaired rig sample must have a blank total force.")
            elif not text or not isclose(float(text), force, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError("Strict force does not match the frozen calibration and tare.")
            elif start <= rows.line_num <= end:
                good_loading += 1
        if next(rows, None) is not None:
            raise ValueError("Strict CSV has rows without original samples.")
    except (TypeError, OverflowError, csv.Error) as error:
        raise ValueError("Rig capture contains invalid strict CSV values.") from error
    if incomplete and parameters.get("exclusion_reason") != "incomplete_rig_capture":
        raise ValueError(
            "Incomplete rig captures must be explicitly excluded from qualified results."
        )
    if good_loading < 2:
        raise ValueError(
            "Choose loading rows with at least two strict force pairs; do not interpolate."
        )
