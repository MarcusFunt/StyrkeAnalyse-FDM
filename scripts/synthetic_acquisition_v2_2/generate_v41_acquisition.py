#!/usr/bin/env python3
"""Optional V4.1 curve-to-acquisition scenarios. Synthetic, unvalidated, no hardware."""
from __future__ import annotations

import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import generate_orientation_v41 as v41
import generate_empirical_scenarios_v4 as v4
import generate_physics_scenarios_v3 as v3
import generate_protocol2_scenarios as acquisition

# Explicit coverage cases, not a probability distribution or inferred failure rate.
TAILS = {
    "abrupt_break": ([0, .03, .12, .32], [1, .84, .02, 0]),
    "gradual_softening": ([0, 7, 18, 30], [1, .98, .83, .56]),
    "partial_break": ([0, .12, .4, 5, 15], [1, .46, .42, .47, .39]),
    "progressive_delamination": ([0, 2, 2.15, 5, 5.2, 10, 10.2, 18],
                                  [1, .97, .77, .80, .57, .61, .38, .32]),
    "plateau_then_break": ([0, 5, 12, 18, 18.15, 18.4], [1, .99, .97, .95, .03, 0]),
    "stopped_under_load": ([0, 4, 9], [1, .995, .98]),
}
LIMITATIONS = [
    "Synthetic scenarios, not measurements or predictions for the installed rig.",
    "V4.1 uses published group summaries with an assumed yield mapping and an assumed early elastic anchor; it is not a fitted raw specimen trace.",
    "Published V4 normalized shape scores use the observed peak for alignment; they do not validate this V4.1 generator, absolute peak, failure mode or fracture timing.",
    "External transfer performance is mixed; no universal curve or orientation-specific failure probability is established.",
    "Post-peak shapes, durations, mode selection, fixture parameters and sensor dynamics are hypothetical coverage choices.",
    "Encoder-derived screw travel is not specimen midspan deflection; force peaks remain unverified.",
    "Independent physical validation and held-out specimens or print batches are required for prediction claims.",
]


def make_case(orientation: str, mode: str, seed: int):
    if mode not in TAILS:
        raise ValueError(f"Unknown failure mode: {mode}")
    if orientation not in ("flat", "upright"):
        raise ValueError(f"Unknown orientation: {orientation}")
    recipe = v3.RECIPES[0 if orientation == "flat" else 1]
    # Preserve the V4.1 pre-peak construction and its stated assumptions.
    shape, descriptor = v41.calibrated_shape(orientation, "ductile_softening", seed, recipe)
    duration, fractions = TAILS[mode]
    tail_t = np.asarray(duration, dtype=float)
    # V4.1 shape has its own target-peak travel and source rate; this scaling
    # preserves the declared scenario times for the nominal test speed.
    tail_x = tail_t * (shape.source_rate / 60.0) / shape.peak_travel_mm
    descriptor.update(mode=mode, tail_t=tail_t.tolist(), tail_f=fractions,
                      tail_origin="hypothetical_coverage_scenario")
    shape = replace(shape, trace_id="ANALYTIC_V41_COVERAGE_" + mode,
                    source_sha256=hashlib.sha256(json.dumps(descriptor, sort_keys=True).encode()).hexdigest(),
                    tail_t=tail_t, tail_x=tail_x, tail_f=np.asarray(fractions, dtype=float))
    frame, meta = v4.empirical_plant(recipe, seed, shape, elastic_anchor=True)
    for key in ("source_trace", "source_sha256", "source_doi", "source_layer_mm",
                "source_orientation_known", "source_tail_duration_s", "source_transfer"):
        meta.pop(key, None)
    # Do not relabel an actual simulated load-limit termination as a fracture.
    limited = meta["outcome"] == "load_limit_no_fracture"
    meta.update(orientation=orientation, requested_failure_scenario=mode,
                scenario_interpretation="load_limit_before_scenario" if limited else mode,
                mode_probability_estimated=False, physical_validation=False,
                source_is_raw_trace=False, reported_yield_mapping_assumed=True,
                shape_descriptor=descriptor, data_origin=v3.ORIGIN)
    return frame, meta


