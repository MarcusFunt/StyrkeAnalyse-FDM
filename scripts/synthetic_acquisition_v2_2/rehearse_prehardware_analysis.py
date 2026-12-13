"""Run generated force-only captures through application preflight and reducer."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo/"src"))
from fdm_strength.runner_service import RunInputFile, RunSubmission
from fdm_strength.rig_capture_import import RIG_CAPTURE_MEDIA_TYPE
from fdm_strength.workbench import check_flexure_upload
from fdm_strength.flexure import reduce_flexure

def supplied(name, media, content):
    return RunInputFile(filename=name,media_type=media,sha256=hashlib.sha256(content).hexdigest(),
                        content_base64=base64.b64encode(content).decode())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory",type=Path)
    args=parser.parse_args()
    root=args.run_directory
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    results=[]
    for case in manifest["cases"]:
        folder=root/"captures"/case["case"]
        name=case["case"]
        original=(folder/f"{name}.json").read_bytes()
        source=(folder/f"{name}_strict_preview.csv").read_bytes()
        sidecar=json.loads((folder/f"{name}_suggested_import_metadata.json").read_text(encoding="utf-8"))
        settings=json.loads((repo/"examples/flexure/golden.json").read_text(encoding="utf-8"))
        settings.update({k:v for k,v in sidecar.items() if k not in ("csv","machine","window")})
        settings["orientation"]=case["orientation"]
        settings["peak_event"]=None
        settings["csv"].update(sidecar["csv"])
        settings["machine"].update(sidecar["machine"])
        settings["window"].update(sidecar["window"])
        request=RunSubmission(operation="flexural",parameters=settings,
            input_file=supplied("strict.csv","text/csv",source),
            rig_capture=supplied("capture.json",RIG_CAPTURE_MEDIA_TYPE,original))
        preview=check_flexure_upload(request.model_dump_json().encode())
        reduced=reduce_flexure(source,settings,verified_rig_capture=True)
        peak=reduced["metrics"]["peak_force_n"]
        results.append({"case":name,"preflight_displacement_reason":preview["displacement_reason"],
                        "reduced_peak_force":peak,
                        "modeled_truth_peak_N":case["truth_peak_N"],
                        "strict_pair_fraction":case["strict_pair_fraction"]})
        print(name, "peak", peak, flush=True)
    (root/"application_reduction_results.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print("PASS",len(results),"preflight and reducer rehearsals; browser not tested")

if __name__=="__main__":
    main()
