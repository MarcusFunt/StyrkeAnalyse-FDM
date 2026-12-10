import csv
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fdm_strength.encoder_compensation import (
    Point,
    corrected_delta,
    fit_profile,
    offline_capture_csv,
)


def example(*, disagreement=0, sparse=False, third_harmonic=0):
    points = []
    for group in ("fit", "check"):
        for direction in ("cw", "ccw"):
            counts = range(0, 2048 if sparse else 4096, 128)
            if direction == "ccw":
                counts = reversed(counts)
            for i, raw in enumerate(counts):
                angle = raw * 360 / 4096
                x = math.radians(angle)
                residual = 33 + 1.8 * math.sin(x) + 0.65 * math.cos(2 * x)
                if group == "check":
                    residual += 0.025 * (-1) ** i + third_harmonic * math.sin(3 * x)
                    if direction == "ccw":
                        residual += disagreement * math.sin(x)
                points.append(
                    Point(group, f"{group}-{direction}", direction, raw, (angle + residual) % 360)
                )
    return points


class EncoderCompensationTest(unittest.TestCase):
    def fit(self, points):
        return fit_profile(points, reference_uncertainty_deg=0.05, max_residual_deg=0.2)

    def test_repeatable_error_on_held_out_turns(self):
        profile = self.fit(example())
        self.assertTrue(profile["accepted"])
        for metrics in profile["checks"].values():
            self.assertGreater(metrics["before_rms_deg"], 1.0)
            self.assertLess(metrics["after_rms_deg"], 0.04)

    def test_wrap_and_direction(self):
        profile = self.fit(example())
        self.assertAlmostEqual(corrected_delta(profile, 42, 0), 0)
        self.assertAlmostEqual(corrected_delta(profile, 42, 4096), 4096)
        self.assertAlmostEqual(corrected_delta(profile, 42, -8192), -8192)
        crossing = corrected_delta(profile, 20, 84)
        self.assertGreater(crossing, 0)
        self.assertAlmostEqual(crossing, -corrected_delta(profile, 4032, -84))

    def test_rejects_nonrepeatable_direction_error(self):
        profile = self.fit(example(disagreement=-3.6))
        self.assertFalse(profile["accepted"])
        with self.assertRaisesRegex(ValueError, "accepted"):
            corrected_delta(profile, 20, 84)

    def test_incomplete_turn_rejected(self):
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.fit(example(sparse=True))

    def test_native_export_stays_intact_and_invalid_positions_stay_blank(self):
        profile = self.fit(example())
        profile.update(mount_id="rig-rev-a", device_id=DEVICE)
        first = sample()
        invalid = sample(seq=2, t_ms=510, encoder_t_ms=509, position_valid=False)
        bundle = native_capture(first, hello(), invalid)
        raw = bundle["raw_jsonl"]
        rows = offline_capture_csv(bundle, profile, mount="rig-rev-a").splitlines()
        self.assertIn(",42,0,0.0,offline_angle_estimate", rows[1])
        self.assertTrue(rows[2].endswith(",,no_valid_position"))
        self.assertEqual(bundle["raw_jsonl"], raw)
        with self.assertRaisesRegex(ValueError, "mount"):
            offline_capture_csv(bundle, profile, mount="moved-magnet")
        with self.assertRaisesRegex(ValueError, "checksum"):
            offline_capture_csv({**bundle, "raw_jsonl": raw + " "}, profile, mount="rig-rev-a")
        with self.assertRaisesRegex(ValueError, "Known-loss"):
            offline_capture_csv({**bundle, "missed": 1}, profile, mount="rig-rev-a")

    def test_relative_holdouts_are_separate_from_sampled_pointwise_gate(self):
        points = example(third_harmonic=0.15)
        kwargs = dict(reference_uncertainty_deg=0.02, max_residual_deg=0.2)
        pointwise = fit_profile(points, **kwargs)
        self.assertTrue(pointwise["accepted"])
        self.assertIsNone(pointwise["max_relative_residual_deg"])
        for check in pointwise["checks"].values():
            self.assertLess(check["after_max_deg"], 0.2)
            self.assertGreater(check["relative_pairs"]["after_max_deg"], 0.3)
            self.assertEqual(check["relative_pairs"]["sampled_endpoint_pairs"], 496)
            self.assertAlmostEqual(check["relative_pairs"]["endpoint_uncertainty_deg"], 0.04)
        relative = fit_profile(points, **kwargs, max_relative_residual_deg=0.2)
        self.assertFalse(relative["accepted"])
        self.assertTrue(all(c["pointwise_passed"] for c in relative["checks"].values()))
        self.assertTrue(
            all(not c["relative_pairs"]["budget_passed"] for c in relative["checks"].values())
        )

    def test_rejects_rehashed_raw_continuity_and_summary_contradictions(self):
        profile = self.fit(example())
        profile.update(mount_id="rig-rev-a", device_id=DEVICE)
        cases = [
            (native_capture(sample(), sample(seq=100, t_ms=501)), "sequence"),
            (native_capture(sample(), sample(seq=2, t_ms=1, encoder_t_ms=0)), "clock"),
            (native_capture(sample(seq=87), sample(seq=0, t_ms=5)), "sequence"),
            (native_capture(sample(), sample(seq=2, tx_dropped=10)), "tx_dropped"),
            (native_capture(sample(), sample(seq=2, format_faults=1)), "format_faults"),
            (native_capture(sample(tx_dropped=2**32 - 1), sample(seq=2)), "tx_dropped"),
            (
                native_capture(sample(), sample(seq=2, encoder_reference=3, position_valid=False)),
                "reference",
            ),
            (native_capture(sample(), sample(seq=2, encoder_raw=50)), "datum"),
            (
                native_capture(sample(), sample(seq=2, encoder_raw=43, encoder_delta_counts=1)),
                "sample clock",
            ),
            (native_capture(sample(), sample(seq=2, position_valid=1)), "sample"),
            (native_capture(sample(), hello(protocol_version=3), sample(seq=2)), "hello"),
            (native_capture(sample(), hello(firmware_version="restarted"), sample(seq=2)), "hello"),
            ({**native_capture(sample(), sample(seq=2)), "frames_committed": 99}, "count"),
            (native_capture(sample(), "{bad json"), "JSONL"),
        ]
        for bundle, reason in cases:
            with self.subTest(reason=reason, raw=bundle["raw_jsonl"]):
                with self.assertRaisesRegex(ValueError, reason):
                    offline_capture_csv(bundle, profile, mount="rig-rev-a")

    def test_allows_sequence_and_millis_wrap_and_nonzero_unchanged_counter_baselines(self):
        profile = self.fit(example())
        profile.update(mount_id="rig-rev-a", device_id=DEVICE)
        first = sample(seq=2**32 - 1, t_ms=2**32 - 1, encoder_t_ms=2**32 - 2, tx_dropped=2**32 - 1)
        next_ = sample(seq=0, t_ms=1, encoder_t_ms=0, tx_dropped=2**32 - 1)
        rows = offline_capture_csv(
            native_capture(first, hello(), next_), profile, mount="rig-rev-a"
        )
        self.assertEqual(rows.count("offline_angle_estimate"), 2)

    def test_cli_writes_bound_manifest_and_never_partially_replaces_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            turns = path / "turns.csv"
            capture = path / "capture.json"
            profile = path / "profile.json"
            output = path / "corrected.csv"
            manifest_path = path / "corrected.csv.manifest.json"
            with turns.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(
                    ("split", "run", "direction", "raw_count", "reference_deg", "status")
                )
                for p in example():
                    writer.writerow(
                        (p.split, p.run, p.direction, p.raw_count, p.reference_deg, p.status)
                    )
            bundle = native_capture(sample(), sample(seq=2, t_ms=501))
            capture.write_text(json.dumps(bundle, indent=1) + "\n", encoding="utf-8")
            tool = [sys.executable, "-m", "fdm_strength.encoder_compensation"]
            subprocess.run(
                [
                    *tool,
                    "fit",
                    turns,
                    profile,
                    "--mount-id",
                    "rig-rev-a",
                    "--device-id",
                    DEVICE,
                    "--reference",
                    "test",
                    "--reference-uncertainty-deg",
                    "0.05",
                    "--max-residual-deg",
                    "0.2",
                    "--max-relative-residual-deg",
                    "0.3",
                ],
                check=True,
                capture_output=True,
            )
            apply = [*tool, "apply", profile, capture, output, "--mount-id", "rig-rev-a"]
            manifest_path.write_text("preexisting", encoding="utf-8")
            failure = subprocess.run(apply, capture_output=True)
            self.assertNotEqual(failure.returncode, 0)
            self.assertFalse(output.exists())
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), "preexisting")
            manifest_path.unlink()
            subprocess.run(apply, check=True, capture_output=True)
            manifest = json.loads(manifest_path.read_bytes())
            self.assertEqual(manifest["capture"]["id"], CAPTURE_ID)
            self.assertEqual(manifest["capture"]["device_id"], DEVICE)
            self.assertEqual(manifest["capture"]["sha256"], digest(capture.read_bytes()))
            self.assertEqual(manifest["capture"]["raw_jsonl_sha256"], bundle["raw_jsonl_sha256"])
            self.assertEqual(manifest["profile"]["mount_id"], "rig-rev-a")
            self.assertEqual(manifest["profile"]["sha256"], digest(profile.read_bytes()))
            self.assertEqual(
                manifest["profile"]["calibration_input_sha256"], digest(turns.read_bytes())
            )
            self.assertEqual(manifest["output"]["sha256"], digest(output.read_bytes()))
            self.assertEqual(manifest["software"]["algorithm"], "as5600-relative-two-harmonics-v1")
            self.assertRegex(manifest["software"]["source_sha256"], r"^[a-f0-9]{64}$")
            self.assertEqual(manifest["command"][-2:], ["--mount-id", "rig-rev-a"])
            self.assertEqual(json.loads(capture.read_bytes()), bundle)


