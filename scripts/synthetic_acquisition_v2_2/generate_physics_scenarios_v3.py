#!/usr/bin/env python3
"""SYNTHETIC ONLY: reduced-order 3PB plant + existing protocol-2 acquisition."""
from __future__ import annotations
import argparse
from dataclasses import dataclass, asdict, replace
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import generate_protocol2_scenarios as acquisition

ORIGIN = "SYNTHETIC_NOT_MEASURED"
DT = 0.005
@dataclass(frozen=True)
class Recipe:
    name: str
    strength: float  # MPa
    strength_sd: float
    modulus: float  # MPa
    modulus_sd: float
    source: str
    infill: int
    thickness: float = 4.0
    nonlinearity: float = 0.15
    fracture_tau: float = 0.12
    residual: float = 0.12

RECIPES = (
    Recipe("flat_solid", 55.6, 1.5, 2090, 300, "Reverte et al. 2020 DOI 10.3390/ma13081924", 100, nonlinearity=.20, fracture_tau=.20, residual=.22),
    Recipe("upright_solid", 21.3, 1.1, 1910, 60, "Reverte et al. 2020 DOI 10.3390/ma13081924", 100, nonlinearity=.05, fracture_tau=.025, residual=.025),
    Recipe("buss_X_cubic50", 28.12, .62, 1800, 150, "Buss et al. 2026 DOI 10.3390/jmmp10010021; modulus assumed", 50, nonlinearity=.22, fracture_tau=.16, residual=.18),
    Recipe("buss_Z_cubic50", 11.12, 2.23, 1550, 150, "Buss et al. 2026 DOI 10.3390/jmmp10010021; modulus assumed", 50, nonlinearity=.06, fracture_tau=.035, residual=.04),
)
LIMIT = Recipe("thick_coupon_limit", 97.3, 2, 3020, 60, "Dunaj et al. 2020 DOI 10.3390/ma13092125; hypothetical 6 mm geometry, not study specimen", 100, thickness=6)

def lag(signal, tau):
    """Assumed first-order response; NOT a characterized HX711 transfer function."""
    out = np.empty_like(signal)
    out[0] = signal[0]
    a = -np.expm1(-DT/tau)
    for i in range(1,len(signal)):
        out[i] = out[i-1] + a*(signal[i]-out[i-1])
    return out

