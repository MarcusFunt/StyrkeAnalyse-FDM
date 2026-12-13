"""Audit original published PLA traces. No orientation is inferred from I/II/III."""
import argparse, csv, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

def onset(x,f,peak,lo=.10,hi=.25,tol=.05,hold_mm=.10):
    # Preload-corrected elastic line; fit only ascending pre-peak points.
    F=f[peak]
    x,f=x[:peak+1],f[:peak+1]
    sel=(f>=lo*F)&(f<=hi*F)
    if sel.sum()<10:return None
    k,c=np.polyfit(x[sel],f[sel],1)
    if k<=0:return None
    x0=-c/k
    baseline=k*(x-x0)
    # Restrict detection to after fitted interval and forward travel.
    start=int(np.flatnonzero(sel)[-1])+1
    begin=None
    for i in range(start,len(x)):
        if (i>0 and x[i]<x[i-1]-1e-8) or baseline[i]<=0 or abs(f[i]-baseline[i])<tol*baseline[i]:
            begin=None;continue
        if begin is None:begin=i
        elif x[i]-x[begin]>=hold_mm:
            j=begin
            return dict(force_fraction=float(f[j]/F),force_N=float(f[j]),
                        corrected_travel_mm=float(x[j]-x0),slope_N_mm=float(k),
                        departure_sign="softening" if f[j]<baseline[j] else "hardening")
    return None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    m=pd.read_csv(a.source/"manifest.csv")
    rows=[]
    for _,r in m[m.material=="PLA"].iterrows():
        file=a.source/r.filename
        assert hashlib.sha256(file.read_bytes()).hexdigest()==r.sha256
        data=np.loadtxt(file,skiprows=10,delimiter="\t",encoding="cp1252")
        t,x,f=data[:,0],data[:,1],data[:,4]
        peak=int(np.argmax(f))
        # source endpoint or before substantial reverse travel.
        tail=x[peak:]
        rev=np.flatnonzero(tail<np.maximum.accumulate(tail)-.02*(x[peak]-x[0]))
        end=peak+int(rev[0]) if len(rev) else len(f)
        end=max(peak+1,end)
        row=dict(filename=r.filename,source_label=r.specimen_label,source_sha256=r.sha256,
                 layer_mm=r.layer_height_mm,source_group=r.specimen_label.split("_")[2],
                 peak_N=float(f[peak]),tail_end_fraction=float(f[end-1]/f[peak]),
                 drop80=bool(min(f[peak:end])<=.2*f[peak]))
        # Source export contains crosshead travel, not an independent midspan sensor.
        for label,lo,hi,tol in [("primary",.10,.25,.05),("fit_sensitivity",.15,.30,.05),("threshold_sensitivity",.10,.25,.10)]:
            v=onset(x,f,peak,lo,hi,tol)
            for k,val in (v or {"force_fraction":None,"force_N":None,"corrected_travel_mm":None,"slope_N_mm":None,"departure_sign":None}).items():
                row[label+"_"+k]=val
        rows.append(row)
    df=pd.DataFrame(rows)
    df.to_csv(a.output/"published_PLA_transition_audit.csv",index=False)
    def summary(col):
        z=df[col].dropna()
        return dict(n=len(z),median=float(z.median()),p10=float(z.quantile(.1)),p90=float(z.quantile(.9)),minimum=float(z.min()),maximum=float(z.max()))
    train=df[df.layer_mm<.3];test=df[df.layer_mm==.3]
    pred=float(train.primary_force_fraction.median())
    hold=test.primary_force_fraction.dropna()
    result={"origin":"PUBLISHED_REFERENCE_CROSSHEAD_TRAVEL","n":len(df),"source_doi":"10.7910/DVN/1ARRM2",
        "major_drop_by_source_group":df.groupby("source_group").drop80.agg(["sum","count"]).to_dict(orient="index"),
        "major_drop_by_layer":df.groupby("layer_mm").drop80.agg(["sum","count"]).to_dict(orient="index"),
        "primary":summary("primary_force_fraction"),"fit_sensitivity":summary("fit_sensitivity_force_fraction"),
        "threshold_sensitivity":summary("threshold_sensitivity_force_fraction"),
        "primary_travel_mm":summary("primary_corrected_travel_mm"),
        "primary_departure_sign":df.primary_departure_sign.value_counts().to_dict(),
        "heldout_layer_03":{"train_median":pred,"n":len(hold),"MAE_fraction_peak":float(abs(hold-pred).mean()),
                            "RMSE_fraction_peak":float(np.sqrt(np.mean((hold-pred)**2)))},
        "limitations":["source build orientation not established","source travel includes machine/contact contributions","5% sustained departure is operational, not plastic yield proof","layer holdout within one study only; peak normalization requires peak reference"]}
    (a.output/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    print(json.dumps(result,indent=2),flush=True)

if __name__=="__main__":main()
