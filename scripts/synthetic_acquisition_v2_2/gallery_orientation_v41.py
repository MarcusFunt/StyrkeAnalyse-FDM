"""Build the V4.1 gallery from native campaign SVGs; retain explicit provenance."""
import argparse,csv,html,json,statistics,hashlib,gzip,math
from pathlib import Path
from collections import defaultdict

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",type=Path,required=True)
    a=p.parse_args();root=a.root
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    rows=manifest["specimens"]
    assert len(rows)==16 and manifest["data_origin"]=="SYNTHETIC_NOT_MEASURED"
    metrics={}
    for cohort in ("solid","buss"):
        with (root/("campaign_"+cohort)/"specimen-metrics.csv").open(encoding="utf-8",newline="") as fh:
            for r in csv.DictReader(fh):
                metrics.setdefault(r["specimen_id"],{})[r["metric"]]=(r,cohort)
    groups=defaultdict(list)
    body=['<!doctype html><html lang="en"><meta charset="utf-8"><title>V4.1 — numerical specimen gallery</title><style>body{max-width:900px;margin:32px auto;padding:0 20px;font:16px/1.5 system-ui;color:#172534;background:white}h1{font-size:26px}figure{margin:28px 0 34px;border-bottom:1px solid #e8edf0;padding-bottom:24px}svg{width:100%;height:auto}figcaption{font-size:15px;max-width:750px}small{color:#64748b}img{width:100%;height:auto}</style><h1>V4.1 — orientation-conditioned PLA bending</h1><p>16 simulated curves; not laboratory results. The first ten retain V4 Reverte priors. Six Buss cases use reported strength and assumed modulus. Tail modes are deliberate scenarios, not observed probabilities. The open-circle transition marker in the overlays denotes a sustained 5% departure from the linear reference; a missing point is not evidence of perfect elasticity.</p>']
    modes={"ductile_softening":"The curve continues rising beyond the transition, then softens gradually while retaining load. Compatible with distributed deformation or damage; plasticity not proven.",
        "wall_delamination":"A sudden partial drop followed by renewed load-bearing is consistent with outer-wall separation and redistribution to the core. Mode is imposed, not diagnosed from fracture images.",
        "flat_complete_break":"A broad nonlinear region precedes complete separation. This is a counterexample to treating all flat prints as ductile throughout.",
        "brittle_interface":"Near-linear loading, limited rounding near maximum, then abrupt load loss. Represents the interlayer-fracture hypothesis; the drop time is assumed.",
        "censored_under_load":"The record ends under substantial load. Neither fracture nor continued integrity beyond the endpoint can be inferred."}
    import base64
    for cohort in ("solid","buss"):
        img=base64.b64encode((root/f"overlay_{cohort}.png").read_bytes()).decode()
        body.append(f'<h2>{"Original V4 strength priors" if cohort=="solid" else "Buss infill scenarios"}</h2><figure><img alt="{cohort} overlay" src="data:image/png;base64,{img}"><figcaption>Common axes, with a marker wherever the 5% departure persists for 0.1 mm before peak.</figcaption></figure>')
        for m in rows:
            key=m["scenario_id"]
            if cohort not in key:continue
            groups[(cohort,m["orientation"])].append(m)
            entry=metrics["SYN-"+key]
            r,_=entry["peak_force_n"]
            assert r["source_origin"]=="synthetic"
            svg=(root/("campaign_"+cohort)/r["trace_figure"]).read_text(encoding="utf-8")
            assert svg.count("Syntetiske data")==1
            q=m["transition_N"];d=m["transition_mm"]
            trans=(f"5% departure at {q:.1f} N and {d:.2f} mm." if q is not None
                   else "No sustained 5% departure detected before peak; onset unresolved.")
            slope=m["initial_stiffness_n_per_mm"]
            caption=f"Initial stiffness {slope:.1f} N/mm. {trans} Peak {m['peak_N']:.1f} N at {m['peak_mm']:.2f} mm. "+modes[m["modeled_failure_mode"]]
            body.append(f'<figure>{svg}<figcaption><strong>{html.escape(key.replace("_"," "))}.</strong> {html.escape(caption)}</figcaption></figure>')
            with gzip.open(root/"model_truth"/f"SYNTHETIC_{key}.csv.gz","rt",encoding="utf-8") as fh:
                raw=list(csv.DictReader(fh))
            assert hashlib.sha256((root/"model_truth"/f"SYNTHETIC_{key}.csv.gz").read_bytes()).hexdigest()==m["truth_sha256"]
            assert all(math.isclose(float(x["plant.leftTrue"])+float(x["plant.rightTrue"]),float(x["trueTotal"]),abs_tol=1e-8) for x in raw)
            assert all(0<=float(x["trueTotal"])<=250 for x in raw)
    body.append('<p><small>Sources: Reverte et al. (2020), DOI 10.3390/ma13081924; de Lima et al. (2022), DOI 10.1590/1517-7076-RMAT-2022-0177; Buss et al. (2026), DOI 10.3390/jmmp10010021. Curves are calibrated synthetic scenarios and not independent verification. Direct model-truth deflection was used; no sensor captures were generated.</small></p></html>')
    (root/"V41_curve_gallery.html").write_text("".join(body),encoding="utf-8")
    stats=[]
    for (cohort,o),ms in groups.items():
        avg=lambda k:statistics.mean(m[k] for m in ms if m[k] is not None) if any(m[k] is not None for m in ms) else None
        stats.append({"cohort":cohort,"orientation":o,"count":len(ms),"mean_peak_N":avg("peak_N"),"mean_peak_mm":avg("peak_mm"),"mean_k_N_mm":avg("initial_stiffness_n_per_mm"),"mean_work_to_peak_mJ":avg("work_to_peak_mJ"),"detected_transition":sum(m["transition_N"] is not None for m in ms),"mean_transition_N":avg("transition_N"),"mean_transition_mm":avg("transition_mm")})
    print(json.dumps({"group_stats":stats,"native_figure_count":sum(len(list((root/("campaign_"+x)).glob("*.svg"))) for x in ("solid","buss")),"gallery":str(root/"V41_curve_gallery.html")},indent=2),flush=True)

if __name__=="__main__":main()
