"""Native StyrkeAnalyse-FDM campaign exporter for V4.1 model truth."""
import argparse,csv,gzip,io,json,copy
from pathlib import Path
from fdm_strength.flexure_bundle import create_bundle
from fdm_strength.flexure_campaign import write_campaign

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    a=p.parse_args();root=a.root
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    assert manifest["data_origin"]=="SYNTHETIC_NOT_MEASURED"
    repo=Path(__file__).resolve().parents[2]
    golden=json.loads((repo/"examples/flexure/golden.json").read_text())
    for cohort in ("solid","buss"):
        bundles=[]
        for m in manifest["specimens"]:
            key=m["scenario_id"]
            if cohort not in key:continue
            with gzip.open(root/"model_truth"/f"SYNTHETIC_{key}.csv.gz","rt",encoding="utf-8") as fh:
                raw=[r for r in csv.DictReader(fh) if r["phase"]!="modeled_retraction"]
            peak=max(range(len(raw)),key=lambda i:float(raw[i]["trueTotal"]))
            sel=sorted(set(range(0,len(raw),10))|{peak,len(raw)-1})
            q=[raw[i] for i in sel]
            s=io.StringIO();w=csv.writer(s);w.writerow(["time_s","force_N","midspan_mm","crosshead_mm"])
            w.writerows([[r[k] for k in ("time_s","trueTotal","trueSpecimenDeflection","driveDisplacement")] for r in q])
            md=copy.deepcopy(golden)
            md.update(campaign_id="SYN-V41-"+cohort,raw_run_id="SYN-"+key,specimen_id="SYN-"+key,
                      print_run_id="SYN-V41-"+key,configuration_id="SYN-"+key,
                      orientation=m["orientation"],width_mm=m["width_mm"],depth_mm=m["height_mm"],
                      span_mm=m["span_mm"],rate_mm_min=m["rate_mm_min"],specimen_record_id="V41-model-truth-"+key)
            md["machine"].update(displacement_reference="synthetic model truth, not a sensor measurement",sample_rate_hz=20)
            md.pop("peak_event",None)
            md["window"].update(contact_row=2,origin_row=2,loading_start_row=2,loading_end_row=len(q)+1,max_gap_s=.051,displacement_tolerance_mm=.02)
            bundles.append(create_bundle(s.getvalue().encode(),json.dumps(md).encode(),root/"bundles"))
            print("native bundle",key,flush=True)
        write_campaign(bundles,root/("campaign_"+cohort))
    print("APP EXPORT COMPLETE",flush=True)
if __name__=="__main__":main()
