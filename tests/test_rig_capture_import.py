"""Synthetic protocol-v2 fixtures exercise the evidence path, not physical measurements."""

import base64
import csv
import hashlib
import io
import json
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest
from test_run_system import _FakeStageExecutor

from fdm_strength.exp_reduction_stage import main
from fdm_strength.rig_capture_import import (
    BOOL_KEYS,
    RIG_CAPTURE_MEDIA_TYPE,
    RIG_CAPTURE_NAME,
    UINT_KEYS,
)
from fdm_strength.runner_service import RunInputFile, RunService, RunSubmission, StageExecution
from fdm_strength.stage_contract import StageContract
from fdm_strength.workbench import check_flexure_upload

REPO = Path(__file__).resolve().parents[1]


def fixture(skews=(5, 40, 5), *, missed=False, forged=None, exclude=False):
    settings = json.loads((REPO / "examples/flexure/golden.json").read_bytes())
    original = {
        "schema_version": 2,
        "experimental_status": "draft_raw_capture",
        "status": "completed",
        "frames": len(skews),
        "frames_committed": len(skews),
        "stored_indices_contiguous": True,
        "aligned_force_trend_csv": "not measurement evidence",
        "context": {
            "id": "test-rig-simulation",
            "deviceId": "0123456789abcdef01234567",
            "pairSkewMs": 25,
            "zero": {"left": 0, "right": 0},
            "profile": {
                "calibrations": {
                    "left": {"countsPerKg": 100},
                    "right": {"countsPerKg": -100},
                }
            },
        },
    }
    context = original["context"]
    out = io.StringIO(newline="")
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    writer.writerow(["time_s", "device_time_ms", "sequence", "force_total_n_estimate", "raw_json"])
    lines = []
    for i, skew in enumerate(skews):
        seq = 10 + i + int(missed and i > 0)
        device_time = 500 + i * 50
        frame = {
            **dict.fromkeys(BOOL_KEYS, False),
            **dict.fromkeys(UINT_KEYS, 0),
            "type": "sample",
            "seq": seq,
            "t_ms": device_time,
            "left_valid": True,
            "right_valid": True,
            "left_new": True,
            "left_raw": i * 100,
            "right_raw": -i * 200,
            "right_age_ms": skew,
            "encoder_raw": 0,
            "encoder_status": -1,
            "encoder_delta_counts": 0,
        }
        line = json.dumps(frame)
        lines.append(line)
        force = 3 * i * 9.80665 if skew <= 25 else None
        writer.writerow(
            [i * 0.05, device_time, seq, forged if i == 1 and forged is not None else force, line]
        )
    raw = "\n".join(lines) + "\n"
    raw_hash = hashlib.sha256(raw.encode()).hexdigest()
    original.update(raw_jsonl=raw, raw_jsonl_sha256=raw_hash, csv=out.getvalue())
    raw_bundle = ("  " + json.dumps(original, indent=2) + "\n").encode()
    original_hash = hashlib.sha256(raw_bundle).hexdigest()
    source = out.getvalue().encode()
    settings.update(
        source_record_id=context["id"],
        source_location=f"rig-capture SHA-256 {original_hash}; raw JSONL SHA-256 {raw_hash}",
        evidence_type="raw_measurement",
        peak_event=None,
    )
    settings["csv"].update(
        force_column="force_total_n_estimate", direct_column=None, crosshead_column=None
    )
    settings["window"].update(loading_end_row=len(skews) + 1)
    settings["machine"].update(
        instrument_id=context["deviceId"],
        displacement_method="force_only",
        displacement_reference="Force only; shaft travel is not specimen deflection",
    )
    if exclude:
        settings["exclusion_reason"] = "incomplete_rig_capture"

    def supplied(name, media_type, data):
        return RunInputFile(
            filename=name,
            media_type=media_type,
            sha256=hashlib.sha256(data).hexdigest(),
            content_base64=base64.b64encode(data).decode(),
        )

    request = RunSubmission(
        operation="flexural",
        parameters=settings,
        input_file=supplied("strict.csv", "text/csv", source),
        rig_capture=supplied("original.json", RIG_CAPTURE_MEDIA_TYPE, raw_bundle),
    )
    return request, raw_bundle, source


