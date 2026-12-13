#!/usr/bin/env python3
"""V4: rescale published PLA bending curve shapes into explicitly synthetic 3PB runs."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import generate_physics_scenarios_v3 as v3
import generate_protocol2_scenarios as acquisition

GRID=np.linspace(0,1,201)
DOI="10.7910/DVN/1ARRM2"
ORIGIN=v3.ORIGIN
DT=v3.DT

@dataclass
class Shape:
    trace_id: str
    cohort: str
    layer_mm: float | None
    source_sha256: str
    peak_n: float
    peak_travel_mm: float
    slope: float
    pre: np.ndarray
    raw_pre: np.ndarray
    tail_t: np.ndarray
    tail_x: np.ndarray
    tail_f: np.ndarray
    source_rate: float
    end_reason: str

def extract(t,x,f,trace_id,cohort,layer,sha,rate):
    t,x,f=map(lambda a:np.asarray(a,dtype=float),(t,x,f))
    if len(f)<100 or not np.isfinite(np.column_stack((x,f))).all():
        raise ValueError("insufficient or nonfinite travel/force")
    peak=int(np.argmax(f))
    F=float(f[peak])
    if F<=0 or peak<20: raise ValueError("invalid peak")
    # Retain actual signed force and chronological order. Extrapolate the
    # 20--40% rising branch to zero force to correct preload origin, rather
    # than pretending the machine's 10 N preload was a zero-force reading.
    before=np.arange(len(f))<=peak
    fit=before & (f>=.2*F)&(f<=.4*F)
    if fit.sum()<10: raise ValueError("insufficient initial-fit observations")
    k,intercept=np.polyfit(x[fit],f[fit],1)
    if not np.isfinite(k) or k<=0: raise ValueError("nonpositive slope")
    x0=-intercept/k
    X=float(x[peak]-x0)
    if X<=0: raise ValueError("nonpositive peak travel")
    # Do not sort native data: retain only chronological new displacement
    # maxima for the loading envelope, with explicit zero/peak endpoints.
    u=(x[:peak+1]-x0)/X
    y=f[:peak+1]/F
    running=np.maximum.accumulate(u)
    keep=np.r_[True,np.diff(running)>1e-10] & (u>0)&(u<1)
    u=np.r_[0,u[keep],1.]
    y=np.r_[0,np.clip(y[keep],0,1),1.]
    raw=np.interp(GRID,u,y)
    pre=np.maximum.accumulate(raw)
    # Force normalized per-trace, so k*X/F is dimensionless.
    slope=float(k*X/F)
    if not .4<=slope<=8: raise ValueError("implausible normalized initial slope")
    # Chronological tail. Do not invent a fracture if the recorded curve
    # ends under load. Stop before substantial reverse travel (unloading).
    end=len(f)
    rev=np.flatnonzero(x[peak:]<np.maximum.accumulate(x[peak:])-.02*X)
    reason="source_end"
    if len(rev): end=peak+int(rev[0]); reason="source_reversal"
    end=max(peak+1,end)
    if np.isfinite(t).all() and np.all(np.diff(t)>0):
        tt=t[peak:end]-t[peak]
    else:
        tt=np.array([0.]); end=peak+1; reason="no_verified_time"
    xx=np.maximum.accumulate(np.maximum(0,(x[peak:end]-x[peak])/X))
    yy=np.clip(f[peak:end]/F,0,1)
    return Shape(trace_id,cohort,layer,sha,F,X,slope,pre,raw,tt,xx,yy,rate,reason)

def raw_library(directory):
    manifest=pd.read_csv(directory/"manifest.csv")
    shapes=[]; rejects=[]
    for _,r in manifest.loc[manifest.material.eq("PLA")].iterrows():
        p=directory/r.filename
        try:
            sha=hashlib.sha256(p.read_bytes()).hexdigest()
            if sha!=r.sha256: raise ValueError("source SHA mismatch")
            a=np.loadtxt(p,skiprows=10,delimiter="\t",encoding="cp1252")
            if a.shape[1]!=5 or len(a)!=r.point_count: raise ValueError("source shape mismatch")
            if not np.all(np.diff(a[:,0])>0): raise ValueError("nonmonotonic source time")
            if not np.allclose(a[:,1],a[:,3]): raise ValueError("unexpected displacement mapping")
            shapes.append(extract(a[:,0],a[:,1],a[:,4],r.filename,"Harvard_PLA",float(r.layer_height_mm),sha,10.))
        except (ValueError,OSError) as exc: rejects.append({"trace_id":r.filename,"reason":str(exc)})
    return shapes,rejects

def external_library(parquet,results):
    pts=pd.read_parquet(parquet,filters=[("dataset","in",["V09","V10"])])
    md=pd.read_csv(results).set_index(["dataset","trace_id"])
    shapes=[]; rejects=[]
    for (ds,key),g in pts.groupby(["dataset","trace_id"],sort=True):
        try:
            m=md.loc[(ds,key)]
            if m.y_kind!="force_N" or m.x_kind not in ("deformation_mm","baker_workbook_travel_mm"):
                raise ValueError("unexpected units")
            g=g.sort_values("point_index")
            # Hash the actual workbook, not a row identifier. Processed data
            # are existing published-data derivatives, not native exports.
            sha=hashlib.sha256(Path(m.source).read_bytes()).hexdigest()
            shapes.append(extract(g.time_s,g.x,g.y,key,ds,None,sha,10.))
        except (ValueError,OSError,KeyError) as exc: rejects.append({"trace_id":key,"cohort":ds,"reason":str(exc)})
    return shapes,rejects

def score(shapes,train):
    median=np.median([s.pre for s in train],axis=0)
    rows=[]
    for s in shapes:
        row={"trace_id":s.trace_id,"cohort":s.cohort,"layer_mm":s.layer_mm}
        for name,p in (("empirical_median",median),("v3_eta_020",(GRID-.2*GRID**3)/.8),
                      ("v3_eta_005",(GRID-.05*GRID**3)/.95),("linear",GRID)):
            e=p-s.raw_pre
            row[name+"_mae_pct_peak"]=float(100*np.mean(np.abs(e)))
            row[name+"_rmse_pct_peak"]=float(100*np.sqrt(np.mean(e**2)))
        rows.append(row)
    return rows

def metrics(s):
    return {"trace_id":s.trace_id,"cohort":s.cohort,"layer_mm":s.layer_mm,
        "source_sha256":s.source_sha256,"observed_peak_n":s.peak_n,
        "corrected_peak_travel_mm":s.peak_travel_mm,"normalized_initial_slope":s.slope,
        "tail_duration_s":float(s.tail_t[-1]),"tail_travel_over_peak":float(s.tail_x[-1]),
        "tail_terminal_force_fraction":float(s.tail_f[-1]),
        "tail_minimum_force_fraction":float(s.tail_f.min()),"tail_end_reason":s.end_reason,
        "observed_80pct_drop":bool(np.min(s.tail_f)<=.2)}

def empirical_plant(recipe,seed,shape,elastic_anchor=False):
    _,meta=v3.plant(recipe,seed,offset_mm=2. if recipe==v3.LIMIT else 0.)
    peak=meta["uncensored_failure_force_n"]
    k=meta["initial_stiffness_n_per_mm"]
    cap=meta["cap_n"]; frame_k=meta["frame_stiffness_n_per_mm"]
    gap=meta["gap_mm"]; seat=meta["seating_mm"]; sf=meta["seating_force_n"]
    speed=meta["rate_mm_min"]/60
    # Normalize source peak displacement; preserve specified nominal
    # initial slope by scaling the normalized displacement axis.
    dpeak=shape.slope*peak/k
    fgrid=shape.pre*peak
    dgrid=GRID*dpeak
    anchor_applied = False
    if elastic_anchor:
        # The standard chord lies at nominal outer-fiber strain 0.05--0.25%.
        # Preserve F=k*d through 0.30% and blend continuously into the
        # empirical loading branch. This is a hybrid constitutive assumption,
        # not a re-fit to, or independent validation on, the source dataset.
        d_elastic = .003*meta["span_mm"]**2/(6*meta["height_mm"])
        f_elastic = k*d_elastic
        possible = np.flatnonzero((dgrid>=2*d_elastic)&(fgrid>f_elastic)&(dgrid<dpeak))
        if f_elastic<peak and len(possible):
            join = int(possible[0])
            d_join, f_join = dgrid[join], fgrid[join]
            augmented = np.unique(np.r_[dgrid,d_elastic])
            original = np.interp(augmented,dgrid,fgrid)
            transition = f_elastic+(f_join-f_elastic)*(augmented-d_elastic)/(d_join-d_elastic)
            fgrid = np.where(augmented<=d_elastic,k*augmented,
                             np.where(augmented<d_join,transition,original))
            dgrid = augmented
            anchor_applied = True
            assert np.all(np.diff(fgrid)>=-1e-8)
            assert abs(fgrid[-1]-peak)<1e-8
    xgrid=dgrid+fgrid/frame_k+seat*(-np.expm1(-fgrid/sf))
    target=min(peak,cap)
    # First crossing of target; avoids taking the end of a plateau.
    i=int(np.searchsorted(fgrid,target,side="left"))
    i=min(max(i,1),len(fgrid)-1)
    xpeak=float(np.interp(target,fgrid[i-1:i+1],xgrid[i-1:i+1]))
    event=2+(gap+xpeak)/speed
    end_force=target; end_x=xpeak
    tail_duration=0.; tail_source_duration=0.
    if peak>cap:
        outcome="load_limit_no_fracture"
        tail_t=np.array([0.,2.]); tail_f=np.array([target,target]); tail_x=np.array([xpeak,xpeak])
    else:
        # Rescale source tail time by travel scale and nominal loading-rate ratio.
        # This is NOT a measured fracture duration for the target specimen.
        scale=dpeak/shape.peak_travel_mm
        time_scale=scale*shape.source_rate/meta["rate_mm_min"]
        tail_t=shape.tail_t*time_scale
        tail_f=shape.tail_f*peak
        tail_x=xpeak+shape.tail_x*dpeak
        tail_source_duration=float(shape.tail_t[-1])
        outcome=("transferred_observed_force_drop" if np.min(shape.tail_f)<=.2
                 else "source_endpoint_under_load")
        # No extrapolation beyond the published tail.
    tail_duration=float(tail_t[-1])
    end_force=float(tail_f[-1]); end_x=float(tail_x[-1])
    retract=event+tail_duration
    duration=float(np.ceil(retract+(gap+end_x)/.4+3))
    t=np.arange(round(duration/DT)+1)*DT
    shaft=np.minimum(np.maximum(0,(t-2)*speed),gap+xpeak)
    f=np.interp(np.maximum(0,shaft-gap),xgrid,fgrid)
    f=np.minimum(f,cap)
    post=(t>=event)&(t<retract)
    if post.any():
        elapsed=t[post]-event
        shaft[post]=gap+np.interp(elapsed,tail_t,tail_x)
        f[post]=np.interp(elapsed,tail_t,tail_f)
    # Retraction is explicitly modeled, not a published fracture observation.
    un=t>=retract
    shaft[un]=np.maximum(0,gap+end_x-.4*(t[un]-retract))
    # Unloading proxy: force decays with initial series stiffness, with
    # no negative force and no reloading after a prior drop.
    series_k=1/(1/k+1/frame_k)
    f[un]=np.maximum(0,end_force-series_k*.4*(t[un]-retract))
    f[shaft<=gap]=0
    f=np.clip(f,0,cap)
    d=np.maximum(0,shaft-gap-f/frame_k-seat*(-np.expm1(-f/sf)))
    share=(meta["span_mm"]/2-meta["offset_mm"])/meta["span_mm"]
    frame=pd.DataFrame({"time_s":t,"trueTotal":f,"trueSpecimenDeflection":d,
        "driveDisplacement":shaft,"plant.leftTrue":share*f,"plant.rightTrue":(1-share)*f,
        "phase":np.where(t<2,"idle",np.where(t<event,"loading",np.where(t<retract,outcome,"modeled_retraction")))})
    meta.update({"source_trace":shape.trace_id,"source_sha256":shape.source_sha256,"source_doi":DOI,
        "source_layer_mm":shape.layer_mm,"source_tail_duration_s":tail_source_duration,
        "transferred_tail_duration_s":tail_duration,"shape_slope":shape.slope,"event_s":event,
        "outcome":outcome,"duration_s":duration,"fracture_tau_s":None,
        "modeled_peak_n":float(f.max()),"source_orientation_known":False,"elastic_anchor_applied":anchor_applied,
        "source_transfer":"dimensionless travel/force, not a target-material measurement"})
    # The discrete sample grid may miss an abrupt source peak by one time step.
    v3.validate(frame,meta)
    return frame,meta

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--harvard-dir",type=Path,required=True)
    p.add_argument("--trace-points",type=Path,required=True)
    p.add_argument("--trace-results",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,required=True)
    p.add_argument("--truth-only",action="store_true")
    p.add_argument("--elastic-anchor",action="store_true",help="Constrain early loading to the prescribed beam stiffness")
    p.add_argument("--replicates",type=int,default=5)
    a=p.parse_args()
    if not 1<=a.replicates<=50:p.error("replicates 1..50")
    root=a.output_dir.resolve(); root.mkdir(parents=True,exist_ok=False)
    (root/"model_truth").mkdir()
    harvard,reject=raw_library(a.harvard_dir)
    external,rej2=external_library(a.trace_points,a.trace_results)
    train=[s for s in harvard if s.layer_mm in (.1,.2)]
    hold=[s for s in harvard if s.layer_mm==.3]
    assert len(train)>=20 and len(hold)>=10
    scores=score(hold+external,train)
    pd.DataFrame(scores).to_csv(root/"PUBLISHED_shape_holdout_scores.csv",index=False)
    pd.DataFrame([metrics(s) for s in harvard+external]).to_csv(root/"PUBLISHED_source_shape_metrics.csv",index=False)
    # Export normalized library with its source provenance, not as measured rig data.
    lib={"data_origin":"PUBLISHED_REFERENCE_TRANSFORMED","source_doi":DOI,
         "training_layers_mm":[.1,.2],"holdout_layers_mm":[.3],
         "grid":GRID.tolist(),"curves":[{"metadata":metrics(s),"pre":s.pre.tolist(),
             "tail_t":s.tail_t.tolist(),"tail_x":s.tail_x.tolist(),"tail_f":s.tail_f.tolist()} for s in train]}
    (root/"PUBLISHED_training_shape_library.json").write_text(json.dumps(lib,allow_nan=False),encoding="utf-8")
    print("SOURCE_COUNTS",len(harvard),len(train),len(hold),len(external),"reject",reject+rej2,flush=True)
    df=pd.DataFrame(scores)
    report=df.groupby("cohort").agg({c:"mean" for c in df.columns if c.endswith("_mae_pct_peak")})
    print(report.to_string(),flush=True)
    print("TAIL_STATS",pd.DataFrame([metrics(s) for s in harvard])[["tail_duration_s","tail_terminal_force_fraction","observed_80pct_drop","normalized_initial_slope"]].describe(include="all").to_string(),flush=True)
    fig,ax=plt.subplots(figsize=(9,6))
    for s in train: ax.plot(GRID,s.raw_pre,alpha=.12,color="tab:blue")
    for s in hold: ax.plot(GRID,s.raw_pre,alpha=.12,color="tab:orange")
    ax.plot(GRID,np.median([s.pre for s in train],axis=0),label="Training median",lw=2)
    ax.plot(GRID,(GRID-.2*GRID**3)/.8,"--",label="V3 cubic eta=0.20")
    ax.plot(GRID,(GRID-.05*GRID**3)/.95,":",label="V3 cubic eta=0.05")
    ax.set(xlabel="Normalized corrected travel to observed peak",ylabel="Normalized force",title="Published PLA loading curves: train (blue) / held-out layer (orange)")
    ax.legend();ax.grid(alpha=.2);fig.tight_layout();fig.savefig(root/"PUBLISHED_normalized_loading.png",dpi=160);plt.close(fig)
    # Deterministic random draws from training library; no holdout leakage.
    rng=np.random.default_rng(20261213)
    draws=rng.permutation(len(train))
    results=[];captures=[];cases=[]
    fig,ax=plt.subplots(figsize=(9,6))
    idx=0
    for j,recipe in enumerate((*v3.RECIPES,v3.LIMIT)):
        for i in range(1 if recipe==v3.LIMIT else a.replicates):
            shape=train[draws[idx%len(draws)]];idx+=1
            key=f"{recipe.name}_{i+1:02d}"
            frame,meta=empirical_plant(recipe,92000+j*100+i,shape,elastic_anchor=a.elastic_anchor)
            path=root/"model_truth"/f"SYNTHETIC_{key}.csv.gz"
            frame.assign(data_origin="SYNTHETIC_MODEL_TRUTH").to_csv(path,index=False,compression={"method":"gzip","mtime":0})
            meta.update({"scenario_id":key,"data_origin":ORIGIN,"truth_sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
            results.append(meta)
            load=frame.phase.ne("modeled_retraction")
            ax.plot(frame.trueSpecimenDeflection[load],frame.trueTotal[load],alpha=.6,label=recipe.name if i==0 else None)
            if i==0:cases.append((key,frame,meta))
    ax.set(xlabel="Modeled specimen deflection (mm)",ylabel="True force (N)",title="SYNTHETIC ONLY: published-shape transfer")
    ax.legend();ax.grid(alpha=.2);fig.tight_layout();fig.savefig(root/"SYNTHETIC_force_displacement.png",dpi=160);plt.close(fig)
    if not a.truth_only:
        for j,(key,frame,meta) in enumerate(cases):
            for rate in ((10,80) if j in (0,1) else (10,)):
                name=f"v4_{key}_{rate}sps";acquisition.SAMPLE_DURATION_S=meta["duration_s"]
                scenario=acquisition.Scenario(name,model="V4PublishedShapeTransfer",left_sps=rate,right_sps=rate,
                    right_phase_ms=5.,left_clock_ppm=-110.,right_clock_ppm=140.,
                    encoder_inl_amplitude_deg=.25,temperature_start_c=20.,temperature_end_c=20.7,
                    environment_noise_rms_pct_fs=.015,seed=94000+j*10+rate,
                    description="Synthetic shape transfer; published normalized source, hypothetical target mechanics and sensor dynamics.")
                dyn=v3.with_sensor_dynamics(frame,rate,rate,scenario.seed+1)
                result=acquisition.simulate(scenario,dyn,root)
                bundle=json.loads(result["capture_path"].read_text(encoding="utf-8"))
                assert bundle["data_origin"]==ORIGIN and not bundle["force_peak_observability"]["peak_verified"]
                assert hashlib.sha256(bundle["raw_jsonl"].encode()).hexdigest()==bundle["raw_jsonl_sha256"]
                summary=result["summary"]; summary.update({"mechanical_case":key,"source_trace":meta["source_trace"],"source_sha256":meta["source_sha256"],"outcome":meta["outcome"],"data_origin":ORIGIN})
                captures.append(summary)
                print(name,"truth",round(meta["modeled_peak_n"],2),"observed",summary["maximum_observed_strict_pair_force_N"],flush=True)
    pd.DataFrame(results).to_csv(root/"SYNTHETIC_specimen_summary.csv",index=False)
    if captures:pd.DataFrame(captures).to_csv(root/"SYNTHETIC_capture_summary.csv",index=False)
    manifest={"data_origin":ORIGIN,"physical_validation":False,"peak_verified":False,
        "source_doi":DOI,"elastic_anchor":a.elastic_anchor,"source_count":len(harvard),"training_count":len(train),"holdout_count":len(hold),
        "external_count":len(external),"rejects":reject+rej2,"validation":report.to_dict(orient="index"),
        "generator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limitations":["shape validation after peak normalization, not absolute strength prediction; published holdout scores refer to the unanchored shape library",
        "Harvard orientation not established; no validated orientation-dependent fracture law",
        "source displacement channels identical; shape transfer is an effective travel proxy, not isolated specimen deformation",
        "tail duration rescaled by assumed test speed, not target fracture kinetics",
        "external V09 cellular geometry and V10 corrected travel are transfer checks only",
        "unloading and machine compliance remain assumed; no physical operation or evidence"],
        "specimens":results,"captures":captures}
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(f"COMPLETE {len(results)} synthetic curves, {len(captures)} captures",flush=True)

if __name__=="__main__":
    main()
