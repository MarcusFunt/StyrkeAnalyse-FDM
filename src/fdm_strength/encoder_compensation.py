"""Offline-only compensation of repeatable AS5600 shaft-angle error."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

COUNTS = 4096
MAX_CLOCK_AGE_MS = 100
SCHEMA = "as5600-periodic-angle-v1"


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


def fit_profile(
    points: list[Point], *, reference_uncertainty_deg: float, max_residual_deg: float
) -> dict[str, Any]:
    """Fit 1× and 2× periodic terms, gated on separately measured whole turns."""
    if not (0 < reference_uncertainty_deg < max_residual_deg <= 10):
        raise ValueError("Require 0 < reference uncertainty < residual limit <= 10 degrees.")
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
        raise ValueError(
            "Need separate fit and check runs in both, opposite, directions."
        )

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
        checks[key] = {
            **summary,
            "direction": g[0].direction,
            "samples": len(g),
            "passed": (
                summary["before_rms_deg"] - summary["after_rms_deg"] > reference_uncertainty_deg
                and summary["after_max_deg"] <= summary["before_max_deg"]
                and summary["after_max_deg"] + reference_uncertainty_deg <= max_residual_deg
            ),
        }
    return {
        "schema": SCHEMA,
        "accepted": derivative_bound < 0.5 and all(c["passed"] for c in checks.values()),
        "harmonics_deg": terms,
        "offset_deg": coarse + offset,
        "derivative_bound": derivative_bound,
        "reference_uncertainty_deg": reference_uncertainty_deg,
        "max_residual_deg": max_residual_deg,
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
            row["split"].strip().lower(), row["run"].strip(),
            row["direction"].strip().lower(), int(row["raw_count"]),
            float(row["reference_deg"]), int(row["status"], 0),
        )
        for row in reader
    ]
    report = fit_profile(
        points, reference_uncertainty_deg=args.reference_uncertainty_deg,
        max_residual_deg=args.max_residual_deg,
    )
    report.update(
        device_id=args.device_id, mount_id=args.mount_id, reference=args.reference,
        input_sha256=hashlib.sha256(raw).hexdigest(),
        evidence_status="offline_angle_calibration_candidate",
    )
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, allow_nan=False)
        file.write("\n")
    print("Candidate passed holdouts." if report["accepted"] else "Rejected; see holdout results.")
    return 0 if report["accepted"] else 2


def offline_capture_csv(bundle: dict, profile: dict, *, mount: str) -> str:
    """Report a separate draft angular series; never replace the native export."""
    if profile.get("accepted") is not True or profile.get("schema") != SCHEMA:
        raise ValueError("An accepted offline calibration profile is required.")
    if not mount or mount != profile.get("mount_id"):
        raise ValueError("Physical mount ID does not match the calibration.")
    device = (bundle.get("context") or {}).get("deviceId")
    if not device or device != profile.get("device_id"):
        raise ValueError("Capture device ID does not match the calibration.")
    if bundle.get("schema_version") != 2 or bundle.get("status") != "completed":
        raise ValueError("Use a completed protocol-2 Black Pill export.")
    fault_keys = ("missed", "malformed", "tx_drops", "format_faults", "storage_failures")
    if any(bundle.get(k, 0) for k in fault_keys):
        raise ValueError("Known-loss captures cannot be compensated.")
    raw = bundle.get("raw_jsonl")
    if (
        not isinstance(raw, str)
        or hashlib.sha256(raw.encode()).hexdigest() != bundle.get("raw_jsonl_sha256")
    ):
        raise ValueError("Native JSONL checksum does not match.")
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow([
        "device_time_ms", "sequence", "encoder_reference", "encoder_raw_count",
        "raw_delta_counts", "corrected_shaft_delta_deg_offline", "status",
    ])
    usable = 0
    datum = None
    for line in raw.splitlines():
        s = json.loads(line)
        if s.get("type") == "hello":
            if s.get("device_id") != device:
                raise ValueError("Native hello device ID does not match.")
            continue
        if s.get("type") != "sample":
            raise ValueError("Unexpected JSONL frame in a completed capture.")
        raw_value, delta = s["encoder_raw"], s["encoder_delta_counts"]
        age = (s["t_ms"] - s["encoder_t_ms"]) & 0xFFFFFFFF
        valid = (
            s.get("position_valid") is True and s.get("encoder_ok") is True
            and magnet_ok(s.get("encoder_status")) and age <= MAX_CLOCK_AGE_MS
        )
        angle: float | str = ""
        if valid:
            angle = corrected_delta(profile, raw_value, delta) * 360 / COUNTS
            current_datum = (s["encoder_reference"], (raw_value - delta) % COUNTS)
            if datum is not None and current_datum != datum:
                raise ValueError("Encoder datum changed during capture.")
            datum = current_datum
        writer.writerow([
            s["t_ms"], s["seq"], s["encoder_reference"], raw_value, delta,
            angle, "offline_angle_estimate" if valid else "no_valid_position",
        ])
        usable += int(valid)
    if not usable:
        raise ValueError("No valid referenced encoder positions in capture.")
    return out.getvalue()


def _apply_file(args):
    bundle = json.loads(args.input.read_bytes())
    profile = json.loads(args.profile.read_bytes())
    corrected = offline_capture_csv(bundle, profile, mount=args.mount_id)
    with args.output.open("x", encoding="utf-8", newline="") as file:
        file.write(corrected)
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
    fit.add_argument("--max-residual-deg", type=float, required=True)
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