DEVICE = "0123456789abcdef01234567"
CAPTURE_ID = "test-capture"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hello(**changes):
    return (
        dict(
            type="hello",
            protocol="fdm-loadrig",
            protocol_version=2,
            motion_enabled=False,
            device_id=DEVICE,
            firmware_version="sensor-test-1",
        )
        | changes
    )


def sample(**changes):
    return (
        dict(
            type="sample",
            seq=1,
            t_ms=500,
            left_t_ms=500,
            right_t_ms=500,
            left_age_ms=0,
            right_age_ms=0,
            left_index=1,
            right_index=1,
            left_faults=0,
            right_faults=0,
            encoder_t_ms=499,
            encoder_reference=2,
            tx_dropped=0,
            format_faults=0,
            left_new=True,
            right_new=True,
            left_valid=True,
            right_valid=True,
            encoder_ok=True,
            position_valid=True,
            stop_latched=False,
            left_raw=245,
            right_raw=-335,
            encoder_status=0x20,
            encoder_raw=42,
            encoder_delta_counts=0,
            lower_endstop_open=False,
            lower_endstop_stable=True,
            lower_endstop_edges=0,
        )
        | changes
    )


def native_capture(*frames):
    raw = "".join(
        (value if isinstance(value, str) else json.dumps(value)) + "\n" for value in frames
    )
    return dict(
        schema_version=2,
        status="completed",
        experimental_status="draft_raw_capture",
        context=dict(id=CAPTURE_ID, deviceId=DEVICE, firmware="sensor-test-1"),
        frames=len(frames),
        frames_committed=len(frames),
        stored_indices_contiguous=True,
        missed=0,
        malformed=0,
        tx_drops=0,
        format_faults=0,
        storage_failures=0,
        raw_jsonl=raw,
        raw_jsonl_sha256=digest(raw.encode()),
    )
