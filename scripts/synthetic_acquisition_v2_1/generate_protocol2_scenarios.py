#!/usr/bin/env python3
"""Generate protocol-2-shaped synthetic acquisition bundles from Modelica truth.

This is a data generator, not device firmware and not an importer test. All
generated captures are labeled synthetic and use a fictional device identity.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SOURCE_ZIP = ROOT / "source_model_bundle.zip"
INPUT_DIR = ROOT / "input_ground_truth"
OUTPUT_DIR = ROOT / "output"
G = 9.80665
HX_BITS = 1 << 23
HX_MAX = HX_BITS - 1
HX_MIN = -HX_BITS
CAPACITY_KG = 20.0
CELL_FS_N = CAPACITY_KG * G
SAMPLE_DURATION_S = 110.0
FIRMWARE = "0.2.1"
DEVICE_ID = "f3a5c7e9b1d24680aabbccdd"
LEAD_MM_PER_REV = 1.25
LOCAL_TZ = ZoneInfo("Europe/Copenhagen")


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    model: str = "MatchedFlat"
    left_sps: int = 10
    right_sps: int = 10
    left_phase_ms: float = 0.0
    right_phase_ms: float = 0.0
    left_clock_ppm: float = 0.0
    right_clock_ppm: float = 0.0
    timing_jitter_ms: float = 0.15
    no_ready_window_s: tuple[str, float, float] | None = None
    stuck_low_window_s: tuple[str, float, float] | None = None
    saturation: tuple[str, float, float] | None = None
    environment_noise_rms_pct_fs: float = 0.0
    creep_pct_fs_at_180s: float = 0.0
    nonlinearity_pct_fs: float = 0.0
    temperature_start_c: float = 20.0
    temperature_end_c: float = 20.0
    zero_temp_coeff_pct_fs_per_10c: float = 0.0
    span_temp_coeff_pct_per_10c: float = 0.0
    encoder_inl_amplitude_deg: float = 0.0
    encoder_bad_field_window_s: tuple[float, float] | None = None
    usb_drop_window_s: tuple[float, float] | None = None
    host_storage_failure_s: float | None = None
    seed: int = 8100
    description: str = ""


SCENARIOS = [
    Scenario("flat_nominal_10sps_aligned", seed=8101,
             description="Flat effective-modulus assumption; two nominal 10 SPS converters with aligned phases."),
    Scenario("upright_nominal_10sps_aligned", model="MatchedUpright", seed=8102,
             description="Upright effective-modulus assumption; all acquisition settings match the flat baseline."),
    Scenario("flat_10sps_phase_40ms", right_phase_ms=40.0, seed=8103,
             description="Ten-SPS channels with a fixed 40 ms phase difference to expose strict-pair gaps."),
    Scenario("flat_10sps_clock_mismatch", right_phase_ms=40.0, left_clock_ppm=-350.0,
             right_clock_ppm=350.0, seed=8104,
             description="Forty-ms initial phase plus an explicitly assumed 700 ppm relative oscillator mismatch."),
    Scenario("flat_mixed_10_and_80sps", left_sps=10, right_sps=80, seed=8105,
             description="Independent left/right RATE settings; shows how asymmetric cadence affects paired totals."),
    Scenario("flat_both_80sps", left_sps=80, right_sps=80, seed=8106,
             description="Both converters at nominal 80 SPS with the firmware's conservative 400 ms startup gate."),
    Scenario("offcenter_4mm_support_imbalance", model="OffCenterFlat", seed=8107,
             description="The Modelica load point is 4 mm off center; separate support reactions are retained."),
    Scenario("cell_creep_temperature_noise_envelope",
             environment_noise_rms_pct_fs=0.015, creep_pct_fs_at_180s=0.05,
             nonlinearity_pct_fs=0.05, temperature_start_c=20.0, temperature_end_c=22.0,
             zero_temp_coeff_pct_fs_per_10c=0.05, span_temp_coeff_pct_per_10c=-0.05,
             seed=8108,
             description="Selected supplier-specification terms plus an added, hypothetical correlated system-noise stress."),
    Scenario("right_converter_no_ready_2s", no_ready_window_s=("right", 47.0, 49.0), seed=8109,
             description="Right converter produces no ready reads for two seconds; readings age into invalidity and resume."),
    Scenario("right_converter_stuck_low_recovery", stuck_low_window_s=("right", 47.0, 49.0), seed=8110,
             description="Right DOUT remains low, triggers the firmware's stuck-low fault, then passes its 400 ms recovery gate."),
    Scenario("left_adc_saturation_injected", saturation=("left", 60.0, 65.0), seed=8111,
             description="Injected signed full-scale ADC output; firmware validity goes false at exact 24-bit saturation."),
    Scenario("encoder_one_degree_inl_envelope", encoder_inl_amplitude_deg=1.0, seed=8112,
             description="Synthetic periodic encoder error at the AS5600 datasheet's stated ±1 degree system-INL limit."),
    Scenario("encoder_magnet_weak_then_reference_lost", encoder_bad_field_window_s=(52.0, 55.0), seed=8113,
             description="Weak-field status clears the encoder reference; field recovery alone does not re-zero it."),
    Scenario("host_usb_frame_gap_incomplete", usb_drop_window_s=(65.05, 65.25), seed=8114,
             description="Host omits two sample frames, retains sequence gaps and labels the capture incomplete."),
    Scenario("host_storage_failure_incomplete", host_storage_failure_s=65.0, seed=8115,
             description="Browser storage fails at 65 s; only previously committed frames remain and capture is incomplete."),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def prepare_inputs() -> dict[str, pd.DataFrame]:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    filenames = {
        "MatchedFlat": "SYNTHETIC_MatchedFlat_ground_truth.csv",
        "MatchedUpright": "SYNTHETIC_MatchedUpright_ground_truth.csv",
        "OffCenterFlat": "SYNTHETIC_OffCenterFlat_ground_truth.csv",
    }
    if not all((INPUT_DIR / name).exists() for name in filenames.values()):
        if not SOURCE_ZIP.exists():
            raise FileNotFoundError(f"Missing original OpenModelica archive: {SOURCE_ZIP}")
        with zipfile.ZipFile(SOURCE_ZIP) as archive:
            for name in filenames.values():
                (INPUT_DIR / name).write_bytes(archive.read(name))
    result = {}
    required = {"time_s", "trueTotal", "trueSpecimenDeflection", "driveDisplacement",
                "plant.leftTrue", "plant.rightTrue"}
    for model, filename in filenames.items():
        frame = pd.read_csv(INPUT_DIR / filename)
        frame = frame.sort_values("time_s", kind="stable").drop_duplicates("time_s", keep="last")
        if not required.issubset(frame.columns):
            raise ValueError(f"{filename} lacks required model outputs: {sorted(required - set(frame.columns))}")
        result[model] = frame
    return result


def stats(values: list[float]) -> dict[str, float | int]:
    arr = np.asarray(values, dtype=float)
    return {"mean": float(np.mean(arr)), "sd": float(np.std(arr, ddof=1)),
            "min": float(np.min(arr)), "max": float(np.max(arr)), "count": int(len(arr))}


def signed_scale_counts_per_kg(sensitivity_mv_v: float, sign: int) -> float:
    # Representative ratiometric HX711 channel-A calculation:
    # AVDD=5 V, gain=128, 20 kg cell, rated output=1.0 mV/V.
    avdd_v, gain = 5.0, 128.0
    full_scale_v = 0.5 * avdd_v / gain
    rated_output_v_at_capacity = sensitivity_mv_v * 1e-3 * avdd_v
    codes_at_capacity = HX_BITS * rated_output_v_at_capacity / full_scale_v
    return sign * codes_at_capacity / CAPACITY_KG


def noise_counts_rms(sps: int) -> float:
    # AVIA HX711 channel-A input-noise typicals at gain 128, converted to codes.
    n_v_rms = 50e-9 if sps == 10 else 90e-9
    full_scale_v = 0.5 * 5.0 / 128.0
    return HX_BITS * n_v_rms / full_scale_v


def model_value(frame: pd.DataFrame, column: str, t_s: float) -> float:
    t = float(np.clip(t_s, frame["time_s"].iloc[0], frame["time_s"].iloc[-1]))
    return float(np.interp(t, frame["time_s"], frame[column]))


def force_at_conversion(frame: pd.DataFrame, column: str, t_s: float) -> float:
    # Sample truth at the simulated conversion-ready timestamp. The HX711
    # datasheet gives startup/reset/channel-change settling, not a normal-run
    # transfer function; do not pretend that settling time is a boxcar filter.
    return model_value(frame, column, t_s)


def converter_times(sps: int, phase_ms: float, ppm: float, jitter_ms: float,
                    rng: np.random.Generator) -> list[tuple[int, float]]:
    period_ms = 1000.0 / sps * (1.0 + ppm * 1e-6)
    count = int(math.ceil(SAMPLE_DURATION_S * sps)) + 4
    ideal = phase_ms + np.arange(1, count + 1, dtype=float) * period_ms
    jitter = rng.normal(0.0, jitter_ms, size=count)
    quantized = np.rint(ideal + jitter).astype(np.int64)
    result, previous = [], -1
    for tick in quantized.tolist():
        tick = max(previous + 1, int(tick))
        previous = tick
        if 0 < tick <= SAMPLE_DURATION_S * 1000:
            result.append((tick, tick / 1000.0))
    return result


def thermal_error(force_n: float, temp_delta: float, zero_coeff: float, span_coeff: float) -> float:
    return CELL_FS_N * zero_coeff * temp_delta / 10.0 + force_n * span_coeff * temp_delta / 10.0


def signal_force(force_n: float, t_s: float, contact_s: float, sensor: dict,
                 scenario: Scenario, env_noise_n: float) -> float:
    pos = max(0.0, force_n)
    frac = pos / CELL_FS_N
    nonlinear = CELL_FS_N * sensor["nonlinearity_fraction"] * frac * frac
    since_contact = max(0.0, t_s - contact_s)
    creep = CELL_FS_N * sensor["creep_fraction_at_180s"] * min(since_contact / 180.0, 1.0)
    temp = scenario.temperature_start_c + (
        scenario.temperature_end_c - scenario.temperature_start_c
    ) * min(max(t_s / SAMPLE_DURATION_S, 0.0), 1.0)
    temp_drift = thermal_error(
        pos, temp - scenario.temperature_start_c,
        sensor["zero_temp_coeff_fraction_per_10c"],
        sensor["span_temp_coeff_fraction_per_10c"],
    )
    return pos + nonlinear + creep + temp_drift + env_noise_n


def calibrate_sensor(side: str, true_counts_per_kg: float, zero_offset_counts: float,
                     noise_sigma_counts: float, rng: np.random.Generator) -> tuple[dict, float, list[dict]]:
    # Mirrors the app's per-cell 10-read zero + known-load calibration shape.
    # These are generated reference readings, not a physical calibration.
    zero = np.rint(zero_offset_counts + rng.normal(0, noise_sigma_counts, 10)).astype(np.int64)
    reference_mass_kg = 2.0
    force_n = reference_mass_kg * G
    load_error_n = CELL_FS_N * rng.uniform(-0.0003, 0.0003)
    loaded = zero_offset_counts + (force_n + load_error_n) / G * true_counts_per_kg
    loaded = np.rint(loaded + rng.normal(0, noise_sigma_counts, 10)).astype(np.int64)
    records = [
        {"side": side, "calibration_id": f"synthetic-cal-{side}-v2",
         "reading_index": i + 1, "step": "unloaded_zero", "reference_mass_kg": 0.0,
         "raw_counts": int(value), "data_origin": "SYNTHETIC_NOT_MEASURED"}
        for i, value in enumerate(zero)
    ] + [
        {"side": side, "calibration_id": f"synthetic-cal-{side}-v2",
         "reading_index": i + 1, "step": "known_load", "reference_mass_kg": reference_mass_kg,
         "raw_counts": int(value), "data_origin": "SYNTHETIC_NOT_MEASURED"}
        for i, value in enumerate(loaded)
    ]
    calibration = {
        "zero": stats(zero.astype(float).tolist()), "loaded": stats(loaded.astype(float).tolist()),
        "referenceMassKg": reference_mass_kg,
        "countsPerKg": (float(np.mean(loaded)) - float(np.mean(zero))) / reference_mass_kg,
        "id": f"synthetic-cal-{side}-v2",
        "createdAt": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
    }
    session_zero = zero_offset_counts + float(np.mean(rng.normal(0, noise_sigma_counts, 10)))
    return calibration, session_zero, records


def moving_pair_window(first: float, last: float, points: list[float]) -> dict:
    if not points:
        return {"leading": None, "trailing": None, "between": None, "longest": last - first}
    points = sorted(points)
    leading, trailing = points[0] - first, last - points[-1]
    between = max((b - a for a, b in zip(points, points[1:])), default=None)
    values = [v for v in (leading, trailing, between) if v is not None]
    return {"leading": leading, "trailing": trailing, "between": between, "longest": max(values)}


def simulate(scenario: Scenario, truth: pd.DataFrame, output_dir: Path) -> dict:
    rng = np.random.default_rng(scenario.seed)
    sensitivity_mv_v = {"left": 0.94, "right": 1.06}
    bridge_sign = {"left": 1, "right": -1}
    sensors, calibrations, session_zero, calibration_records = {}, {}, {}, []
    for side in ("left", "right"):
        rate = getattr(scenario, f"{side}_sps")
        scale = signed_scale_counts_per_kg(sensitivity_mv_v[side], bridge_sign[side])
        noise = noise_counts_rms(rate)
        zero_offset = bridge_sign[side] * 0.0005 * CELL_FS_N / G * abs(scale)
        sensor = {
            "side": side, "sps": rate, "true_counts_per_kg": scale,
            "zero_offset_counts": zero_offset, "noise_sigma_counts": noise,
            "nonlinearity_fraction": scenario.nonlinearity_pct_fs / 100.0 * (1 if side == "left" else -1),
            "creep_fraction_at_180s": scenario.creep_pct_fs_at_180s / 100.0 * (-1 if side == "left" else 1),
            "zero_temp_coeff_fraction_per_10c": scenario.zero_temp_coeff_pct_fs_per_10c / 100.0 * (1 if side == "left" else -1),
            "span_temp_coeff_fraction_per_10c": scenario.span_temp_coeff_pct_per_10c / 100.0 * (-1 if side == "left" else 1),
        }
        sensors[side] = sensor
        cal, tare, raw_calibration = calibrate_sensor(side, scale, zero_offset, noise, rng)
        calibrations[side], session_zero[side] = cal, tare
        calibration_records.extend(raw_calibration)

    context = {
        "id": f"synthetic-v2-{scenario.scenario_id}",
        "deviceId": DEVICE_ID, "firmware": FIRMWARE,
        "startedAt": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
        "profile": {
            "sensorIds": {"left": "SYNTHETIC-HX711-LEFT", "right": "SYNTHETIC-HX711-RIGHT"},
            "calibrations": calibrations, "mmPerEncoderRev": str(LEAD_MM_PER_REV), "sign": 1,
        },
        "zero": session_zero, "pairSkewMs": 25,
    }

    clock_rng = np.random.default_rng(scenario.seed + 500)
    conv = {
        "left": converter_times(scenario.left_sps, scenario.left_phase_ms,
                                scenario.left_clock_ppm, scenario.timing_jitter_ms, clock_rng),
        "right": converter_times(scenario.right_sps, scenario.right_phase_ms,
                                 scenario.right_clock_ppm, scenario.timing_jitter_ms, clock_rng),
    }
    by_tick: dict[int, set[str]] = {}
    for side in ("left", "right"):
        for tick, _ in conv[side]:
            by_tick.setdefault(tick, set()).add(side)
    heartbeat = set(range(100, int(SAMPLE_DURATION_S * 1000) + 1, 100))
    sample_ticks = set(by_tick) | heartbeat
    hello_ticks = set(range(0, int(SAMPLE_DURATION_S * 1000) + 1, 1000))
    state = {
        side: {"seen": False, "raw": 0, "t_ms": 0, "index": 0, "faults": 0,
               "fault": False, "settle_from_ms": 0, "env": 0.0,
               "env_sigma_n": CELL_FS_N * scenario.environment_noise_rms_pct_fs / 100.0}
        for side in ("left", "right")
    }
    sequence, elapsed_ms, previous_tick = 0, 0, None
    encoder_ref_valid, encoder_t_ms, encoder_raw, encoder_delta = True, 0, 0, 0
    encoder_events = {}
    inl_amp = scenario.encoder_inl_amplitude_deg * 4096.0 / 360.0
    truth_t = np.asarray(truth["time_s"], dtype=float)
    drive = np.asarray(truth["driveDisplacement"], dtype=float)
    raw_angle_prev = None
    last_good_encoder_ms = None
    raw_lines: list[str] = []
    rows: list[dict] = []
    samples_received: list[dict] = []
    receipt_times: list[float] = []
    paired_times: list[float] = []
    paired_forces: list[float] = []
    eligible_frames = 0
    missed = 0
    last_hello = -1
    contact_idx = np.flatnonzero(np.asarray(truth["trueTotal"]) > 0.01)
    contact_s = float(truth["time_s"].iloc[int(contact_idx[0])]) if len(contact_idx) else 0.0
    storage_failure_ms = (
        int(round(scenario.host_storage_failure_s * 1000))
        if scenario.host_storage_failure_s is not None else None
    )

    # Encoder is polled every 20 ms, matching the firmware. A simulated ZERO
    # was issued after its first successful poll and before capture.
    for poll_ms in range(20, int(SAMPLE_DURATION_S * 1000) + 1, 20):
        t = poll_ms / 1000.0
        bad = scenario.encoder_bad_field_window_s
        if bad is not None and bad[0] <= t < bad[1]:
            encoder_ref_valid = False
            encoder_events[poll_ms] = {
                "ok": False, "status": 0x10, "t_ms": encoder_t_ms,
                "raw": encoder_raw, "delta": encoder_delta, "referenced": False,
            }
            continue
        shaft = float(np.interp(t - 0.0022, truth_t, drive))
        revs = shaft / LEAD_MM_PER_REV
        noise_deg = rng.normal(0.0, 0.015)
        angle = revs * 4096.0 + inl_amp * math.sin(2 * math.pi * revs + 0.63)
        angle += noise_deg * 4096.0 / 360.0
        new_raw = int(np.rint(angle)) % 4096
        if raw_angle_prev is None:
            encoder_raw, raw_angle_prev, encoder_delta = new_raw, new_raw, 0
            encoder_t_ms, last_good_encoder_ms = poll_ms, poll_ms
        else:
            dt = poll_ms - int(last_good_encoder_ms)
            delta = new_raw - int(raw_angle_prev)
            if delta > 2048:
                delta -= 4096
            if delta < -2048:
                delta += 4096
            bound = dt * 4096 * 4 // 1000 + 8 if dt <= 100 else 0
            if dt > 100 or abs(delta) >= 2048 or abs(delta) > bound:
                encoder_ref_valid = False
            elif encoder_ref_valid:
                encoder_delta += delta
            encoder_raw, raw_angle_prev = new_raw, new_raw
            encoder_t_ms, last_good_encoder_ms = poll_ms, poll_ms
        encoder_events[poll_ms] = {
            "ok": True, "status": 0x20, "t_ms": encoder_t_ms,
            "raw": encoder_raw, "delta": encoder_delta, "referenced": encoder_ref_valid,
        }

    conversion_lookup = {side: {tick: ideal for tick, ideal in conv[side]} for side in ("left", "right")}
    for tick in sorted(sample_ticks | hello_ticks):
        if storage_failure_ms is not None and tick >= storage_failure_ms:
            break
        # The firmware emits an immediate and then periodic hello. Ordering at
        # exact tick ties is harmless to the importer; samples remain sequenced.
        if tick in hello_ticks and tick != last_hello:
            raw_lines.append(json.dumps({
                "type": "hello", "protocol": "fdm-loadrig", "protocol_version": 2,
                "firmware_version": FIRMWARE, "device_id": DEVICE_ID, "motion_enabled": False,
            }, separators=(",", ":")))
            last_hello = tick
        if tick not in sample_ticks:
            continue

        new = {"left": False, "right": False}
        for side in ("left", "right"):
            ideal_s = conversion_lookup[side].get(tick)
            if ideal_s is None:
                continue
            st = state[side]
            no_ready = scenario.no_ready_window_s
            if no_ready and no_ready[0] == side and no_ready[1] <= tick / 1000 < no_ready[2]:
                continue
            stuck_low = scenario.stuck_low_window_s
            if stuck_low and stuck_low[0] == side and stuck_low[1] <= tick / 1000 < stuck_low[2]:
                if not st["fault"]:
                    st["faults"] += 1
                    st["fault"], st["seen"] = True, False
                continue
            if st["fault"]:
                st["fault"] = False
                st["settle_from_ms"] = tick
                continue
            # The current firmware imposes 400 ms at both converter rates.
            if tick - st["settle_from_ms"] < 400:
                continue
            st["index"] += 1
            st["t_ms"], st["seen"], new[side] = tick, True, True
            column = "plant.leftTrue" if side == "left" else "plant.rightTrue"
            force_n = force_at_conversion(truth, column, ideal_s)
            if st["env_sigma_n"]:
                st["env"] = 0.92 * st["env"] + rng.normal(
                    0.0, st["env_sigma_n"] * math.sqrt(1 - 0.92**2)
                )
            sensed_force = signal_force(force_n, ideal_s, contact_s, sensors[side],
                                        scenario, st["env"])
            true_counts = sensed_force / G * sensors[side]["true_counts_per_kg"]
            true_counts += sensors[side]["zero_offset_counts"]
            true_counts += rng.normal(0.0, sensors[side]["noise_sigma_counts"])
            sat = scenario.saturation
            if sat and sat[0] == side and sat[1] <= tick / 1000 < sat[2]:
                st["raw"] = HX_MAX
            else:
                st["raw"] = int(np.clip(np.rint(true_counts), HX_MIN, HX_MAX))

        if not (new["left"] or new["right"] or tick in heartbeat):
            continue
        sequence = (sequence + 1) & 0xFFFFFFFF
        if previous_tick is None:
            elapsed_ms = 0
        else:
            elapsed_ms += tick - previous_tick
        previous_tick = tick

        enc = encoder_events.get((tick // 20) * 20, {
            "ok": False, "status": -1, "t_ms": 0, "raw": 0, "delta": 0, "referenced": False,
        })
        encoder_ok = bool(enc["ok"] and tick - int(enc["t_ms"]) <= 100)
        position_valid = bool(encoder_ok and enc["referenced"])
        age = {
            side: tick - state[side]["t_ms"] if state[side]["seen"] else 999999
            for side in ("left", "right")
        }
        valid = {
            side: bool(state[side]["seen"] and age[side] <= 350
                       and HX_MIN < state[side]["raw"] < HX_MAX)
            for side in ("left", "right")
        }
        sample = {
            "type": "sample", "seq": sequence, "t_ms": tick & 0xFFFFFFFF,
            "left_t_ms": state["left"]["t_ms"] & 0xFFFFFFFF,
            "right_t_ms": state["right"]["t_ms"] & 0xFFFFFFFF,
            "left_new": new["left"], "right_new": new["right"],
            "left_age_ms": age["left"], "right_age_ms": age["right"],
            "left_raw": int(state["left"]["raw"]), "right_raw": int(state["right"]["raw"]),
            "left_valid": valid["left"], "right_valid": valid["right"],
            "left_index": state["left"]["index"], "right_index": state["right"]["index"],
            "left_faults": state["left"]["faults"], "right_faults": state["right"]["faults"],
            "encoder_ok": encoder_ok, "encoder_status": int(enc["status"]),
            "encoder_t_ms": int(enc["t_ms"]) & 0xFFFFFFFF,
            "position_valid": position_valid, "encoder_raw": int(enc["raw"]) & 0xFFF,
            "encoder_delta_counts": int(enc["delta"]), "encoder_reference": 1,
            "stop_latched": False, "lower_endstop_open": False,
            "lower_endstop_stable": True, "lower_endstop_edges": 0,
            "tx_dropped": 0, "format_faults": 0,
        }
        strict_force = None
        skew = abs(sample["left_age_ms"] - sample["right_age_ms"])
        if (sample["left_valid"] and sample["right_valid"]
                and sample["left_age_ms"] <= 350 and sample["right_age_ms"] <= 350
                and skew <= 25 and (sample["left_new"] or sample["right_new"])):
            strict_force = (
                (sample["left_raw"] - session_zero["left"])
                / calibrations["left"]["countsPerKg"] * G
                + (sample["right_raw"] - session_zero["right"])
                / calibrations["right"]["countsPerKg"] * G
            )

        miss_window = scenario.usb_drop_window_s
        drop = bool(miss_window and miss_window[0] <= tick / 1000 < miss_window[1])
        if drop:
            missed += 1
            continue

        samples_received.append(sample)
        line = json.dumps(sample, separators=(",", ":"))
        frame_index = len(raw_lines)
        raw_lines.append(line)
        host_delay = max(0.0, rng.normal(2.0, 0.5))
        receipt_times.append(tick + host_delay)
        if new["left"] or new["right"]:
            eligible_frames += 1
        if strict_force is not None:
            paired_times.append(elapsed_ms)
            paired_forces.append(float(strict_force))
        rows.append({
            "time_s": elapsed_ms / 1000.0, "device_time_ms": tick,
            "sequence": sequence, "raw_frame_index": frame_index,
            "left_raw": sample["left_raw"], "right_raw": sample["right_raw"],
            "left_t_ms": sample["left_t_ms"], "right_t_ms": sample["right_t_ms"],
            "left_age_ms": sample["left_age_ms"], "right_age_ms": sample["right_age_ms"],
            "left_valid": sample["left_valid"], "right_valid": sample["right_valid"],
            "left_new": sample["left_new"], "right_new": sample["right_new"],
            "left_index": sample["left_index"], "right_index": sample["right_index"],
            "force_total_n_estimate": "" if strict_force is None else float(strict_force),
            "encoder_raw": sample["encoder_raw"], "encoder_t_ms": sample["encoder_t_ms"],
            "position_valid": sample["position_valid"],
            "encoder_delta_counts": sample["encoder_delta_counts"],
            "estimated_screw_travel_mm": (
                sample["encoder_delta_counts"] * LEAD_MM_PER_REV / 4096.0
                if sample["position_valid"] else ""
            ),
            "raw_json": line, "host_elapsed_ms": tick + host_delay,
        })

    raw = "\n".join(raw_lines) + ("\n" if raw_lines else "")
    raw_hash = sha256(raw.encode("utf-8"))
    capture_id = context["id"]
    incomplete = missed > 0 or storage_failure_ms is not None
    observed_peak = max(paired_forces) if paired_forces else None
    truth_peak = float(truth["trueTotal"].max())
    paired_points = [row["time_s"] * 1000 for row in rows if row["force_total_n_estimate"] != ""]
    first_ms = min((row["time_s"] * 1000 for row in rows), default=0.0)
    last_ms = max((row["time_s"] * 1000 for row in rows), default=0.0)
    dev = moving_pair_window(first_ms, last_ms, paired_points)
    host_duration_ms = (
        storage_failure_ms if storage_failure_ms is not None else SAMPLE_DURATION_S * 1000.0
    )
    host = moving_pair_window(0.0, host_duration_ms, receipt_times)
    peak = {
        "peak_verified": False, "eligible_frames": eligible_frames,
        "paired_samples": len(paired_forces), "observed_paired_max_n": observed_peak,
        "sample_span_ms": last_ms - first_ms if rows else None,
        "max_paired_interval_ms": dev["between"], "leading_unpaired_ms": dev["leading"],
        "trailing_unpaired_ms": dev["trailing"], "max_uncovered_interval_ms": dev["longest"],
        "host_recording_duration_ms": host_duration_ms,
        "host_time_to_first_pair_ms": host["leading"], "host_time_after_last_pair_ms": host["trailing"],
        "host_max_uncovered_interval_ms": host["longest"],
        "note": "Synthetic pair coverage only; simulated timestamps and sample maxima do not prove a physical peak.",
    }
    bundle = {
        "schema_version": 3, "experimental_status": "draft_raw_capture",
        "data_origin": "SYNTHETIC_NOT_MEASURED",
        "status": "incomplete" if incomplete else "completed",
        "reason": (
            "Synthetic host-side storage failure; earlier committed frames retained as incomplete."
            if storage_failure_ms is not None else
            "Synthetic host-side frame omission; retained as an incomplete acquisition example."
            if missed else "Synthetic acquisition ended normally."
        ),
        "context": context, "frames": len(raw_lines), "missed": missed, "malformed": 0,
        "tx_drops": 0, "format_faults": 0,
        "storage_failures": int(storage_failure_ms is not None),
        "hostDurationMs": host_duration_ms,
        "frames_committed": len(raw_lines), "stored_indices_contiguous": True,
        "force_peak_observability": peak, "raw_jsonl_sha256": raw_hash, "raw_jsonl": raw,
    }

    capture_bytes = (json.dumps(bundle, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    folder = output_dir / "captures" / scenario.scenario_id
    folder.mkdir(parents=True, exist_ok=True)
    capture_path = folder / f"{scenario.scenario_id}.json"
    capture_path.write_bytes(capture_bytes)
    (folder / f"{scenario.scenario_id}_raw.jsonl").write_text(raw, encoding="utf-8", newline="")
    trace_path = folder / f"{scenario.scenario_id}_strict_preview.csv"
    with trace_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\r\n", quoting=csv.QUOTE_ALL)
        writer.writerow(["time_s", "device_time_ms", "sequence", "raw_frame_index", "force_total_n_estimate"])
        for row in rows:
            writer.writerow([
                f'{row["time_s"]:.3f}', row["device_time_ms"], row["sequence"],
                row["raw_frame_index"], row["force_total_n_estimate"],
            ])

    metadata = {
        "source_origin": "synthetic", "evidence_type": "raw_measurement",
        "source_record_id": capture_id,
        "source_location": f"rig-capture SHA-256 {sha256(capture_bytes)}; raw JSONL SHA-256 {raw_hash}",
        "machine": {
            "instrument_id": DEVICE_ID, "displacement_method": "force_only",
            "displacement_reference": "Force only; shaft travel is not specimen deflection",
        },
        "csv": {
            "encoding": "utf-8-sig", "delimiter": ",", "decimal": ".", "header_line": 1,
            "unit_row": None, "time_column": "time_s", "time_unit": "s",
            "force_column": "force_total_n_estimate", "force_unit": "N",
            "direct_column": None, "crosshead_column": None,
        },
        "window": {"loading_start_row": 2, "loading_end_row": max(2, len(rows) + 1)},
    }
    if incomplete:
        metadata["exclusion_reason"] = "incomplete_rig_capture"
    (folder / f"{scenario.scenario_id}_suggested_import_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    calibration_path = folder / f"{scenario.scenario_id}_calibration_readings.csv"
    with calibration_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=[
            "side", "calibration_id", "reading_index", "step", "reference_mass_kg",
            "raw_counts", "data_origin",
        ], lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(calibration_records)
    model_truth = truth.copy()
    model_truth["data_origin"] = "SYNTHETIC_MODEL_TRUTH"
    model_truth.to_csv(folder / f"{scenario.scenario_id}_separate_model_truth.csv",
                       index=False, float_format="%.8f")

    summary = {
        "scenario_id": scenario.scenario_id, "capture_sha256": sha256(capture_bytes),
        "raw_jsonl_sha256": raw_hash, "capture_bytes": len(capture_bytes),
        "calibration_readings_sha256": sha256(calibration_path.read_bytes()),
        "model": scenario.model, "description": scenario.description,
        "left_sps_nominal": scenario.left_sps, "right_sps_nominal": scenario.right_sps,
        "left_clock_ppm_assumed": scenario.left_clock_ppm,
        "right_clock_ppm_assumed": scenario.right_clock_ppm,
        "phase_ms_assumed": {"left": scenario.left_phase_ms, "right": scenario.right_phase_ms},
        "captured_protocol_lines": len(raw_lines),
        "retained_sample_frames": len(samples_received),
        "device_sample_sequence_gaps": missed,
        "strict_pairs": len(paired_forces),
        "strict_pair_fraction_of_sample_frames": (
            len(paired_forces) / max(1, len(samples_received))
        ),
        "maximum_observed_strict_pair_force_N": observed_peak,
        "mechanical_model_max_force_N": truth_peak,
        "paired_max_minus_model_peak_N": None if observed_peak is None else observed_peak - truth_peak,
        "peak_verified": False, "capture_status": bundle["status"],
        "loss_counters": {
            "missed": missed, "malformed": 0, "tx_drops": 0,
            "format_faults": 0, "storage_failures": int(storage_failure_ms is not None),
        },
        "encoder_position_valid_samples": sum(bool(s["position_valid"]) for s in samples_received),
        "left_fault_count_max": max((s["left_faults"] for s in samples_received), default=0),
        "right_fault_count_max": max((s["right_faults"] for s in samples_received), default=0),
        "scenario_parameters": asdict(scenario),
    }
    return {"summary": summary, "rows": rows, "truth": truth, "trace_path": trace_path,
            "capture_path": capture_path, "scenario": scenario, "samples": samples_received}


def make_plot(results: list[dict], output_dir: Path) -> Path:
    by_id = {r["scenario"].scenario_id: r for r in results}
    fig, axs = plt.subplots(2, 2, figsize=(15, 10), layout="constrained")
    for key, label in [
        ("flat_nominal_10sps_aligned", "Flat assumption"),
        ("upright_nominal_10sps_aligned", "Upright assumption"),
    ]:
        r = by_id[key]
        gt = r["truth"]
        axs[0, 0].plot(gt["time_s"], gt["trueTotal"], lw=1.8, label=f"{label} model truth")
        trace = pd.read_csv(r["trace_path"])
        axs[0, 0].scatter(trace["time_s"], pd.to_numeric(trace["force_total_n_estimate"], errors="coerce"),
                          s=5, alpha=0.6, label=f"{label} strict pairs")
    axs[0, 0].set(title="Paired force against separate model truth", xlabel="Model time (s)", ylabel="Force (N)")

    rate_ids = [
        ("flat_nominal_10sps_aligned", "Aligned 10/10"),
        ("flat_10sps_phase_40ms", "40 ms phase"),
        ("flat_10sps_clock_mismatch", "Phase + drift"),
        ("flat_mixed_10_and_80sps", "10/80 SPS"),
        ("flat_both_80sps", "80/80 SPS"),
    ]
    values = [by_id[name]["summary"]["strict_pair_fraction_of_sample_frames"] * 100 for name, _ in rate_ids]
    axs[0, 1].bar([label for _, label in rate_ids], values, color="#2574A9",
                  label="strict pair availability")
    axs[0, 1].set(title="Strict paired frames by timing scenario", ylabel="Paired frames (%)", ylim=(0, 100))
    axs[0, 1].tick_params(axis="x", rotation=24)
    for i, value in enumerate(values):
        axs[0, 1].text(i, value + 1.5, f"{value:.0f}%", ha="center", fontsize=8)

    for key, label in [
        ("right_converter_no_ready_2s", "No-ready"),
        ("right_converter_stuck_low_recovery", "Stuck-low + settle"),
    ]:
        samples = by_id[key]["samples"]
        times = np.asarray([s["t_ms"] / 1000 for s in samples])
        valid = np.asarray([s["right_valid"] for s in samples], dtype=int)
        axs[1, 0].step(times, valid, where="post", label=label, lw=1.3)
    axs[1, 0].set(xlim=(45, 51), ylim=(-0.1, 1.1), title="Right-channel valid flag during faults",
                  xlabel="Time (s)", ylabel="right_valid (1=yes)")
    axs[1, 0].axvspan(47, 49, color="#c0392b", alpha=0.12, label="Fault window")

    r = by_id["encoder_one_degree_inl_envelope"]
    samples = r["samples"]
    times = np.asarray([s["t_ms"] / 1000 for s in samples])
    estimate = np.asarray([s["encoder_delta_counts"] * LEAD_MM_PER_REV / 4096 for s in samples])
    ref_travel = float(np.interp(0.020, r["truth"]["time_s"], r["truth"]["driveDisplacement"]))
    truth_travel = np.interp(times, r["truth"]["time_s"], r["truth"]["driveDisplacement"]) - ref_travel
    axs[1, 1].plot(times, (estimate - truth_travel) * 1000, lw=1.1, color="#9b59b6",
                   label="encoder estimate − model travel")
    axs[1, 1].set(title="Encoder-derived screw-travel error envelope", xlabel="Time (s)", ylabel="Error (µm)")
    axs[1, 1].text(0.02, 0.04, "Shaft travel only; not specimen midspan deflection",
                   transform=axs[1, 1].transAxes, fontsize=8)
    for ax in axs.flat:
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8, loc="best")
    fig.suptitle("SYNTHETIC V2.1 — uncalibrated simulated acquisition", fontweight="bold")
    path = output_dir / "SYNTHETIC_V2_1_acquisition_overview.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    models = prepare_inputs()
    source_run_names = ("generate_synthetic.py", "SyntheticGeneration.mo", "generate.mos",
                        "openmodelica.log", "README_SYNTHETIC.md")
    if SOURCE_ZIP.exists():
        with zipfile.ZipFile(SOURCE_ZIP) as archive:
            model_source = archive.read("SOP3PB.mo")
            run_sources = {name: archive.read(name) for name in source_run_names}
            archive_hash = sha256(SOURCE_ZIP.read_bytes())
    elif (ROOT / "SOP3PB.mo").exists() and all((ROOT / "source_run" / n).exists() for n in source_run_names):
        model_source = (ROOT / "SOP3PB.mo").read_bytes()
        run_sources = {name: (ROOT / "source_run" / name).read_bytes() for name in source_run_names}
        source_manifest = ROOT / "manifest.json"
        archive_hash = (
            json.loads(source_manifest.read_text(encoding="utf-8")).get("source_model_archive_sha256", "")
            if source_manifest.exists() else ""
        )
    else:
        raise FileNotFoundError(
            f"Need {SOURCE_ZIP} or bundled SOP3PB.mo, source_run files and input_ground_truth."
        )
    source_hash = sha256(model_source)
    (output_dir / "SOP3PB.mo").write_bytes(model_source)
    source_run = output_dir / "source_run"
    source_run.mkdir()
    for name, content in run_sources.items():
        (source_run / name).write_bytes(content)
    copy_dir = output_dir / "input_ground_truth"
    copy_dir.mkdir()
    for model, frame in models.items():
        frame.to_csv(copy_dir / f"SYNTHETIC_{model}_ground_truth.csv", index=False, float_format="%.8f")

    results = [simulate(s, models[s.model], output_dir) for s in SCENARIOS]
    plot_path = make_plot(results, output_dir)
    summaries = [r["summary"] for r in results]
    (output_dir / "scenario_summary.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    pd.DataFrame(summaries).drop(columns=["scenario_parameters"]).to_csv(
        output_dir / "scenario_summary.csv", index=False
    )
    manifest = {
        "title": "Synthetic 3PB protocol-2 acquisition V2.1",
        "data_origin": "SYNTHETIC_NOT_MEASURED",
        "generated_at": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
        "source_model_sha256": source_hash,
        "source_model_archive_sha256": archive_hash,
        "firmware_contract_reviewed": {
            "version": FIRMWARE, "protocol": "fdm-loadrig v2",
            "device_id_is_fictional": True,
            "source_file": "firmware/blackpill_f401cc/src/main.cpp",
            "sample_emission": "new conversion on either channel or 100 ms heartbeat",
            "firmware_hx_settle_gate_ms": 400, "hx_stale_ms": 350,
            "encoder_poll_ms": 20, "encoder_stale_ms": 100, "strict_pair_skew_ms": 25,
        },
        "reviewed_repository_snapshot": {
            "commit": "c9930482a7b45145693e2d264ae930295784c8b9",
            "firmware_main_cpp_sha256": "ca9b351680d7552e6d85676e40bc84701efe07072283e2c0b4625a95f7d00976",
            "firmware_readme_sha256": "aa698c1ac4d42d22ab59ddba052355fdaafa2b4ee3f3eaca20414211aad22d2d",
            "python_rig_importer_sha256": "15c40295189a98c0dbe3ba60c4bf2ba0d4bc9f0b51ea72de5826249d78fa3c48",
            "typescript_rig_importer_sha256": "fe971fccaa72363c7d7b7e9ac546f0af0e347525f8b75b556061c5fa5a689016",
        },
        "sensor_model": {
            "load_cell_capacity_assumed_kg_each": CAPACITY_KG,
            "rated_output_mv_v_nominal": 1.0,
            "rated_output_mv_v_example_cells": {"left": 0.94, "right": 1.06},
            "excitation_and_avdd_v_assumed": 5.0, "hx711_gain_assumed": 128,
            "hx711_input_noise_source": "AVIA HX711 V2.0 datasheet typical input noise",
            "hx711_conversion_value_model": "Model force sampled at the simulated conversion-ready timestamp; normal-run filter/step response is uncharacterized",
            "hx711_input_noise_distribution": "Gaussianized typical RMS noise; exact board/system noise distribution is unmeasured",
            "as5600_noise_assumption": "0.015 degree RMS for datasheet slow-filter condition",
            "lead_mm_per_rev_assumed": LEAD_MM_PER_REV,
            "calibration": "synthetic 10-reading unloaded zero + synthetic 2 kg reference load",
        },
        "scenario_count": len(results), "plot": plot_path.name,
        "software_tests_run": False, "physical_calibration_or_validation": False,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "output_dir": str(output_dir), "scenario_count": len(results),
        "plot": str(plot_path), "summaries": summaries,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