def plant(recipe: Recipe, seed: int, rate_mm_min: float = 2., offset_mm: float = 0.):
    rng = np.random.default_rng(seed)
    # Correlated lognormal strength and stiffness (rho is an assumption).
    a,b = rng.normal(size=2)
    def draw(mean, sd, z):
        s = np.sqrt(np.log1p((sd/mean)**2))
        return float(mean*np.exp(s*z-s*s/2))
    E = draw(recipe.modulus,recipe.modulus_sd,.35*a+np.sqrt(1-.35**2)*b)
    strength = draw(recipe.strength,recipe.strength_sd,a)
    width = rng.uniform(9.95,10.05)
    height = recipe.thickness+rng.uniform(-.06,.06)
    span = rng.uniform(63.9,64.1)
    left_arm = span/2+offset_mm
    right_arm = span-left_arm
    inertia = width*height**3/12
    # Load-point deflection and max moment for an eccentric point load.
    k = 3*E*inertia*span/(left_arm**2*right_arm**2)
    peak = strength*(width*height**2/6)*span/(left_arm*right_arm)
    frame_k = float(rng.uniform(800,1800))
    gap = float(rng.uniform(.08,.30))
    seat = float(rng.uniform(.03,.13))
    seat_force = float(rng.uniform(1,4))
    eta = recipe.nonlinearity
    cap = 250.
    target = min(peak,cap)
    # Smooth elastic-to-softening branch parameterized by normalized specimen deflection.
    d_peak = peak/(k*(1-eta))
    u = np.linspace(0,1,4097)
    f_grid = k*d_peak*(u-eta*u**3)
    d_grid = d_peak*u
    x_grid = d_grid+f_grid/frame_k+seat*(1-np.exp(-f_grid/seat_force))
    d_target = float(np.interp(target,f_grid,d_grid))
    x_target = float(np.interp(target,f_grid,x_grid))
    speed = rate_mm_min/60
    start = 2.
    t_contact = start+gap/speed
    t_event = start+(gap+x_target)/speed
    # Keep fracture transients in the truth grid; 10/80 SPS are sampled separately.
    t_hold = 2.0
    t_retract = t_event+t_hold
    if peak <= cap:
        t_retract += 0.4
    duration = float(np.ceil(t_retract+(gap+x_target)/.4+3))
    t = np.arange(round(duration/DT)+1)*DT
    shaft = np.minimum(np.maximum(0,(t-start)*speed),gap+x_target)
    shaft = np.maximum(0,shaft-np.maximum(0,t-t_retract)*.4)
    x = np.maximum(0,shaft-gap)
    f = np.interp(x,x_grid,f_grid)
    post = t>=t_event
    if peak <= cap:
        elapsed = np.maximum(0,t-t_event)
        # Rapid load release under displacement control, residual bridging and damped relaxation.
        tau = recipe.fracture_tau*float(rng.uniform(.75,1.25))
        residual = recipe.residual*target
        drop = residual*np.exp(-elapsed/1.1)+(target-residual)*np.exp(-elapsed/tau)
        f[post] = drop[post]*np.minimum(1,x[post]/max(x_target,1e-12))
        outcome = "modeled_fracture"
    else:
        tau = None
        # A load-limited stop is not a break. Hold then unload with elastic recovery.
        outcome = "load_limit_no_fracture"
    f = np.clip(f,0,cap)
    d = np.maximum(0,x-f/frame_k-seat*(1-np.exp(-f/seat_force)))
    left = f*right_arm/span
    right = f*left_arm/span
    phase = np.where(t<start,"idle",np.where(t<t_contact,"approach",np.where(t<t_event,"loading",np.where(t<t_retract,outcome,"retract"))))
    frame = pd.DataFrame({"time_s":t,"trueTotal":f,"trueSpecimenDeflection":d,
        "driveDisplacement":shaft,"plant.leftTrue":left,"plant.rightTrue":right,
        "phase":phase})
    meta = {"recipe":asdict(recipe),"seed":seed,"rate_mm_min":rate_mm_min,
        "width_mm":width,"height_mm":height,"span_mm":span,"offset_mm":offset_mm,
        "modulus_mpa":E,"strength_mpa":strength,"initial_stiffness_n_per_mm":k,
        "uncensored_failure_force_n":peak,"frame_stiffness_n_per_mm":frame_k,"gap_mm":gap,
        "seating_mm":seat,"seating_force_n":seat_force,"event_s":t_event,"fracture_tau_s":tau,
        "outcome":outcome,"duration_s":duration,"cap_n":cap}
    return frame,meta

def with_sensor_dynamics(frame, left_sps, right_sps, seed):
    out = frame.copy()
    t = out["time_s"].to_numpy()
    rng = np.random.default_rng(seed)
    # Hypothetical effective response time, and small drive-correlated disturbance.
    # Filtering is distinct from startup settling and is never applied to truth.
    for side, rate in (("left",left_sps),("right",right_sps)):
        col=f"plant.{side}True"
        f=out[col].to_numpy()
        tau=.080 if rate==10 else .012
        motion=(np.abs(np.gradient(out["driveDisplacement"],DT))>1e-6)
        ripple=.025*np.sin(2*np.pi*7.3*t+rng.uniform(0,2*np.pi))*motion
        out[col+"_sensor_input"]=lag(np.maximum(0,f+ripple),tau)
    return out

