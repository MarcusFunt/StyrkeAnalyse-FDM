"""Tests for converting protocol capture data to user-readable sensor readings."""
import csv
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "synthetic_acquisition_v2_2"
sys.path.insert(0, str(SCRIPTS))
import generate_prehardware as pre


def test_readings_preserve_raw_signed_calibration_and_missing_pairs(tmp_path):
    samples = [
        {"type":"sample","seq":1,"t_ms":500,"left_new":True,"left_valid":True,
         "left_raw":210,"right_new":True,"right_valid":True,"right_raw":-390},
        {"type":"sample","seq":2,"t_ms":600,"left_new":True,"left_valid":False,
         "left_raw":250,"right_new":False,"right_valid":True,"right_raw":-390},
    ]
    bundle = {"context":{"zero":{"left":10,"right":10},
              "profile":{"calibrations":{"left":{"countsPerKg":100},
                                          "right":{"countsPerKg":-200}}}},
              "raw_jsonl":"\n".join(json.dumps(s) for s in samples)}
    preview=tmp_path/"preview.csv"
    preview.write_text("sequence,force_total_n_estimate\n1,39.2266\n",encoding="utf-8")
    output=tmp_path/"readings.csv"
    pre.export_readings(bundle,preview,output)
    with output.open(newline="",encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    assert rows[0]["left_raw_counts"] == "210"
    assert float(rows[0]["left_force_N"]) == pytest.approx(19.6133)
    assert float(rows[0]["right_force_N"]) == pytest.approx(19.6133)
    assert float(rows[0]["strict_paired_force_N"]) == pytest.approx(39.2266)
    assert rows[1]["left_force_N"] == ""
    assert rows[1]["strict_paired_force_N"] == ""
    assert rows[1]["right_new"] == "False"


def test_rejects_unrecognized_source_library(tmp_path):
    p=tmp_path/"library.json"
    p.write_text(json.dumps({"data_origin":"UNKNOWN","source_doi":"invented"}),encoding="utf-8")
    with pytest.raises(ValueError,match="Unexpected published"):
        pre.read_shapes(p)