def generate(output_dir: Path, orientations: list[str], modes: list[str],
             rates: list[int], seed: int):
    root = output_dir.resolve()
    root.mkdir(parents=True, exist_ok=False)
    (root / "model_truth").mkdir()
    records, captures = [], []
    for oi, orientation in enumerate(orientations):
        for mi, mode in enumerate(modes):
            case_seed = seed + oi * 1000 + mi
            case_id = f"{orientation}_{mode}"
            frame, meta = make_case(orientation, mode, case_seed)
            truth = root / "model_truth" / f"SYNTHETIC_{case_id}.csv.gz"
            frame.assign(data_origin="SYNTHETIC_MODEL_TRUTH").to_csv(
                truth, index=False, compression={"method": "gzip", "mtime": 0})
            meta.update(scenario_id=case_id, truth_file=truth.relative_to(root).as_posix(),
                        truth_sha256=hashlib.sha256(truth.read_bytes()).hexdigest())
            records.append(meta)
            for rate in rates:
                name = f"v41_{case_id}_{rate}sps"
                acquisition.SAMPLE_DURATION_S = meta["duration_s"]
                scenario = acquisition.Scenario(
                    name, model="V41SummaryAnchoredCoverage",
                    left_sps=rate, right_sps=rate, right_phase_ms=5.,
                    left_clock_ppm=-110., right_clock_ppm=140.,
                    encoder_inl_amplitude_deg=.25, temperature_start_c=20.,
                    temperature_end_c=20.7, environment_noise_rms_pct_fs=.015,
                    seed=case_seed * 10 + rate,
                    description="Synthetic V4.1 summary-anchored curve; hypothetical tail and sensor dynamics.")
                dynamic_input = v3.with_sensor_dynamics(frame, rate, rate, scenario.seed + 1)
                result = acquisition.simulate(scenario, dynamic_input, root)
                capture = json.loads(result["capture_path"].read_text(encoding="utf-8"))
                if capture["data_origin"] != v3.ORIGIN or capture["force_peak_observability"]["peak_verified"]:
                    raise ValueError("Synthetic origin or unverified peak invariant violated")
                if hashlib.sha256(capture["raw_jsonl"].encode()).hexdigest() != capture["raw_jsonl_sha256"]:
                    raise ValueError("Capture raw JSONL hash mismatch")
                summary = result["summary"]
                summary.update(mechanical_case=case_id, requested_failure_scenario=mode,
                               truth_sha256=meta["truth_sha256"], data_origin=v3.ORIGIN)
                captures.append(summary)
                print(name, "truth_peak_N", round(meta["modeled_peak_n"], 3),
                      "paired_max_N", summary["maximum_observed_strict_pair_force_N"], flush=True)
    pd.DataFrame(records).to_csv(root / "SYNTHETIC_specimen_summary.csv", index=False)
    pd.DataFrame(captures).to_csv(root / "SYNTHETIC_capture_summary.csv", index=False)
    hashes = {}
    for module in (v41, v4, v3, acquisition):
        source = Path(module.__file__)
        hashes[source.name] = hashlib.sha256(source.read_bytes()).hexdigest()
    hashes[Path(__file__).name] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    manifest = {
        "data_origin": v3.ORIGIN, "physical_validation": False,
        "peak_verified": False, "scenario_probabilities_estimated": False,
        "sensor_response": "assumed V3 lag/ripple; not measured HX711 transfer",
        "curve_match_scope": "no independent validation of V4.1; prior normalized V4 scores do not transfer",
        "limitations": LIMITATIONS, "generator_hashes_sha256": hashes,
        "specimens": records, "captures": captures,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n",
                                        encoding="utf-8")
    print("COMPLETE", len(records), "specimens", len(captures), "captures", root, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--orientation", choices=("flat", "upright", "both"), default="both")
    parser.add_argument("--mode", choices=tuple(TAILS) + ("all",), default="all")
    parser.add_argument("--rate", choices=("10", "80", "both"), default="10")
    parser.add_argument("--seed", type=int, default=20261213)
    args = parser.parse_args()
    generate(args.output_dir,
             ["flat", "upright"] if args.orientation == "both" else [args.orientation],
             list(TAILS) if args.mode == "all" else [args.mode],
             [10, 80] if args.rate == "both" else [int(args.rate)], args.seed)


if __name__ == "__main__":
    main()
