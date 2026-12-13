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
    environment_noise_rms_pct_fs: float = 0.005
    common_noise_rms_pct_fs: float = 0.003
    sensor_error_mode: str = "bounded"
    creep_pct_fs_at_180s: float = 0.05
    creep_time_constant_s: float = 60.0
    nonlinearity_pct_fs: float = 0.05
    hysteresis_pct_fs: float = 0.05
    repeatability_pct_fs: float = 0.03
    zero_balance_pct_fs: float = 0.1
    temperature_start_c: float = 20.0
    temperature_end_c: float = 20.0
    zero_temp_coeff_pct_fs_per_10c: float = 0.05
    span_temp_coeff_pct_per_10c: float = 0.05
    noise_correlation_time_s: float = 0.25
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
    Scenario("flat_cell_characterization_envelope", environment_noise_rms_pct_fs=0.005,
             common_noise_rms_pct_fs=0.003, creep_pct_fs_at_180s=0.05,
             nonlinearity_pct_fs=0.05, seed=8116,
             description="Seeded per-cell bounded sensor realization for calibration, hysteresis, repeatability and timed creep characterization."),
    Scenario("flat_cell_tolerance_corner_stress", environment_noise_rms_pct_fs=0.005,
             common_noise_rms_pct_fs=0.003, sensor_error_mode="tolerance_corner",
             creep_pct_fs_at_180s=0.05, nonlinearity_pct_fs=0.05,
             seed=8117,
             description="Seeded component-limit stress; simultaneous limits are not the supplier combined-error guarantee or a likely cell."),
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
    # V3 may supply explicitly assumed, precomputed sensor dynamics.
    # The original V2.2 truth sampling is unchanged without this column.
    sensor_column = column + "_sensor_input"
    return model_value(frame, sensor_column if sensor_column in frame else column, t_s)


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


def draw_error_fraction(limit_pct: float, mode: str, rng: np.random.Generator) -> float:
    """Draw one reproducible signed component within its declared envelope."""
    limit_pct = abs(float(limit_pct))
    if limit_pct <= 0.0:
        return 0.0
    if mode == "tolerance_corner":
        return float(rng.choice((-1.0, 1.0))) * limit_pct / 100.0
    return float(rng.uniform(-limit_pct, limit_pct)) / 100.0


def advance_ar1(previous: float, sigma: float, dt_s: float, tau_s: float,
                rng: np.random.Generator) -> float:
    """Stationary AR(1) update whose physical correlation time is rate invariant."""
    if sigma <= 0.0:
        return 0.0
    dt = max(0.0, float(dt_s))
    phi = math.exp(-dt / max(float(tau_s), 1e-9))
    return phi * previous + rng.normal(0.0, sigma * math.sqrt(max(0.0, 1.0 - phi * phi)))


def signal_force(force_n: float, t_s: float, sensor: dict, scenario: Scenario,
                 env_noise_n: float, dt_s: float, repeatability_fraction: float | None = None) -> float:
    pos = max(0.0, force_n)
    frac = pos / CELL_FS_N
    nonlinear = CELL_FS_N * sensor["nonlinearity_fraction"] * frac * frac
    # A first-order load-following state creeps during a sustained load and
    # recovers exponentially after unloading. Normalize the step response so
    # its value at 180 s equals the declared full-scale creep term.
    tau = max(scenario.creep_time_constant_s, 1e-9)
    target_creep = (CELL_FS_N * sensor["creep_fraction_at_180s"] * frac
                    / (1.0 - math.exp(-180.0 / tau)))
    sensor["creep_state_n"] += (target_creep - sensor["creep_state_n"]) * (
        1.0 - math.exp(-max(0.0, dt_s) / tau)
    )
    creep = sensor["creep_state_n"]
    delta = pos - sensor.get("last_force_n", 0.0)
    if abs(delta) > max(1e-9, CELL_FS_N * 1e-7):
        sensor["loading_direction"] = 1.0 if delta > 0 else -1.0
    sensor["last_force_n"] = pos
    hysteresis = (sensor["loading_direction"] * CELL_FS_N
                  * sensor["hysteresis_fraction"] * 0.5 * min(frac, 1.0))
    repeatability = pos * (sensor["repeatability_fraction"] if repeatability_fraction is None
                           else repeatability_fraction)
    temp = scenario.temperature_start_c + (
        scenario.temperature_end_c - scenario.temperature_start_c
    ) * min(max(t_s / SAMPLE_DURATION_S, 0.0), 1.0)
    temp_drift = thermal_error(
        pos, temp - scenario.temperature_start_c,
        sensor["zero_temp_coeff_fraction_per_10c"],
        sensor["span_temp_coeff_fraction_per_10c"],
    )
    return pos + nonlinear + creep + hysteresis + repeatability + temp_drift + env_noise_n


