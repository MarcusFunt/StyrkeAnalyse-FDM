"""Numerical report figures from existing V4 truth. No image generation.
Transition is a proportional-limit proxy, not proven material yield.
"""
import argparse
import csv
import gzip
import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

COLORS={"flat":"#176b87","upright":"#b65c39"}
NAMES={"flat":"Flad","upright":"Stående"}
def detect(x, f, k, start, threshold=.05, sustain=.1):
    """First pre-peak interval of at least sustain mm below elastic reference.
    Input is model truth sampled in chronological order, from corrected zero.
    Return first qualifying point; no extrapolation if the interval is absent.
    """
    peak=int(np.argmax(f))
    x,f=x[:peak+1],f[:peak+1]
    if not np.all(np.diff(x)>=-1e-8):
        return None
    good=(x>=start)&(f<=(1-threshold)*k*x)
    begin=None
    for i,yes in enumerate(good):
        if not yes: begin=None
        elif begin is None: begin=i
        elif x[i]-x[begin]>=sustain:
            return float(x[begin]),float(f[begin])
    return None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--truth",type=Path,required=True)
    p.add_argument("--metrics",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    m=json.loads((a.truth/"manifest.json").read_text(encoding="utf-8"))
    assert m["data_origin"]=="SYNTHETIC_NOT_MEASURED"
    with a.metrics.open(encoding="utf-8",newline="") as fh:
        slopes={r["specimen_id"]:float(r["value"]) for r in csv.DictReader(fh)
                if r["metric"]=="slope_n_per_mm" and r["eligible"].lower()=="true"}
    rows=[]
    fig,ax=plt.subplots(figsize=(8,5.2))
    def style(ax):
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(alpha=.22)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda n,_:f"{n:g}".replace(".",",")))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda n,_:f"{n:g}".replace(".",",")))
        ax.set_xlabel("Midterudbøjning (mm)")
        ax.set_ylabel("Kraft (N)")
    for r in m["specimens"]:
        key=r["scenario_id"]
        orient=key.split("_")[0]
        if orient not in COLORS:continue
        k=slopes.get("SYN-"+key)
        if k is None: continue
        with gzip.open(a.truth/"model_truth"/f"SYNTHETIC_{key}.csv.gz","rt",encoding="utf-8") as fh:
            data=[z for z in csv.DictReader(fh) if z["phase"]!="modeled_retraction"]
        x=np.array([float(z["trueSpecimenDeflection"]) for z in data])
        f=np.array([float(z["trueTotal"]) for z in data])
        peak=int(np.argmax(f))
        start=.0025*r["span_mm"]**2/(6*r["height_mm"])
        tr=detect(x,f,k,start)
        tr10=detect(x,f,k,start,.10)
        ax.plot(x,f,color=COLORS[orient],alpha=.62,lw=1.5)
        if tr: ax.scatter(*tr,s=22,facecolor="white",edgecolor=COLORS[orient],zorder=4)
        rows.append({"specimen":key,"orientation":orient,"k_N_mm":k,
          "peak_N":float(f[peak]),"peak_mm":float(x[peak]),
          "onset_5pct_mm":tr[0] if tr else None,"onset_5pct_N":tr[1] if tr else None,
          "onset_5pct_nominal_strain":6*r["height_mm"]*tr[0]/r["span_mm"]**2 if tr else None,
          "onset_10pct_mm":tr10[0] if tr10 else None,"onset_10pct_N":tr10[1] if tr10 else None,
          "min_tail_fraction":float(np.min(f[peak:])/f[peak]),
          "recorded_major_drop":bool(np.min(f[peak:])<=.2*f[peak])})
    style(ax)
    for orient in COLORS:ax.plot([],[],color=COLORS[orient],label=NAMES[orient])
    ax.scatter([],[],s=22,facecolor="white",edgecolor="#64748b",label="5 % afvigelse")
    ax.legend(loc="upper left",frameon=False,ncol=3,fontsize=9)
    ax.set_xlim(left=0);ax.set_ylim(bottom=0)
    fig.text(.5,.015,"Syntetiske data",ha="center",color="#64748b",fontsize=9)
    fig.tight_layout(rect=(0,.045,1,1))
    for ext in ("svg","png"):fig.savefig(a.output/("overgang_faktiske_V4_kurver."+ext),dpi=220)
    plt.close(fig)
    # Analytic illustration only; normalized axes so no invented specimen values.
    fig,ax=plt.subplots(figsize=(8,4.7))
    t=np.linspace(0,1,100)
    ax.plot(t,t,color="#475569",lw=2.2)
    u=np.linspace(1,3.8,180)
    flat=1+.64*(u-1)-.13*(u-1)**2
    ax.plot(u,flat,color=COLORS["flat"],lw=2.5,label="Flad – mulig duktil respons")
    v=np.linspace(1,1.52,100)
    up=1+.29*(v-1)-.24*(v-1)**2
    ax.plot(v,up,color=COLORS["upright"],lw=2.5,label="Stående – hypotetisk lagbrud")
    ax.plot([v[-1],v[-1]+.045,v[-1]+.12],[up[-1],.04,0],color=COLORS["upright"],lw=2.5)
    ax.plot([1,2.4],[1,2.4],ls="--",color="#94a3b8",lw=1,label="Lineær bjælkemodel")
    ax.scatter([1],[1],facecolor="white",edgecolor="#475569",s=40,zorder=4)
    ax.annotate("Proportionalitetsgrænse",xy=(1,1),xytext=(.2,1.52),arrowprops={"arrowstyle":"-","color":"#64748b"},fontsize=10)
    ax.annotate("Brat lastfald",xy=(1.565,.12),xytext=(1.85,.35),arrowprops={"arrowstyle":"-","color":"#b65c39"},fontsize=10,color=COLORS["upright"])
    ax.text(2.35,1.48,"Ikke-lineær respons",color=COLORS["flat"],fontsize=10)
    ax.set(xlim=(0,3.95),ylim=(0,2.5),xlabel="Relativ midterudbøjning, δ / δ₀",ylabel="Relativ kraft, F / F₀")
    ax.spines[["top","right"]].set_visible(False);ax.grid(alpha=.17)
    ax.legend(frameon=False,loc="upper left",fontsize=9)
    fig.text(.5,.015,"Syntetiske data – konceptuel figur",ha="center",color="#64748b",fontsize=9)
    fig.tight_layout(rect=(0,.045,1,1))
    for ext in ("svg","png"):fig.savefig(a.output/("hybrid_mekanismehypotese."+ext),dpi=220)
    plt.close(fig)
    (a.output/"transition_results.json").write_text(json.dumps({"data_origin":"SYNTHETIC_NOT_MEASURED","threshold":.05,"sustained_mm":.1,"results":rows},indent=2),encoding="utf-8")
    print(json.dumps(rows,indent=2),flush=True)

if __name__=="__main__":main()
