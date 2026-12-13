"""V4.1 orientation-conditioned calibration scenarios; NOT measured curves.

Uses V4 plant, V3 specimen/rig draws, existing beam stiffness and app exporter.
Pre-peak shape is constrained by published group summaries, not digitized curves.
Mode choices are scenario coverage, not empirical probabilities.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
import matplotlib.pyplot as plt
import generate_empirical_scenarios_v4 as v4
import generate_physics_scenarios_v3 as v3

LIMA="10.1590/1517-7076-RMAT-2022-0177"
BUSS="10.3390/jmmp10010021"
REVERTE="10.3390/ma13081924"
# Reported group means, de Lima Table 4, 25 C. The reported yield
# method is not established as a 5% departure; mapping is an assumption.
LIMA25={"flat":(2032.,49.70,56.81,.044),
        "upright":(1505.,30.95,31.02,.023)}
BUSS_CASES={30:("cubic",20.41,.27,10.83,.21),50:("cubic",23.41,.31,11.12,2.23),
            100:("rectilinear",37.15,.83,22.57,2.47)}

def calibrated_shape(orientation,mode,seed,recipe):
    E,sy,sp,ep=LIMA25[orientation]
    rng=np.random.default_rng(seed+30000)
    slope=ep*E/sp # dimensionless initial slope; transfer peak/elastic deflection ratio
    ratio=sy/sp
    # variation is hypothetical; source group covariance not available.
    if orientation=="flat":
        ratio=float(np.clip(ratio+rng.normal(0,.012),.82,.91))
        slope*=float(rng.uniform(.96,1.04))
    else:
        ratio=float(np.clip(ratio+rng.normal(0,.003),.985,.999))
        slope*=float(rng.uniform(.98,1.02))
    # Place the reported yield stress at a 5% deviation from the elastic line.
    # This is an explicit modeling convention, not a reported strain at yield.
    uy=ratio/(.95*slope)
    assert 0<uy<1
    u0=.8*uy
    knots=np.array([0,u0/2,u0,uy,1.])
    values=np.array([0,slope*u0/2,slope*u0,ratio,1.])
    pre=PchipInterpolator(knots,values)(v4.GRID)
    pre=np.where(v4.GRID<=u0,slope*v4.GRID,pre)
    pre=np.maximum.accumulate(np.clip(pre,0,1));pre[-1]=1.
    # Source travel/time normalization is chosen so V4 uses target travel
    # scale 1, and its time scaling is 1 for the 2 mm/min scenario.
    # Tail shape/duration is intentionally hypothetical; no measured probability.
    _,m=v3.plant(recipe,seed)
    dpeak=slope*m["uncensored_failure_force_n"]/m["initial_stiffness_n_per_mm"]
    if mode=="brittle_interface":
        duration=float(rng.uniform(.045,.12))
        tt=np.array([0,duration*.20,duration,duration+.20])
        xx=tt*(2/60)/dpeak
        yy=np.array([1.,.92,.025,.0])
    elif mode=="flat_complete_break":
        tt=np.array([0,5,12,16,16.15,16.5])
        xx=tt*(2/60)/dpeak
        yy=np.array([1.,.985,.96,.93,.018,0])
    elif mode=="wall_delamination":
        tt=np.array([0,2,2.12,6,14,20])
        xx=tt*(2/60)/dpeak
        yy=np.array([1,.98,.69,.78,.87,.82])
    elif mode=="censored_under_load":
        tt=np.array([0,3,7]);xx=tt*(2/60)/dpeak
        yy=np.array([1.,.99,.96])
    else:
        duration=float(rng.uniform(18,34))
        tt=np.array([0,duration*.35,duration*.7,duration])
        xx=tt*(2/60)/dpeak
        yy=np.array([1.,.993,.965,.91])
    # This is an analytic synthetic curve, NOT a source trace/file.
    descriptor={"orientation":orientation,"mode":mode,"seed":seed,"lima25":LIMA25[orientation],
                "ratio":ratio,"slope":slope,"tail_f":yy.tolist(),"tail_t":tt.tolist()}
    sha=hashlib.sha256(json.dumps(descriptor,sort_keys=True).encode()).hexdigest()
    shape=v4.Shape("ANALYTIC_V41_"+mode,"synthetic_summary_calibration",None,sha,
                    m["uncensored_failure_force_n"],dpeak,slope,pre,pre.copy(),tt,xx,yy,2.,"modeled_scenario")
    return shape,descriptor

def calculate_transition(frame,k,height,span,tol=.05,sustain=.1):
    f=frame.trueTotal.to_numpy();x=frame.trueSpecimenDeflection.to_numpy()
    peak=int(np.argmax(f));x=x[:peak+1];f=f[:peak+1]
    good=(x>=.0025*span**2/(6*height))&(f<=(1-tol)*k*x)
    start=None
    for i,yes in enumerate(good):
        if not yes:start=None
        elif start is None:start=i
        elif x[i]-x[start]>=sustain:return float(x[start]),float(f[start])
    return None,None

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,required=True)
    a=parser.parse_args()
    root=a.output_dir.resolve();root.mkdir(parents=True,exist_ok=False)
    (root/"model_truth").mkdir()
    cases=[]
    # Same seeds / strength and stiffness priors as V4, to isolate shape changes.
    for orientation,recipe,modes,seed0 in [
        ("flat",v3.RECIPES[0],["ductile_softening","ductile_softening","wall_delamination","flat_complete_break","ductile_softening"],92000),
        ("upright",v3.RECIPES[1],["brittle_interface","brittle_interface","brittle_interface","brittle_interface","censored_under_load"],92100)]:
        for i,mode in enumerate(modes):
            cases.append((f"{orientation}_solid_{i+1:02d}",orientation,recipe,seed0+i,mode,"Reverte strength/modulus; de Lima 25 C shape"))
    # Buss Y = flatwise and Z = upright. E assumptions retained separately.
    for p,(pattern,y,ys,z,zs) in BUSS_CASES.items():
        for orientation,strength,sd,axis in [("flat",y,ys,"Y"),("upright",z,zs,"Z")]:
            # Explicitly assumed effective modulus, relative shell/core scaling.
            E=(1800 if orientation=="flat" else 1550)*(.45+.55*p/100)/(.45+.55*.5)
            recipe=v3.Recipe(f"{orientation}_buss_{p}",strength,sd,E,.08*E,BUSS+"; E assumed",p)
            mode="brittle_interface" if axis=="Z" else "wall_delamination" if p==30 else "ductile_softening"
            cases.append((f"{orientation}_buss_{p}",orientation,recipe,93000+p+(axis=="Z"),mode,"Buss strength; assumed modulus; de Lima shape"))
    records=[]; data={}
    for key,orientation,recipe,seed,mode,prior in cases:
        shape,descriptor=calibrated_shape(orientation,mode,seed,recipe)
        frame,m=v4.empirical_plant(recipe,seed,shape,elastic_anchor=True)
        # Clear inherited Harvard-source fields: shape is analytic, no raw source.
        for k in ("source_trace","source_sha256","source_doi","source_layer_mm","source_orientation_known","source_tail_duration_s","source_transfer"):
            m.pop(k,None)
        m.update(scenario_id=key,orientation=orientation,data_origin=v3.ORIGIN,shape_source_doi=LIMA,
                 failure_mode_source_doi=BUSS,analytic_shape_sha256=shape.source_sha256,
                 source_is_raw_trace=False,modeled_failure_mode=mode,calibration=prior,
                 mode_probability_estimated=False,reported_yield_mapping_assumed=True,
                 outcome=mode,
                 shape_descriptor=descriptor)
        shown=frame[frame.phase!="modeled_retraction"]
        x=shown.trueSpecimenDeflection.to_numpy();f=shown.trueTotal.to_numpy()
        peak=int(np.argmax(f));F=float(f[peak]);dp=float(x[peak])
        k=m["initial_stiffness_n_per_mm"]
        dl,fl=calculate_transition(shown,k,m["height_mm"],m["span_mm"])
        if dl is not None:assert dl<=dp and fl<=F
        tail=f[peak:];min_fraction=float(tail.min()/F)
        # forward mechanical work up to peak, not fracture toughness
        work=float(np.trapezoid(f[:peak+1],x[:peak+1]))
        m.update(peak_N=F,peak_mm=dp,transition_mm=dl,transition_N=fl,
                 transition_fraction=fl/F if fl is not None else None,
                 min_tail_fraction=min_fraction,work_to_peak_mJ=work)
        path=root/"model_truth"/f"SYNTHETIC_{key}.csv.gz"
        frame.assign(data_origin="SYNTHETIC_MODEL_TRUTH").to_csv(path,index=False,compression={"method":"gzip","mtime":0})
        m["truth_sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
        records.append(m);data[key]=(x,f,m)
        print(key,round(F,2),round(dp,2),dl,fl,mode,round(min_fraction,3),flush=True)
    # Additional numerical overlay for easy inspection with transition markers.
    for cohort in ("solid","buss"):
        fig,ax=plt.subplots(figsize=(8,5.1))
        for key,(x,f,m) in data.items():
            if cohort not in key:continue
            color="#176b87" if m["orientation"]=="flat" else "#b65c39"
            ax.plot(x,f,color=color,alpha=.72,lw=1.35)
            if m["transition_mm"] is not None:
                ax.scatter(m["transition_mm"],m["transition_N"],s=23,facecolor="white",edgecolor=color,zorder=4)
        ax.plot([],[],color="#176b87",label="Flad");ax.plot([],[],color="#b65c39",label="Stående")
        ax.scatter([],[],s=23,facecolor="white",edgecolor="#64748b",label="5 % afvigelse")
        ax.legend(frameon=False,loc="upper left",ncol=3,fontsize=9)
        ax.set(xlabel="Midterudbøjning (mm)",ylabel="Kraft (N)",xlim=(0,None),ylim=(0,None))
        ax.spines[["top","right"]].set_visible(False);ax.grid(alpha=.18)
        fig.text(.5,.015,"Syntetiske data",ha="center",color="#64748b",fontsize=9)
        fig.tight_layout(rect=(0,.045,1,1))
        for ext in ("png","svg"):fig.savefig(root/f"overlay_{cohort}.{ext}",dpi=180)
        plt.close(fig)
    pd.DataFrame(records).to_csv(root/"summary.csv",index=False)
    (root/"manifest.json").write_text(json.dumps({"data_origin":v3.ORIGIN,"physical_validation":False,
        "modeled_failure_modes_not_probabilities":True,"sensor_captures_generated":False,
        "specimens":records},indent=2,allow_nan=False),encoding="utf-8")
    print("COMPLETE",len(records),flush=True)
if __name__=="__main__":main()