def validate(frame, meta):
    t=frame.time_s.to_numpy()
    f=frame.trueTotal.to_numpy()
    assert np.all(np.diff(t)>0)
    assert np.isfinite(frame.select_dtypes("number").to_numpy()).all()
    assert np.allclose(f,frame["plant.leftTrue"]+frame["plant.rightTrue"],atol=1e-10)
    assert np.all(f>=0) and max(f)<=250+1e-9
    assert np.all(frame.trueSpecimenDeflection>=0)
    assert np.all(frame.trueSpecimenDeflection<=frame.driveDisplacement+1e-9)
    assert abs(max(f)-min(meta["uncensored_failure_force_n"],250))<.2
    assert f[-1]<1e-8

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--replicates",type=int,default=5)
    parser.add_argument("--truth-only",action="store_true")
    args=parser.parse_args()
    if not 1<=args.replicates<=50: parser.error("replicates must be 1..50")
    root=args.output_dir.resolve()
    root.mkdir(parents=True,exist_ok=False)
    (root/"model_truth").mkdir()
    summaries=[]
    cases=[]
    fig,ax=plt.subplots(figsize=(9,6))
    for j,recipe in enumerate((*RECIPES,LIMIT)):
        n=1 if recipe==LIMIT else args.replicates
        for i in range(n):
            seed=92000+j*100+i
            key=f"{recipe.name}_{i+1:02d}"
            frame,meta=plant(recipe,seed,offset_mm=2.0 if recipe==LIMIT else 0.)
            validate(frame,meta)
            path=root/"model_truth"/f"SYNTHETIC_{key}.csv.gz"
            frame.assign(data_origin="SYNTHETIC_MODEL_TRUTH").to_csv(path,index=False,compression={"method":"gzip","mtime":0})
            meta.update({"scenario_id":key,"data_origin":ORIGIN,"truth_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"model_peak_n":float(frame.trueTotal.max())})
            summaries.append(meta)
            idx=frame.time_s<=meta["event_s"]+2
            ax.plot(frame.trueSpecimenDeflection[idx],frame.trueTotal[idx],alpha=.68,label=recipe.name if i==0 else None)
            if i==0: cases.append((key,frame,meta))
    ax.set(xlabel="Modeled specimen deflection (mm)",ylabel="True force (N)",title="SYNTHETIC ONLY: model-generated 3PB campaigns")
    ax.grid(alpha=.2); ax.legend(); fig.tight_layout()
    fig.savefig(root/"SYNTHETIC_force_displacement.png",dpi=160); plt.close(fig)
    captures=[]
    if not args.truth_only:
        for j,(key,frame,meta) in enumerate(cases):
            for rate in ((10,80) if j in (0,1) else (10,)):
                name=f"v3_{key}_{rate}sps"
                acquisition.SAMPLE_DURATION_S=meta["duration_s"]
                scenario=acquisition.Scenario(name,model="V3ReducedOrder",
                    left_sps=rate,right_sps=rate,left_phase_ms=0.,right_phase_ms=5.,
                    left_clock_ppm=-110.,right_clock_ppm=140.,
                    encoder_inl_amplitude_deg=.25,temperature_start_c=20.,temperature_end_c=20.7,
                    environment_noise_rms_pct_fs=.015,seed=94000+j*10+rate,
                    description="Synthetic reduced-order mechanics; assumed converter lag; not a measured capture.")
                dyn=with_sensor_dynamics(frame,rate,rate,scenario.seed+1)
                result=acquisition.simulate(scenario,dyn,root)
                bundle=json.loads(result["capture_path"].read_text(encoding="utf-8"))
                assert bundle["data_origin"]==ORIGIN and not bundle["force_peak_observability"]["peak_verified"]
                assert hashlib.sha256(bundle["raw_jsonl"].encode()).hexdigest()==bundle["raw_jsonl_sha256"]
                summary=result["summary"]
                summary.update({"mechanical_case":key,"outcome":meta["outcome"],"data_origin":ORIGIN,
                    "assumed_response_tau_s":.080 if rate==10 else .012})
                captures.append(summary)
                print(name, "truth",round(meta["model_peak_n"],2),"observed",summary["maximum_observed_strict_pair_force_N"],flush=True)
    # Persist outputs in a separate synthetic directory; never use as lab evidence.
    manifest={"data_origin":ORIGIN,"physical_validation":False,"peak_verified":False,
        "mechanics":"reduced-order displacement-controlled model; not OpenModelica or FEM",
        "assumptions":["strength/modulus priors from SOP literature, not fitted to installed rig",
        "correlation, geometry tolerances, compliance, fracture times and ripple are hypothetical",
        "fixed lead and original V2.2 protocol, sensor calibration and timing model",
        "no physical machine control; 250 N modeled load limit, not a safety certification"],
        "generator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "acquisition_sha256":hashlib.sha256(Path(acquisition.__file__).read_bytes()).hexdigest(),
        "specimens":summaries,"captures":captures}
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    pd.DataFrame(summaries).to_csv(root/"SYNTHETIC_specimen_summary.csv",index=False)
    if captures: pd.DataFrame(captures).to_csv(root/"SYNTHETIC_capture_summary.csv",index=False)
    print(f"{len(summaries)} model curves, {len(captures)} protocol captures; checks passed",flush=True)

if __name__=="__main__":
    main()
