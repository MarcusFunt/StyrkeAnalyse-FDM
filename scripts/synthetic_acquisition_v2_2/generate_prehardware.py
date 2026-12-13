#!/usr/bin/env python3
"""Published-shape-driven pre-hardware capture rehearsal. No device connection."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
from pathlib import Path
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import generate_empirical_scenarios_v4 as v4
import generate_physics_scenarios_v3 as v3
import generate_protocol2_scenarios as acquisition

# Explicit selection of different observed endpoints, never probabilities.
SELECT = [
    ("end_under_load", "3-Pt-Bending_PLA_01mm_(1).TXT"),
    ("gradual_softening", "3-Pt-Bending_PLA_02mm_(7).TXT"),
    ("large_force_drop", "3-Pt-Bending_PLA_02mm_(10).TXT"),
]
LIMITS = [
    "Synthetic device readings; not empirical rig data or physical validation.",
    "Published Harvard source orientation unknown. Source shapes are not evidence of orientation-specific failure.",
    "Transferred dimensionless machine-travel shapes and source noise are not isolated specimen deflection or material laws.",
    "Strength, stiffness, geometry, force cap, time rescaling and sensor/fixture characteristics are assumptions.",
    "Recorded source endpoints are not automatically fracture; no missing tail is invented.",
    "Peak normalization and previous V4 holdout scores do not validate this generator or predict target peak and fracture timing.",
    "ADC lag, noise, timing and calibration are simulated, not measured on the installed hardware.",
    "Screw travel is not direct specimen deflection; simulated peak is unverified.",
]
def read_shapes(path):
    raw = path.read_bytes()
    lib = json.loads(raw)
    if lib.get("data_origin") != "PUBLISHED_REFERENCE_TRANSFORMED" or lib.get("source_doi") != v4.DOI:
        raise ValueError("Unexpected published reference library")
    if len(lib["grid"]) != len(v4.GRID) or not np.allclose(lib["grid"], v4.GRID):
        raise ValueError("Unexpected normalization grid")
    selected = {}
    for entry in lib["curves"]:
        m = entry["metadata"]
        if m["trace_id"] not in dict(SELECT).values():
            continue
        def arr(name):
            a = np.asarray(entry[name], dtype=float)
            if not len(a) or not np.isfinite(a).all():
                raise ValueError("Bad shape data")
            return a
        pre, tt, xx, yy = [arr(k) for k in ("pre", "tail_t", "tail_x", "tail_f")]
        if len(pre) != len(v4.GRID) or not (len(tt) == len(xx) == len(yy)) or np.any(np.diff(tt) <= 0):
            raise ValueError("Bad source axes")
        selected[m["trace_id"]] = v4.Shape(
            m["trace_id"], m["cohort"], m["layer_mm"], m["source_sha256"],
            m["observed_peak_n"], m["corrected_peak_travel_mm"],
            m["normalized_initial_slope"], pre, pre.copy(), tt, xx, yy,
            10.0, m["tail_end_reason"])
    if set(selected) != set(dict(SELECT).values()):
        raise ValueError("Missing selected source traces")
    return selected, hashlib.sha256(raw).hexdigest()

def export_readings(bundle, preview, output):
    context = bundle["context"]
    zero = context["zero"]
    cal = context["profile"]["calibrations"]
    columns = ["device_time_s", "sequence", "left_new", "left_valid",
               "left_raw_counts", "left_force_N", "right_new", "right_valid",
               "right_raw_counts", "right_force_N", "strict_paired_force_N"]
    paired = {int(row["sequence"]): row["force_total_n_estimate"]
              for row in csv.DictReader(preview.open(encoding="utf-8-sig", newline=""))}
    with output.open("w", encoding="utf-8", newline="") as fp:
        out = csv.DictWriter(fp, fieldnames=columns)
        out.writeheader()
        for line in bundle["raw_jsonl"].splitlines():
            sample = json.loads(line)
            if sample.get("type") != "sample":
                continue
            row = {"device_time_s": sample["t_ms"]/1000, "sequence": sample["seq"]}
            for side in ("left", "right"):
                valid = sample[side+"_valid"]
                row[side+"_new"] = sample[side+"_new"]
                row[side+"_valid"] = valid
                row[side+"_raw_counts"] = sample[side+"_raw"]
                row[side+"_force_N"] = ((sample[side+"_raw"]-zero[side])/
                    cal[side]["countsPerKg"]*acquisition.G if valid else "")
            row["strict_paired_force_N"] = paired.get(sample["seq"], "")
            out.writerow(row)

def generate(library, root, rate, clock_profile):
    shapes, library_hash = read_shapes(library)
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=False)
    (root/"model_truth").mkdir()
    (root/"readings").mkdir()
    records = []
    fig, axes = plt.subplots(3, 2, figsize=(13, 12), constrained_layout=True)
    for j, (scenario_name, source_id) in enumerate(SELECT):
        for oi, orientation in enumerate(("flat", "upright")):
            key = f"{orientation}_{scenario_name}_{rate}sps"
            frame, meta = v4.empirical_plant(v3.RECIPES[oi], 92000 + oi*100 + j,
                                              shapes[source_id], elastic_anchor=True)
            truth = root/"model_truth"/f"{key}.csv.gz"
            frame.assign(data_origin="SYNTHETIC_MODEL_TRUTH").to_csv(
                truth, index=False, compression={"method":"gzip", "mtime":0})
            acquisition.SAMPLE_DURATION_S = meta["duration_s"]
            sc = acquisition.Scenario(
                key, model="PublishedShapeTransfer", left_sps=rate, right_sps=rate,
                right_phase_ms=0. if clock_profile == "aligned" else 5., left_clock_ppm=0. if clock_profile == "aligned" else -110., right_clock_ppm=0. if clock_profile == "aligned" else 140.,
                encoder_inl_amplitude_deg=.25, temperature_start_c=20.,
                temperature_end_c=20.7, environment_noise_rms_pct_fs=.015,
                seed=20262000+j*100+oi, description="Published reference shape transferred to assumed rig and simulated acquisition.")
            result = acquisition.simulate(sc, v3.with_sensor_dynamics(frame,rate,rate,sc.seed+1), root)
            folder = result["capture_path"].parent
            capbytes = result["capture_path"].read_bytes()
            bundle = json.loads(capbytes)
            if bundle["data_origin"] != v3.ORIGIN or bundle["force_peak_observability"]["peak_verified"]:
                raise ValueError("Invalid origin or peak state")
            preview = folder/f"{key}_strict_preview.csv"
            readings = root/"readings"/f"{key}_readings.csv"
            export_readings(bundle,preview,readings)
            data = pd.read_csv(readings)
            paired = data.dropna(subset=["strict_paired_force_N"])
            ax=axes[j,oi]
            for side, color in (("left","#2882a1"),("right","#db8251")):
                new=data[(data[side+"_valid"]) & (data[side+"_new"])]
                ax.plot(new.device_time_s,new[side+"_force_N"],color=color,alpha=.55,lw=.7,label=side.title())
            ax.scatter(paired.device_time_s,paired.strict_paired_force_N,color="#253343",s=2,alpha=.8,label="Paired total")
            ax.set_title(f"{orientation.title()} · {scenario_name.replace('_',' ')}",loc="left",fontsize=12,weight="bold")
            ax.set(xlabel="Time (s)",ylabel="Force (N)")
            ax.grid(alpha=.2)
            ax.spines[["top","right"]].set_visible(False)
            if j==0 and oi==0: ax.legend(fontsize=8,frameon=False)
            summary=result["summary"]
            records.append({
                "case":key,"orientation":orientation,"source_id":source_id,
                "source_sha256":shapes[source_id].source_sha256,
                "source_orientation":"unknown", "source_end_reason":shapes[source_id].end_reason,
                "source_tail_min_fraction":float(np.min(shapes[source_id].tail_f)),
                "shape_use":"transformed published loading and post-peak data; elastic anchor",
                "actual_outcome":meta["outcome"],"truth_peak_N":float(frame.trueTotal.max()),
                "strict_paired_peak_N":summary["maximum_observed_strict_pair_force_N"],
                "strict_pair_fraction":summary["strict_pair_fraction_of_sample_frames"],
                "peak_verified":False,"physical_validation":False,
                "truth_sha256":hashlib.sha256(truth.read_bytes()).hexdigest(),
                "capture_sha256":hashlib.sha256(capbytes).hexdigest(),
                "readings_sha256":hashlib.sha256(readings.read_bytes()).hexdigest(),
                "readings":readings.relative_to(root).as_posix()})
            print(key, "truth", round(frame.trueTotal.max(),2),
                  "paired", summary["maximum_observed_strict_pair_force_N"],flush=True)
    fig.suptitle("Pre-hardware test: simulated load-cell readings",fontsize=17,weight="bold")
    fig.savefig(root/"readings_overview.png",dpi=150)
    plt.close(fig)
    # Display measured-like zero-load window to identify inappropriate axis scaling.
    first=pd.read_csv(root/records[0]["readings"])
    fig,ax=plt.subplots(figsize=(11,4),layout="constrained")
    for side,color in (("left","#2882a1"),("right","#db8251")):
        d=first[(first[side+"_valid"]) & (first[side+"_new"]) & (first.device_time_s<2)]
        ax.plot(d.device_time_s,d[side+"_force_N"],".-",ms=3,lw=.8,label=side.title(),color=color)
    ax.axhline(0,color="#909aa0",lw=.8)
    ax.set(title=f"Initial unloaded readings · {rate} SPS simulated profile",xlabel="Time (s)",ylabel="Force (N)")
    ax.legend(frameon=False);ax.grid(alpha=.2)
    fig.savefig(root/"zero_load_detail.png",dpi=150);plt.close(fig)
    manifest={"data_origin":v3.ORIGIN,"physical_validation":False,"peak_verified":False,
              "source_library_sha256":library_hash,"source_doi":v4.DOI, "clock_profile":clock_profile,
              "sensor_assumption":"V3 modeled lag and ripple; not measured HX711 response",
              "limitations":LIMITS,"source_mode_frequencies_inferred":False,
              "code_hashes":{Path(m.__file__).name:hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                             for m in (v4,v3,acquisition)},
              "cases":records}
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (root/"README.txt").write_text(
        "Simulated rig readings for software rehearsal; not physical measurements.\n"
        "readings/*.csv contains device-time rows, raw counts, calibrated per-cell readings and strict paired total. "
        "Blank paired total means no eligible pair. Full integrity-bearing captures and separate model truth are in the workspace run folder. "
        "Harvard source orientation is unknown; flat/upright settings are assumptions. "
        "The source endpoint is not always fracture. Peak is unverified. "
        "Use manifest.json for source hashes and limitations. No direct specimen-deflection channel is simulated.\n",encoding="utf-8")
    with zipfile.ZipFile(root/"prehardware_readings.zip","w",zipfile.ZIP_DEFLATED) as z:
        for path in [root/"README.txt",root/"manifest.json",root/"readings_overview.png",
                     root/"zero_load_detail.png",*sorted((root/"readings").glob("*.csv"))]:
            z.write(path,path.relative_to(root))
    print("COMPLETE",len(records),"captures",root,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shape-library",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--rate",type=int,choices=(10,80),default=10)
    parser.add_argument("--clock-profile",choices=("aligned","drift"),default="aligned")
    args=parser.parse_args()
    generate(args.shape_library,args.output_dir,args.rate,args.clock_profile)
if __name__=="__main__":
    main()
