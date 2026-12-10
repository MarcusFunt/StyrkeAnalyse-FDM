"""Offline-only compensation of repeatable AS5600 shaft-angle error."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np

COUNTS = 4096
MAX_CLOCK_AGE_MS = 100
MAX_SAMPLE_GAP_MS = 10_000
UINT32_MAX = 0xFFFFFFFF
SCHEMA = "as5600-periodic-angle-v1"
MANIFEST_SCHEMA = "as5600-offline-angle-manifest-v1"
ALGORITHM = "as5600-relative-two-harmonics-v1"
DEVICE_ID = re.compile(r"[0-9a-f]{24}")
FIRMWARE_VERSION = re.compile(r"[0-9a-z.-]{1,32}", re.IGNORECASE | re.ASCII)
SHA256 = re.compile(r"[0-9a-f]{64}")
UNSIGNED_SAMPLE_FIELDS = (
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
BOOLEAN_SAMPLE_FIELDS = (
    "left_new",
    "right_new",
    "left_valid",
    "right_valid",
    "encoder_ok",
    "position_valid",
    "stop_latched",
)


@dataclass(frozen=True)
class Point:
    split: str
    run: str
    direction: str
    raw_count: int
    reference_deg: float
    status: int = 0x20


def wrap_error(degrees):
    return (degrees + 180) % 360 - 180


def magnet_ok(status: int) -> bool:
    # MD=1, ML=0, MH=0; a valid field flag is not an accuracy check.
    return type(status) is int and 0 <= status <= 255 and (status & 0x38) == 0x20


def design(degrees):
    x = np.deg2rad(degrees)
    return np.stack((np.sin(x), np.cos(x), np.sin(2 * x), np.cos(2 * x)), axis=-1)


def metrics(before, after):
    return {
        "before_rms_deg": float(np.sqrt(np.mean(before**2))),
        "after_rms_deg": float(np.sqrt(np.mean(after**2))),
        "before_max_deg": float(np.max(np.abs(before))),
        "after_max_deg": float(np.max(np.abs(after))),
    }


def _correction_limit(coefficients):
    a, b, c, d = coefficients
    return (math.hypot(a, b) + 2 * math.hypot(c, d)) * math.pi / 180


def _relative_pair_summary(before, after):
    """Error of end-minus-start over all distinct measured endpoint pairs."""
    n = len(after)
    # RMS of differences across all n(n-1)/2 unordered pairs is obtained
    # from variance; min/max give the worst difference without allocating
    # an n-by-n matrix. Changing the direction only changes the error sign.
    return {
        "sampled_endpoint_pairs": n * (n - 1) // 2,
        "before_rms_deg": float(np.sqrt(2 * np.var(before, ddof=1))),
        "after_rms_deg": float(np.sqrt(2 * np.var(after, ddof=1))),
        "before_max_deg": float(np.ptp(before)),
        "after_max_deg": float(np.ptp(after)),
    }


def fit_profile(
    points: list[Point],
    *,
    reference_uncertainty_deg: float,
    max_residual_deg: float,
    max_relative_residual_deg: float | None = None,
) -> dict[str, Any]:
    """Fit 1× and 2× periodic terms, gated on separately measured whole turns."""
    if not (0 < reference_uncertainty_deg < max_residual_deg <= 10):
        raise ValueError("Require 0 < reference uncertainty < pointwise limit <= 10 degrees.")
    if max_relative_residual_deg is not None and not (
        2 * reference_uncertainty_deg < max_relative_residual_deg <= 20
    ):
        raise ValueError("Require twice the reference uncertainty < relative limit <= 20 degrees.")
    groups: dict[str, list[Point]] = defaultdict(list)
    for p in points:
        if p.split not in ("fit", "check") or p.direction not in ("cw", "ccw") or not p.run.strip():
            raise ValueError("Use split fit/check, direction cw/ccw and a nonempty run ID.")
        if type(p.raw_count) is not int or not 0 <= p.raw_count < COUNTS:
            raise ValueError("RAW ANGLE must be an integer in 0..4095.")
        if not math.isfinite(p.reference_deg) or not magnet_ok(p.status):
            raise ValueError("Reference must be finite and the magnet field valid throughout.")
        groups[p.run].append(p)

    classes = set()
    signs = {}
    for key, g in groups.items():
        labels = {(p.split, p.direction) for p in g}
        if len(labels) != 1:
            raise ValueError(f"{key}: a run cannot appear in multiple splits or directions.")
        classes.update(labels)
        steps = wrap_error(np.diff([p.reference_deg for p in g]))
        direction = g[0].direction
        sign = int(np.sign(np.sum(steps)))
        if not sign or np.any(sign * steps < -1e-6) or signs.get(direction, sign) != sign:
            raise ValueError(f"{key}: reference angles must follow the marked direction.")
        signs[direction] = sign
        angles = np.sort(np.unique([p.reference_deg % 360 for p in g]))
        if len(angles) < 12 or float(np.max(np.diff(np.r_[angles, angles[0] + 360]))) > 45:
            raise ValueError(f"{key}: insufficient full-turn coverage (12 angles, max 45° gap).")
    if len(classes) != 4 or signs.get("cw") == signs.get("ccw"):
        raise ValueError("Need separate fit and check runs in both, opposite, directions.")

    train = [p for p in points if p.split == "fit"]
    angles = np.asarray([p.raw_count * 360 / COUNTS for p in train])
    error = wrap_error(np.asarray([p.reference_deg for p in train]) - angles)
    radians = np.deg2rad(error)
    coarse = math.degrees(math.atan2(float(np.sin(radians).mean()), float(np.cos(radians).mean())))
    residual = wrap_error(error - coarse)
    if np.max(np.abs(residual)) > 25:
        raise ValueError(
            "Calibration is not a small periodic deviation; check reference/direction and magnet."
        )
    baseline = coarse + float(np.mean(residual))
    x = np.column_stack((np.ones(len(train)), design(angles)))
    fit, _, rank, singular = np.linalg.lstsq(x, residual, rcond=None)
    if rank != 5 or singular[0] / singular[-1] > 10:
        raise ValueError("Angular coverage does not support a stable two-harmonic fit.")
    offset, *terms = (float(v) for v in fit)
    derivative_bound = _correction_limit(terms)

    checks = {}
    for key, g in groups.items():
        if g[0].split != "check":
            continue
        a = np.asarray([p.raw_count * 360 / COUNTS for p in g])
        measured = np.asarray([p.reference_deg for p in g])
        before = wrap_error(measured - (a + baseline))
        after = wrap_error(measured - (a + coarse + offset + design(a) @ terms))
        summary = metrics(before, after)
        pointwise_passed = (
            summary["before_rms_deg"] - summary["after_rms_deg"] > reference_uncertainty_deg
            and summary["after_max_deg"] <= summary["before_max_deg"]
            and summary["after_max_deg"] + reference_uncertainty_deg <= max_residual_deg
        )
        pairs = _relative_pair_summary(before, after)
        endpoint_uncertainty = 2 * reference_uncertainty_deg
        relative_passed = (
            None
            if max_relative_residual_deg is None
            else pairs["after_max_deg"] + endpoint_uncertainty <= max_relative_residual_deg
        )
        positions = np.sort(np.unique(measured % 360))
        checks[key] = {
            **summary,
            "direction": g[0].direction,
            "samples": len(g),
            "max_reference_gap_deg": float(np.max(np.diff(np.r_[positions, positions[0] + 360]))),
            "pointwise_passed": pointwise_passed,
            "relative_pairs": {
                **pairs,
                "endpoint_uncertainty_deg": endpoint_uncertainty,
                "budget_passed": relative_passed,
            },
            "passed": pointwise_passed and relative_passed is not False,
        }
    return {
        "schema": SCHEMA,
        "accepted": derivative_bound < 0.5 and all(c["passed"] for c in checks.values()),
        "harmonics_deg": terms,
        "offset_deg": coarse + offset,
        "derivative_bound": derivative_bound,
        "reference_uncertainty_deg": reference_uncertainty_deg,
        "max_residual_deg": max_residual_deg,
        "max_relative_residual_deg": max_relative_residual_deg,
        "validation_scope": "sampled_endpoints_within_each_holdout_turn_not_interpolation",
        "checks": dict(sorted(checks.items())),
    }


def corrected_delta(profile: dict, raw_count: int, unwrapped_delta: int) -> float:
    """Preserve zero and turn count; correct only the phase-dependent residual."""
    if profile.get("schema") != SCHEMA or profile.get("accepted") is not True:
        raise ValueError("An accepted offline calibration profile is required.")
    terms = profile.get("harmonics_deg", [])
    if (
        len(terms) != 4
        or not all(math.isfinite(x) for x in terms)
        or _correction_limit(terms) >= 0.5
    ):
        raise ValueError("Invalid or non-monotonic correction profile.")
    if (
        type(raw_count) is not int
        or not 0 <= raw_count < COUNTS
        or type(unwrapped_delta) is not int
    ):
        raise ValueError("Expected a 12-bit raw count and a signed integer delta.")
    zero_count = (raw_count - unwrapped_delta) % COUNTS
    correction_deg = (design(raw_count * 360 / COUNTS) - design(zero_count * 360 / COUNTS)) @ terms
    return unwrapped_delta + float(correction_deg) * COUNTS / 360


def _fit_file(args):
    raw = args.input.read_bytes()
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    required = {"split", "run", "direction", "raw_count", "reference_deg", "status"}
    if not required.issubset(reader.fieldnames or ()):
        raise ValueError(f"CSV fields required: {', '.join(sorted(required))}")
    points = [
        Point(
            row["split"].strip().lower(),
            row["run"].strip(),
            row["direction"].strip().lower(),
            int(row["raw_count"]),
            float(row["reference_deg"]),
            int(row["status"], 0),
        )
        for row in reader
    ]
    report = fit_profile(
        points,
        reference_uncertainty_deg=args.reference_uncertainty_deg,
        max_residual_deg=args.max_residual_deg,
        max_relative_residual_deg=args.max_relative_residual_deg,
    )
    report.update(
        device_id=args.device_id,
        mount_id=args.mount_id,
        reference=args.reference,
        input_sha256=hashlib.sha256(raw).hexdigest(),
        evidence_status="offline_angle_calibration_candidate",
    )
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")
    print("Candidate passed holdouts." if report["accepted"] else "Rejected; see holdout results.")
    return 0 if report["accepted"] else 2


def _integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def _valid_sample(value: dict) -> bool:
    if not all(_integer(value.get(key), 0, UINT32_MAX) for key in UNSIGNED_SAMPLE_FIELDS):
        return False
    if not all(type(value.get(key)) is bool for key in BOOLEAN_SAMPLE_FIELDS):
        return False
    ranges = {
        "left_raw": (-8388608, 8388607),
        "right_raw": (-8388608, 8388607),
        "encoder_raw": (0, COUNTS - 1),
        "encoder_status": (-1, 255),
        "encoder_delta_counts": (-2147483648, 2147483647),
    }
    if not all(_integer(value.get(key), *limits) for key, limits in ranges.items()):
        return False
    if value["position_valid"] and not value["encoder_ok"]:
        return False
    if value["encoder_ok"] and not magnet_ok(value["encoder_status"]):
        return False
    limit_keys = ("lower_endstop_open", "lower_endstop_stable", "lower_endstop_edges")
    return not any(key in value for key in limit_keys) or (
        type(value.get(limit_keys[0])) is bool
        and type(value.get(limit_keys[1])) is bool
        and _integer(value.get(limit_keys[2]), 0, UINT32_MAX)
    )


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _verified_frames(bundle: dict, profile: dict):
    if (
        not isinstance(bundle, dict)
        or bundle.get("schema_version") not in (2, 3)
        or (bundle.get("status") != "completed")
    ):
        raise ValueError("Use a completed protocol-2 Black Pill export.")
    context = bundle.get("context")
    if (
        not isinstance(context, dict)
        or not isinstance(context.get("id"), str)
        or not (context["id"].strip())
    ):
        raise ValueError("Capture context and identity are required.")
    device, firmware = context.get("deviceId"), context.get("firmware")
    if not _matches(DEVICE_ID, device) or device != profile.get("device_id"):
        raise ValueError("Capture device ID does not match the calibration.")
    if not _matches(FIRMWARE_VERSION, firmware):
        raise ValueError("Capture context has no valid firmware version.")
    fault_keys = ("missed", "malformed", "tx_drops", "format_faults", "storage_failures")
    if any(type(bundle.get(key)) is not int or bundle[key] != 0 for key in fault_keys):
        raise ValueError("Known-loss captures cannot be compensated.")
    raw = bundle.get("raw_jsonl")
    if not isinstance(raw, str) or hashlib.sha256(raw.encode()).hexdigest() != bundle.get(
        "raw_jsonl_sha256"
    ):
        raise ValueError("Native JSONL checksum does not match.")
    if bundle.get("stored_indices_contiguous") is not True or "committed_frame_indices" in bundle:
        raise ValueError("Native frame indices are not contiguous.")
    lines = raw.splitlines()
    if not lines or any(
        type(bundle.get(key)) is not int or bundle[key] != len(lines)
        for key in ("frames", "frames_committed")
    ):
        raise ValueError("Native frame count disagrees with its summary.")
    previous = None
    for index, line in enumerate(lines, start=1):
        try:
            s = json.loads(line)
        except ValueError as exc:
            raise ValueError(f"Malformed JSONL frame {index}.") from exc
        if not isinstance(s, dict):
            raise ValueError(f"Malformed JSONL frame {index}.")
        if s.get("type") == "hello":
            if (
                s.get("protocol") != "fdm-loadrig"
                or type(s.get("protocol_version")) is not int
                or s["protocol_version"] != 2
                or s.get("motion_enabled") is not False
                or s.get("device_id") != device
                or s.get("firmware_version") != firmware
            ):
                raise ValueError(f"Native hello at frame {index} disagrees with the capture.")
            continue
        if s.get("type") != "sample" or not _valid_sample(s):
            raise ValueError(f"Malformed or unexpected JSONL sample at frame {index}.")
        if previous is not None:
            if (s["seq"] - previous["seq"]) & UINT32_MAX != 1:
                raise ValueError(f"Native sequence discontinuity at frame {index}.")
            if (s["t_ms"] - previous["t_ms"]) & UINT32_MAX > MAX_SAMPLE_GAP_MS:
                raise ValueError(f"Native clock discontinuity at frame {index}.")
            for key in ("tx_dropped", "format_faults"):
                if (s[key] - previous[key]) & UINT32_MAX:
                    raise ValueError(f"Native {key} counter changed at frame {index}.")
            if s["encoder_reference"] != previous["encoder_reference"]:
                raise ValueError(f"Native encoder reference changed at frame {index}.")
        previous = s
        yield s


def offline_capture_csv(bundle: dict, profile: dict, *, mount: str) -> str:
    """Report a separate draft angular series; never replace the native export."""
    if profile.get("accepted") is not True or profile.get("schema") != SCHEMA:
        raise ValueError("An accepted offline calibration profile is required.")
    if not mount or mount != profile.get("mount_id"):
        raise ValueError("Physical mount ID does not match the calibration.")
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(
        [
            "device_time_ms",
            "sequence",
            "encoder_reference",
            "encoder_raw_count",
            "raw_delta_counts",
            "corrected_shaft_delta_deg_offline",
            "status",
        ]
    )
    usable = 0
    datum = None
    last_position = None
    for s in _verified_frames(bundle, profile):
        raw_value, delta = s["encoder_raw"], s["encoder_delta_counts"]
        age = (s["t_ms"] - s["encoder_t_ms"]) & UINT32_MAX
        valid = (
            s.get("position_valid") is True
            and s.get("encoder_ok") is True
            and magnet_ok(s.get("encoder_status"))
            and age <= MAX_CLOCK_AGE_MS
        )
        angle: float | str = ""
        if valid:
            angle = corrected_delta(profile, raw_value, delta) * 360 / COUNTS
            current_datum = (s["encoder_reference"], (raw_value - delta) % COUNTS)
            if datum is not None and current_datum != datum:
                raise ValueError("Encoder datum changed during capture.")
            datum = current_datum
            current_position = (s["encoder_t_ms"], raw_value, delta)
            if last_position is not None:
                advance = (current_position[0] - last_position[0]) & UINT32_MAX
                if advance > UINT32_MAX // 2 or (
                    advance == 0 and current_position != last_position
                ):
                    raise ValueError("Encoder sample clock is inconsistent with stored positions.")
            last_position = current_position
        writer.writerow(
            [
                s["t_ms"],
                s["seq"],
                s["encoder_reference"],
                raw_value,
                delta,
                angle,
                "offline_angle_estimate" if valid else "no_valid_position",
            ]
        )
        usable += int(valid)
    if not usable:
        raise ValueError("No valid referenced encoder positions in capture.")
    return out.getvalue()


def _apply_file(args):
    bundle_bytes = args.input.read_bytes()
    profile_bytes = args.profile.read_bytes()
    bundle = json.loads(bundle_bytes)
    profile = json.loads(profile_bytes)
    corrected = offline_capture_csv(bundle, profile, mount=args.mount_id).encode("utf-8")
    if not _matches(SHA256, profile.get("input_sha256")):
        raise ValueError("Accepted profile has no calibration-input SHA-256; refit it from source.")
    sidecar = args.output.with_name(args.output.name + ".manifest.json")
    try:
        release = version("styrkeanalyse-fdm")
    except PackageNotFoundError:
        release = None
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "evidence_status": "offline_shaft_angle_estimate_not_specimen_deflection",
        "capture": {
            "filename": args.input.name,
            "id": bundle["context"]["id"],
            "device_id": bundle["context"]["deviceId"],
            "firmware": bundle["context"]["firmware"],
            "sha256": hashlib.sha256(bundle_bytes).hexdigest(),
            "raw_jsonl_sha256": bundle["raw_jsonl_sha256"],
        },
        "profile": {
            "filename": args.profile.name,
            "mount_id": args.mount_id,
            "sha256": hashlib.sha256(profile_bytes).hexdigest(),
            "calibration_input_sha256": profile["input_sha256"],
            "schema": profile["schema"],
            "sampled_pointwise_residual_limit_deg": profile.get("max_residual_deg"),
            "sampled_relative_residual_limit_deg": profile.get("max_relative_residual_deg"),
        },
        "software": {
            "algorithm": ALGORITHM,
            "package_version": release,
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "numpy_version": np.__version__,
        },
        "command": [
            "python",
            "-m",
            "fdm_strength.encoder_compensation",
            "apply",
            args.profile.name,
            args.input.name,
            args.output.name,
            "--mount-id",
            args.mount_id,
        ],
        "output": {"filename": args.output.name, "sha256": hashlib.sha256(corrected).hexdigest()},
    }
    manifest_bytes = (json.dumps(manifest, indent=2, allow_nan=False) + "\n").encode("utf-8")
    created = []
    try:
        # Reserve both paths exclusively before writing either; a conflicting
        # path never overwrites an input, prior result or prior manifest.
        with sidecar.open("xb") as evidence:
            created.append(sidecar)
            with args.output.open("xb") as trace:
                created.append(args.output)
                trace.write(corrected)
            evidence.write(manifest_bytes)
    except (OSError, KeyboardInterrupt):
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise
    print(f"Corrected shaft-angle CSV and evidence manifest written: {args.output}, {sidecar}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    fit = sub.add_parser("fit", help="Fit on CW/CCW turns and verify on held-out turns")
    fit.add_argument("input", type=Path)
    fit.add_argument("output", type=Path)
    fit.add_argument("--device-id", required=True)
    fit.add_argument("--mount-id", required=True)
    fit.add_argument("--reference", required=True)
    fit.add_argument("--reference-uncertainty-deg", type=float, required=True)
    fit.add_argument(
        "--max-residual-deg", type=float, required=True, help="sampled pointwise residual budget"
    )
    fit.add_argument(
        "--max-relative-residual-deg", type=float, help="optional sampled endpoint-pair budget"
    )
    fit.set_defaults(fn=_fit_file)
    apply = sub.add_parser("apply", help="Write a new offline CSV; do not modify native evidence")
    apply.add_argument("profile", type=Path)
    apply.add_argument("input", type=Path)
    apply.add_argument("output", type=Path)
    apply.add_argument("--mount-id", required=True)
    apply.set_defaults(fn=_apply_file)
    args = parser.parse_args()
    try:
        return args.fn(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