def calibrate_sensor(side: str, sensor: dict, noise_sigma_counts: float,
                     rng: np.random.Generator) -> tuple[dict, float, list[dict], list[dict]]:
    # Mirrors the app's per-cell 10-read zero + known-load calibration shape.
    # These are generated reference readings, not a physical calibration.
    zero_offset_counts = sensor["zero_offset_counts"]
    zero = np.rint(zero_offset_counts + rng.normal(0, noise_sigma_counts, 10)).astype(np.int64)
    reference_mass_kg = 2.0
    force_n = reference_mass_kg * G
    frac = force_n / CELL_FS_N
    calibration_force = force_n + CELL_FS_N * sensor["nonlinearity_fraction"] * frac * frac
    calibration_force += (CELL_FS_N * sensor["hysteresis_fraction"] * 0.5 * frac)
    loaded = zero_offset_counts + calibration_force / G * sensor["true_counts_per_kg"]
    loaded = np.rint(loaded + rng.normal(0, noise_sigma_counts, 10)).astype(np.int64)
    records = [
        {"side": side, "calibration_id": f"synthetic-cal-{side}-v2.2",
         "reading_index": i + 1, "step": "unloaded_zero", "reference_mass_kg": 0.0,
         "raw_counts": int(value), "data_origin": "SYNTHETIC_NOT_MEASURED"}
        for i, value in enumerate(zero)
    ] + [
        {"side": side, "calibration_id": f"synthetic-cal-{side}-v2.2",
         "reading_index": i + 1, "step": "known_load", "reference_mass_kg": reference_mass_kg,
         "raw_counts": int(value), "data_origin": "SYNTHETIC_NOT_MEASURED"}
        for i, value in enumerate(loaded)
    ]
    calibration = {
        "zero": stats(zero.astype(float).tolist()), "loaded": stats(loaded.astype(float).tolist()),
        "referenceMassKg": reference_mass_kg,
        "countsPerKg": (float(np.mean(loaded)) - float(np.mean(zero))) / reference_mass_kg,
        "id": f"synthetic-cal-{side}-v2.2",
        "createdAt": datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
    }
    tare_raw = np.rint(zero_offset_counts + rng.normal(0, noise_sigma_counts, 10)).astype(np.int64)
    tare_records = [
        {"side": side, "tare_id": f"synthetic-session-tare-{side}-v2.2",
         "reading_index": i + 1, "elapsed_ms": i * 100,
         "raw_counts": int(value), "data_origin": "SYNTHETIC_NOT_MEASURED"}
        for i, value in enumerate(tare_raw)
    ]
    session_zero = float(np.mean(tare_raw.astype(float)))
    return calibration, session_zero, records, tare_records


