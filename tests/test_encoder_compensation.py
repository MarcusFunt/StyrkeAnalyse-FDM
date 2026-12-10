import hashlib
import json
import math
import unittest

from fdm_strength.encoder_compensation import (
    Point,
    corrected_delta,
    fit_profile,
    offline_capture_csv,
)


def example(*, disagreement=0, sparse=False):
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
                    residual += 0.025 * (-1) ** i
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
        profile.update(mount_id="rig-rev-a", device_id="board-1")
        sample = dict(type="sample", t_ms=500, encoder_t_ms=499, seq=1,
                      encoder_reference=2, encoder_raw=42, encoder_delta_counts=0,
                      encoder_ok=True, position_valid=True, encoder_status=0x20)
        dropped = {**sample, "seq": 2, "position_valid": False}
        raw = json.dumps(sample) + "\n" + json.dumps(dropped) + "\n"
        bundle = dict(schema_version=2, status="completed", context={"deviceId":"board-1"},
                      raw_jsonl=raw, raw_jsonl_sha256=hashlib.sha256(raw.encode()).hexdigest())
        rows = offline_capture_csv(bundle,profile,mount="rig-rev-a").splitlines()
        self.assertIn(",42,0,0.0,offline_angle_estimate", rows[1])
        self.assertTrue(rows[2].endswith(",,no_valid_position"))
        self.assertEqual(bundle["raw_jsonl"],raw)
        with self.assertRaisesRegex(ValueError, "mount"):
            offline_capture_csv(bundle,profile,mount="moved-magnet")
        with self.assertRaisesRegex(ValueError, "checksum"):
            offline_capture_csv({**bundle, "raw_jsonl": raw+" "},profile,mount="rig-rev-a")
        with self.assertRaisesRegex(ValueError, "Known-loss"):
            offline_capture_csv({**bundle, "missed": 1},profile,mount="rig-rev-a")