def test_preflight_seals_force_only_and_rejects_twice_forged_total():
    request, _, _ = fixture()
    preview = check_flexure_upload(request.model_dump_json().encode())
    assert preview["displacement_reason"] == "force_only"
    assert preview["preview"][1]["force_n"] is None
    changed = request.model_copy(update={"rig_capture": None})
    with pytest.raises(ValueError, match="requires the original"):
        check_flexure_upload(changed.model_dump_json().encode())
    fake, _, _ = fixture(forged=123.0)
    with pytest.raises(ValueError, match="must have a blank total"):
        check_flexure_upload(fake.model_dump_json().encode())


def test_preflight_rejects_40ms_only_even_with_alignment_and_no_pair_window():
    request, _, _ = fixture((40, 40, 40))
    with pytest.raises(ValueError, match="two strict force pairs"):
        check_flexure_upload(request.model_dump_json().encode())
    request, _, _ = fixture()
    request.parameters["window"]["loading_end_row"] = 3
    with pytest.raises(ValueError, match="two strict force pairs"):
        check_flexure_upload(request.model_dump_json().encode())


def test_incomplete_capture_cannot_be_submitted_without_exclusion():
    request, _, _ = fixture(missed=True)
    with pytest.raises(ValueError, match="must be explicitly excluded"):
        check_flexure_upload(request.model_dump_json().encode())
    request, _, _ = fixture(missed=True, exclude=True)
    check_flexure_upload(request.model_dump_json().encode())


@pytest.mark.parametrize("incomplete", [False, True])
def test_original_immutable_through_queued_reducer_and_replay(tmp_path, incomplete):
    class Stage(_FakeStageExecutor):
        def inspect_image(self, image_reference=None):
            return replace(
                super().inspect_image(image_reference),
                dependency_lock_sha256=hashlib.sha256((REPO / "uv.lock").read_bytes()).hexdigest(),
            )

        def execute(self, contract_bytes, inputs, image_digest, definition):
            contract = StageContract.model_validate_json(contract_bytes)
            work = tmp_path / contract.run_id
            (work / "in").mkdir(parents=True)
            (work / "out").mkdir()
            (work / "run.json").write_bytes(contract_bytes)
            for item in contract.inputs:
                (work / "in" / item.name).write_bytes(inputs[item.sha256])
            assert (work / "in" / RIG_CAPTURE_NAME).read_bytes() == original
            assert (work / "in" / "source.csv").read_bytes() == source
            now = datetime.now(timezone.utc)
            assert main(work, REPO / "uv.lock") == 0
            return StageExecution(
                success=True,
                outputs={
                    name: (work / "out" / name).read_bytes() for name in definition.expected_outputs
                },
                stdout=b"",
                stderr=b"",
                started_at=now,
                completed_at=datetime.now(timezone.utc),
                error=None,
            )

    request, original, source = fixture(missed=incomplete, exclude=incomplete)
    service = RunService(tmp_path / "store", executor=Stage())

    def wait(job_id):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            job, run, result = service.read_job_payload(job_id)
            if job.status in ("succeeded", "failed"):
                assert job.status == "succeeded", job.error
                return run, result
            time.sleep(0.01)
        pytest.fail("Rig capture job did not finish in time.")

    run, result = wait(service.enqueue(request).id)
    assert run.status == "succeeded", run.error
    assert result["trace"][1]["force_n"] is None
    assert all(point["deflection_mm"] is None for point in result["trace"])
    if incomplete:
        assert result["metrics"]["peak_force_n"]["reason"] == "incomplete_rig_capture"
    else:
        assert result["metrics"]["peak_force_n"]["value"] == pytest.approx(58.8399)
        assert result["metrics"]["flexural_strength_mpa"]["value"] is None
    assert service.read_artifact(run.input_artifacts[1].sha256) == original
    replayed, replayed_result = wait(service.enqueue_replay(run.id).id)
    assert replayed.status == "succeeded", replayed.error
    assert replayed.input_artifacts == run.input_artifacts
    assert replayed_result == result