def generate_calibration_sweep(scenario: Scenario, sensors: dict, calibrations: dict,
                                seed: int) -> tuple[list[dict], list[dict], list[dict]]:
    """Generate 3 × 9 × 10 exported readings per cell after 10 s load dwells."""
    rng = np.random.default_rng(seed)
    levels_kg = (0.0, 2.0, 5.0, 8.0, 10.0, 8.0, 5.0, 2.0, 0.0)
    dwell_s = 10.0
    observations: list[dict] = []
    truths: list[dict] = []
    calibrated: list[dict] = []
    runtime = {}
    for side in ("left", "right"):
        sensor = dict(sensors[side])
        sensor["creep_state_n"] = 0.0
        sensor["last_force_n"] = 0.0
        sensor["loading_direction"] = 1.0
        sensor["noise_state_n"] = rng.normal(0.0, sensor["environment_sigma_n"])
        sensor["last_sweep_sample_time_s"] = 0.0
        runtime[side] = sensor
    common_sigma_n = CELL_FS_N * scenario.common_noise_rms_pct_fs / 100.0
    common_state_n = rng.normal(0.0, common_sigma_n) if common_sigma_n else 0.0
    common_time_s = 0.0
    maximum_rate = max(int(runtime[side]["sps"]) for side in ("left", "right"))
    for cycle in range(1, 4):
        for level_index, level_kg in enumerate(levels_kg, start=1):
            sample_counts = {
                side: int(runtime[side]["sps"] * dwell_s) for side in ("left", "right")
            }
            rate_divisors = {
                side: maximum_rate // int(runtime[side]["sps"]) for side in ("left", "right")
            }
            total_steps = int(maximum_rate * dwell_s)
            for step_index in range(1, total_steps + 1):
                # The final ten native-rate samples are exported. The earlier
                # dwell samples advance creep, recovery and correlated noise.
                t_in_level = step_index / maximum_rate
                sim_time_s = ((cycle - 1) * len(levels_kg) + (level_index - 1)) * dwell_s + t_in_level
                common_state_n = advance_ar1(
                    common_state_n, common_sigma_n, sim_time_s - common_time_s,
                    scenario.noise_correlation_time_s, rng,
                )
                common_time_s = sim_time_s
                for side in ("left", "right"):
                    sensor = runtime[side]
                    divisor = rate_divisors[side]
                    if step_index % divisor != 0:
                        continue
                    sample_index = step_index // divisor
                    force_n = level_kg * G
                    delta_t = sim_time_s - sensor["last_sweep_sample_time_s"]
                    sensor["noise_state_n"] = advance_ar1(
                        sensor["noise_state_n"], sensor["environment_sigma_n"], delta_t,
                        scenario.noise_correlation_time_s, rng,
                    )
                    sensor["last_sweep_sample_time_s"] = sim_time_s
                    analog_n = signal_force(
                        force_n, 0.0, sensor, scenario,
                        common_state_n + sensor["noise_state_n"], delta_t,
                        sensor["cycle_repeatability_by_cycle"][cycle - 1],
                    )
                    raw = int(np.clip(np.rint(
                        sensor["zero_offset_counts"] + analog_n / G * sensor["true_counts_per_kg"]
                        + rng.normal(0.0, sensor["noise_sigma_counts"])
                    ), HX_MIN, HX_MAX))
                    if sample_index > sample_counts[side] - 10:
                        row = {
                            "scenario_id": scenario.scenario_id, "side": side, "cycle": cycle,
                            "level_index": level_index,
                            "sample_index_in_export": sample_index - (sample_counts[side] - 10),
                            "time_s": sim_time_s, "load_kg": level_kg,
                            "raw_counts": raw, "data_origin": "SYNTHETIC_NOT_MEASURED",
                        }
                        observations.append(row)
                        truths.append({
                            **row, "ideal_force_n": force_n,
                            "modeled_force_n_before_adc": analog_n,
                            "modeled_error_n": analog_n - force_n,
                            "adc_input_noise_counts_rms": sensor["noise_sigma_counts"],
                        })
                        cal = calibrations[side]
                        estimated_n = ((raw - cal["zero"]["mean"])
                                       / cal["countsPerKg"] * G)
                        calibrated.append({
                            **row, "calibrated_force_n": estimated_n,
                            "force_residual_n": estimated_n - force_n,
                            "data_origin": "SYNTHETIC_DERIVED_FROM_SYNTHETIC_RAW",
                        })
    return observations, truths, calibrated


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
    bridge_sign = {"left": 1, "right": -1}
    sensors, calibrations, session_zero = {}, {}, {}
    calibration_records, tare_records = [], []
    for side in ("left", "right"):
        rate = getattr(scenario, f"{side}_sps")
        # Draw each channel's sensitivity and error terms independently. The
        # polarity is an explicit assumed wiring convention, not a random fault.
        sensitivity_mv_v = (
            float(rng.choice((0.85, 1.15)))
            if scenario.sensor_error_mode == "tolerance_corner"
            else float(rng.uniform(0.85, 1.15))
        )
        scale = signed_scale_counts_per_kg(sensitivity_mv_v, bridge_sign[side])
        noise = noise_counts_rms(rate)
        zero_balance_fraction = draw_error_fraction(
            scenario.zero_balance_pct_fs, scenario.sensor_error_mode, rng
        )
        zero_offset = zero_balance_fraction * CELL_FS_N / G * scale
        sensor = {
            "side": side, "sps": rate, "true_counts_per_kg": scale,
            "sensitivity_mv_v_assumed": sensitivity_mv_v,
            "polarity_assumed": bridge_sign[side],
            "zero_offset_counts": zero_offset, "zero_balance_fraction": zero_balance_fraction,
            "noise_sigma_counts": noise,
            "nonlinearity_fraction": draw_error_fraction(
                scenario.nonlinearity_pct_fs, scenario.sensor_error_mode, rng
            ),
            "creep_fraction_at_180s": draw_error_fraction(
                scenario.creep_pct_fs_at_180s, scenario.sensor_error_mode, rng
            ),
            "hysteresis_fraction": draw_error_fraction(
                scenario.hysteresis_pct_fs, scenario.sensor_error_mode, rng
            ),
            "repeatability_fraction": draw_error_fraction(
                scenario.repeatability_pct_fs, scenario.sensor_error_mode, rng
            ),
            "cycle_repeatability_by_cycle": [draw_error_fraction(
                scenario.repeatability_pct_fs, scenario.sensor_error_mode, rng
            ) for _ in range(3)],
            "zero_temp_coeff_fraction_per_10c": draw_error_fraction(
                scenario.zero_temp_coeff_pct_fs_per_10c, scenario.sensor_error_mode, rng
            ),
            "span_temp_coeff_fraction_per_10c": draw_error_fraction(
                scenario.span_temp_coeff_pct_per_10c, scenario.sensor_error_mode, rng
            ),
            "environment_sigma_n": CELL_FS_N * scenario.environment_noise_rms_pct_fs / 100.0,
            "creep_state_n": 0.0, "last_force_n": 0.0, "loading_direction": 1.0,
        }
        sensors[side] = sensor
        cal, tare, raw_calibration, raw_tare = calibrate_sensor(side, sensor, noise, rng)
        calibrations[side], session_zero[side] = cal, tare
        calibration_records.extend(raw_calibration)
        tare_records.extend(raw_tare)

    context = {
        "id": f"synthetic-v2.2-{scenario.scenario_id}",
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
               "fault": False, "settle_from_ms": 0, "env": rng.normal(
                   0.0, sensors[side]["environment_sigma_n"]
               ), "env_sigma_n": sensors[side]["environment_sigma_n"], "last_read_s": 0.0}
        for side in ("left", "right")
    }
    common_sigma_n = CELL_FS_N * scenario.common_noise_rms_pct_fs / 100.0
    common_env_n = rng.normal(0.0, common_sigma_n) if common_sigma_n else 0.0
    common_time_s = 0.0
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

        current_time_s = tick / 1000.0
        common_env_n = advance_ar1(
            common_env_n, common_sigma_n, current_time_s - common_time_s,
            scenario.noise_correlation_time_s, rng,
        )
        common_time_s = current_time_s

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
            dt_s = max(0.0, ideal_s - st["last_read_s"])
            st["env"] = advance_ar1(
                st["env"], st["env_sigma_n"], dt_s,
                scenario.noise_correlation_time_s, rng,
            )
            st["last_read_s"] = ideal_s
            sensed_force = signal_force(force_n, ideal_s, sensors[side], scenario,
                                        common_env_n + st["env"], dt_s)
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
    tare_path = folder / f"{scenario.scenario_id}_session_tare_readings.csv"
    with tare_path.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=[
            "side", "tare_id", "reading_index", "elapsed_ms", "raw_counts", "data_origin",
        ], lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(tare_records)
    model_truth = truth.copy()
    model_truth["data_origin"] = "SYNTHETIC_MODEL_TRUTH"
    model_truth.to_csv(folder / f"{scenario.scenario_id}_separate_model_truth.csv",
                       index=False, float_format="%.8f")

    sweep_rows, sweep_truth, sweep_calibrated = generate_calibration_sweep(
        scenario, sensors, calibrations, scenario.seed + 20_000,
    )
    sweep_path = folder / f"{scenario.scenario_id}_calibration_sweep.csv"
    sweep_truth_path = folder / f"{scenario.scenario_id}_calibration_sweep_truth.csv"
    sweep_calibrated_path = folder / f"{scenario.scenario_id}_calibration_sweep_one_point_calibrated.csv"
    pd.DataFrame(sweep_rows).to_csv(sweep_path, index=False, float_format="%.8f")
    pd.DataFrame(sweep_truth).to_csv(sweep_truth_path, index=False, float_format="%.8f")
    pd.DataFrame(sweep_calibrated).to_csv(sweep_calibrated_path, index=False, float_format="%.8f")

    summary = {
        "scenario_id": scenario.scenario_id, "capture_sha256": sha256(capture_bytes),
        "raw_jsonl_sha256": raw_hash, "capture_bytes": len(capture_bytes),
        "calibration_readings_sha256": sha256(calibration_path.read_bytes()),
        "session_tare_readings_sha256": sha256(tare_path.read_bytes()),
        "calibration_sweep_sha256": sha256(sweep_path.read_bytes()),
        "calibration_sweep_truth_sha256": sha256(sweep_truth_path.read_bytes()),
        "calibration_sweep_one_point_calibrated_sha256": sha256(sweep_calibrated_path.read_bytes()),
        "calibration_sweep_rows": len(sweep_rows),
        "cell_realizations": {
            side: {
                "sensitivity_mv_v_assumed": sensors[side]["sensitivity_mv_v_assumed"],
                "polarity_assumed": sensors[side]["polarity_assumed"],
                "zero_balance_pct_fs_assumed": sensors[side]["zero_balance_fraction"] * 100.0,
                "nonlinearity_pct_fs_assumed": sensors[side]["nonlinearity_fraction"] * 100.0,
                "creep_pct_fs_at_180s_assumed": sensors[side]["creep_fraction_at_180s"] * 100.0,
                "hysteresis_pct_fs_assumed": sensors[side]["hysteresis_fraction"] * 100.0,
                "repeatability_pct_fs_assumed": sensors[side]["repeatability_fraction"] * 100.0,
                "zero_temp_coeff_pct_fs_per_10c_assumed": (
                    sensors[side]["zero_temp_coeff_fraction_per_10c"] * 100.0
                ),
                "span_temp_coeff_pct_per_10c_assumed": (
                    sensors[side]["span_temp_coeff_fraction_per_10c"] * 100.0
                ),
                "calibration_counts_per_kg_estimate": calibrations[side]["countsPerKg"],
                "session_tare_raw_mean_counts": session_zero[side],
            }
            for side in ("left", "right")
        },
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
            "capture_path": capture_path, "scenario": scenario, "samples": samples_received,
            "sweep_path": sweep_path, "sweep_calibrated_path": sweep_calibrated_path}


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
    fig.suptitle("SYNTHETIC V2.2 — simulated acquisition; peak unverified", fontweight="bold")
    path = output_dir / "SYNTHETIC_V2_2_acquisition_overview.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def make_sensor_plot(results: list[dict], output_dir: Path) -> Path:
    """Create a report-ready view of one explicitly synthetic sensor fixture."""
    result = next(r for r in results if r["scenario"].scenario_id == "flat_cell_characterization_envelope")
    data = pd.read_csv(result["sweep_calibrated_path"])
    colors = {"left": "#16697A", "right": "#DB6400"}
    fig, axs = plt.subplots(2, 2, figsize=(13.5, 9.0), layout="constrained")

    for side in ("left", "right"):
        part = data[data["side"] == side]
        axs[0, 0].scatter(part["load_kg"], part["calibrated_force_n"], s=10, alpha=0.45,
                          color=colors[side], label=f"{side.title()} cell")
    x = np.linspace(0, 10, 100)
    axs[0, 0].plot(x, x * G, color="#2D3142", linewidth=1.4, linestyle="--", label="Ideal reference")
    axs[0, 0].set(title="One-point-calibrated sensor sweep", xlabel="Applied reference load (kg)",
                  ylabel="Estimated force (N)")
    axs[0, 0].legend(fontsize=8, loc="best")

    for side in ("left", "right"):
        part = data[data["side"] == side]
        axs[0, 1].scatter(part["load_kg"], part["force_residual_n"], s=11, alpha=0.5,
                          color=colors[side], label=f"{side.title()} cell")
    axs[0, 1].axhline(0, color="#2D3142", linewidth=1.0, linestyle="--")
    axs[0, 1].set(title="Residual after the 2 kg profile calibration", xlabel="Applied reference load (kg)",
                  ylabel="Estimated − reference (N)")
    axs[0, 1].legend(fontsize=8, loc="best")

    for side in ("left", "right"):
        part = data[(data["side"] == side) & (data["cycle"] == 1)]
        grouped = part.groupby("level_index", sort=True).agg(
            load_kg=("load_kg", "first"), estimate_n=("calibrated_force_n", "mean"),
        )
        axs[1, 0].plot(grouped["load_kg"], grouped["estimate_n"], marker="o", markersize=3,
                       linewidth=1.1, color=colors[side], label=f"{side.title()} cell, cycle 1")
    axs[1, 0].plot(x, x * G, color="#2D3142", linewidth=1.0, linestyle="--", label="Ideal reference")
    axs[1, 0].set(title="Illustrative loading/unloading branch", xlabel="Applied reference load (kg)",
                  ylabel="Estimated force (N)")
    axs[1, 0].legend(fontsize=8, loc="best")

    for side in ("left", "right"):
        values = data.loc[data["side"] == side, "force_residual_n"].to_numpy(dtype=float)
        axs[1, 1].hist(values, bins=22, alpha=0.58, color=colors[side], label=f"{side.title()} cell")
    axs[1, 1].set(title="Residual distribution across exported sweep rows", xlabel="Residual (N)", ylabel="Rows")
    axs[1, 1].legend(fontsize=8, loc="best")

    for ax in axs.flat:
        ax.grid(alpha=0.24)
    fig.suptitle("SYNTHETIC V2.2 — seeded sensor characterization fixture", fontweight="bold")
    fig.text(0.5, -0.01,
             "Assumed cell and converter behavior only. Not a calibration result or measured uncertainty.",
             ha="center", fontsize=9, color="#5B5B5B")
    path = output_dir / "SYNTHETIC_V2_2_sensor_characterization.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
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
    sensor_plot_path = make_sensor_plot(results, output_dir)
    summaries = [r["summary"] for r in results]
    (output_dir / "scenario_summary.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    pd.DataFrame(summaries).drop(columns=["scenario_parameters"]).to_csv(
        output_dir / "scenario_summary.csv", index=False
    )
    manifest = {
        "title": "Synthetic 3PB protocol-2 acquisition V2.2",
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
            "commit": "c185568459f33ec7678bd85f513f378b5d62c9d3",
            "firmware_main_cpp_sha256": "ca9b351680d7552e6d85676e40bc84701efe07072283e2c0b4625a95f7d00976",
            "firmware_readme_sha256": "aa698c1ac4d42d22ab59ddba052355fdaafa2b4ee3f3eaca20414211aad22d2d",
            "python_rig_importer_sha256": "15c40295189a98c0dbe3ba60c4bf2ba0d4bc9f0b51ea72de5826249d78fa3c48",
            "typescript_rig_importer_sha256": "fe971fccaa72363c7d7b7e9ac546f0af0e347525f8b75b556061c5fa5a689016",
        },
        "sensor_model": {
            "load_cell_capacity_assumed_kg_each": CAPACITY_KG,
            "rated_output_mv_v_nominal": 1.0,
            "rated_output_mv_v_range_assumed": [0.85, 1.15],
            "load_cell_terms_pct_fs_assumed": {
                "zero_balance_limit": 0.1, "nonlinearity_limit": 0.05,
                "hysteresis_limit": 0.05, "repeatability_limit": 0.03,
                "creep_limit_at_180s": 0.05,
                "zero_and_span_temperature_coefficients_per_10c": 0.05,
            },
            "excitation_and_avdd_v_assumed": 5.0, "hx711_gain_assumed": 128,
            "hx711_input_noise_source": "AVIA HX711 V2.0 datasheet typical input noise",
            "hx711_conversion_value_model": "Model force sampled at the simulated conversion-ready timestamp; normal-run filter/step response is uncharacterized",
            "hx711_input_noise_distribution": "Gaussianized typical RMS noise; exact board/system noise distribution is unmeasured",
            "as5600_noise_assumption": "0.015 degree RMS for datasheet slow-filter condition",
            "as5600_fixed_delay_s_assumption": 0.0022,
            "lead_mm_per_rev_assumed": LEAD_MM_PER_REV,
            "environmental_noise": {
                "common_and_independent_ar1": True,
                "time_constant_s_assumed": 0.25,
                "stationary_initialization": True,
            },
            "creep_model": {
                "first_order_time_constant_s_assumed": 60.0,
                "recovery_after_unload": "exponential",
                "180s_step_response_normalized_to_declared_limit": True,
            },
            "adc_quantization": "rounded to signed 24-bit integer counts",
            "calibration": "separate synthetic 10-reading per-cell zero and exact 2 kg reference load; session tare separately exported",
            "characterization_sweep": "three 0-2-5-8-10-8-5-2-0 kg cycles; 10 s dwell per level; final ten samples per cell and level exported",
        },
        "scenario_count": len(results), "plot": plot_path.name,
        "sensor_characterization_plot": sensor_plot_path.name,
        "generator_sha256": sha256(Path(__file__).read_bytes()),
        "software_tests_run": False, "physical_calibration_or_validation": False,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "output_dir": str(output_dir), "scenario_count": len(results),
        "plot": str(plot_path), "sensor_characterization_plot": str(sensor_plot_path),
        "summaries": summaries,
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

