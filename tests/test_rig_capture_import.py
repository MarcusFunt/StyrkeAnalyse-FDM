"""Synthetic protocol-v2 fixtures exercise the evidence path, not physical measurements."""

import base64
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import time
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

import pytest
from test_run_system import _FakeStageExecutor

from fdm_strength.exp_reduction_stage import main
from fdm_strength.flexure import reduce_flexure
from fdm_strength.flexure_campaign import summarize_flexure
from fdm_strength.rig_capture_import import (
    BOOL_KEYS,
    COMPACT_COLUMNS,
    LOSS_COUNTERS,
    RIG_CAPTURE_MEDIA_TYPE,
    RIG_CAPTURE_NAME,
    UINT_KEYS,
    is_standalone_rig_trace,
)
from fdm_strength.runner import create_runner_server
from fdm_strength.runner_service import RunInputFile, RunService, RunSubmission, StageExecution
from fdm_strength.stage_contract import StageContract
from fdm_strength.web import create_gui_server
from fdm_strength.workbench import check_flexure_upload

REPO = Path(__file__).resolve().parents[1]


def fixture(
    skews=(5, 40, 5),
    *,
    missed=False,
    forged=None,
    exclude=False,
    version=2,
    counts=None,
    times=None,
    frames=None,
    sequence_start=10,
    source_indices=None,
):
    if frames is not None:
        skews = tuple(0 for _ in frames)
    settings = json.loads((REPO / "examples/flexure/golden.json").read_bytes())
    original = {
        "schema_version": version,
        **(dict.fromkeys(LOSS_COUNTERS, 0) if counts is None else counts),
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
            "firmware": "host-fixture",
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
    writer.writerow(
        COMPACT_COLUMNS
        if version == 3
        else ["time_s", "device_time_ms", "sequence", "force_total_n_estimate", "raw_json"]
    )
    elapsed = 0
    last_t = None
    lines = []
    for i, skew in enumerate(skews):
        seq = (sequence_start + i + int(missed and i > 0)) & 0xFFFFFFFF
        device_time = times[i] if times is not None else (500 + i * 50)
        frame = {
            **dict.fromkeys(BOOL_KEYS, False),
            **dict.fromkeys(UINT_KEYS, 0),
            "type": "sample",
            "seq": seq,
            "t_ms": device_time,
            "left_valid": True,
            "right_valid": True,
            "left_new": True,
            "left_raw": (i % 1000) * 100,
            "right_raw": -(i % 1000) * 200,
            "left_t_ms": device_time,
            "right_t_ms": (device_time - skew) & 0xFFFFFFFF,
            "left_index": i + 1,
            "right_index": i + 1,
            "lower_endstop_open": False,
            "lower_endstop_stable": True,
            "lower_endstop_edges": 0,
            "right_age_ms": skew,
            "encoder_raw": 0,
            "encoder_status": -1,
            "encoder_delta_counts": 0,
        }
        native_line = frames[i] if frames is not None else json.dumps(frame, separators=(",", ":"))
        frame = json.loads(native_line)
        lines.append(native_line)
        device_time = frame["t_ms"]
        if last_t is not None:
            elapsed += (device_time - last_t) & 0xFFFFFFFF
        last_t = device_time
        force = None
        if (
            abs(frame["left_age_ms"] - frame["right_age_ms"]) <= 25
            and max(frame["left_age_ms"], frame["right_age_ms"]) <= 350
            and frame["left_valid"]
            and frame["right_valid"]
            and (frame["left_new"] or frame["right_new"])
        ):
            force = (frame["left_raw"] - frame["right_raw"]) / 100 * 9.80665
        value = forged if i == 1 and forged is not None else force
        index = source_indices[i] if source_indices is not None else i
        prefix = [elapsed / 1000, device_time, frame["seq"]]
        writer.writerow([*prefix, index, value] if version == 3 else [*prefix, value, native_line])
    raw = "\n".join(lines) + "\n"
    raw_hash = hashlib.sha256(raw.encode()).hexdigest()
    original.update(raw_jsonl=raw, raw_jsonl_sha256=raw_hash)
    if version == 2:
        original["csv"] = out.getvalue()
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
    with pytest.raises(ValueError, match="original.*rig capture JSON"):
        check_flexure_upload(changed.model_dump_json().encode())
    fake, _, _ = fixture(forged=123.0)
    with pytest.raises(ValueError, match="must have a blank total"):
        check_flexure_upload(fake.model_dump_json().encode())


def test_unverified_rig_peak_remains_descriptive_and_cannot_enter_comparisons():
    request, _, source = fixture((5, 5, 5), version=3)
    request.parameters["machine"]["sampling_evidence_id"] = "reference-alone-is-not-validation"
    check_flexure_upload(request.model_dump_json().encode())
    result = reduce_flexure(source, request.parameters, verified_rig_capture=True)
    peak = result["metrics"]["peak_force_n"]
    assert peak["value"] == pytest.approx(58.8399)
    assert peak["reason"] == "peak_capture_unverified"
    report = summarize_flexure([result])
    group = next(row for row in report["groups"] if row["metric"] == "peak_force_n")
    assert group["n_valid"] == 0 and group["mean"] is None
    # Older saved results may contain an unqualified value with no reason.
    peak["reason"] = None
    old_report = summarize_flexure([result])
    old_row = next(row for row in old_report["specimen_metrics"] if row["metric"] == "peak_force_n")
    assert old_row["reason"] == "peak_capture_unverified" and not old_row["eligible"]


def test_rig_peak_validation_is_explicitly_attested_not_a_reference_alone():
    request, _, source = fixture((5, 5, 5), version=3)
    machine = request.parameters["machine"]
    machine.update(
        sampling_evidence_id="synthetic-test-report",
        peak_validation_sha256="b" * 64,
        peak_validation_reference_instrument="synthetic-reference",
        peak_validation_scope="synthetic-only fixture",
        peak_validation_reviewer="synthetic-reviewer",
        peak_validation_trials=3,
        peak_validation_limit_n=1.0,
        peak_validation_max_error_n=1.1,
    )
    failed = reduce_flexure(source, request.parameters, verified_rig_capture=True)
    assert failed["metrics"]["peak_force_n"]["reason"] == "peak_capture_unverified"
    machine["peak_validation_max_error_n"] = 0.9
    accepted = reduce_flexure(source, request.parameters, verified_rig_capture=True)
    assert accepted["metrics"]["peak_force_n"]["reason"] is None
    assert "peak_capture_validation_attested" in accepted["quality_flags"]
    row = next(
        row
        for row in summarize_flexure([accepted])["specimen_metrics"]
        if row["metric"] == "peak_force_n"
    )
    assert row["eligible"] and row["value"] == pytest.approx(58.8399)


@pytest.mark.parametrize("version", [2, 3])
@pytest.mark.parametrize("missed,times", [(True, None), (False, (500, 500, 550))])
def test_standalone_rig_csv_requires_original_bundle_in_preflight_and_runner(
    tmp_path, version, missed, times
):
    request, _, _ = fixture((5, 5, 5), version=version, missed=missed, exclude=missed, times=times)
    settings = dict(request.parameters)
    settings.update(source_location="ordinary-upload.csv", exclusion_reason=None)
    standalone = request.model_copy(update={"parameters": settings, "rig_capture": None})
    with pytest.raises(ValueError, match="original.*rig capture JSON"):
        check_flexure_upload(standalone.model_dump_json().encode())
    with pytest.raises(ValueError, match="original.*rig capture JSON"):
        RunService(tmp_path / "store", executor=_FakeStageExecutor()).submit(standalone)
    assert check_flexure_upload(request.model_dump_json().encode())["sample_count"] == 3


def test_standalone_detection_uses_declared_csv_format_without_blocking_ordinary_input():
    settings = {"encoding": "utf-8-sig", "header_line": 2, "delimiter": ";"}
    header = ";".join(COMPACT_COLUMNS)
    assert is_standalone_rig_trace(f"\ufeffnotes\n{header}\n".encode(), settings)
    assert not is_standalone_rig_trace(b"notes\ntime_s;force_n\n0;1\n", settings)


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


@pytest.fixture(scope="module")
def same_tick_native(tmp_path_factory):
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ is needed to exercise real firmware sample emission")
    folder = tmp_path_factory.mktemp("same-tick-host")
    executable = folder / ("same-tick-host.exe" if os.name == "nt" else "same-tick-host")
    firmware = REPO / "firmware/blackpill_f401cc/tests"
    subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-I",
            str(firmware),
            str(firmware / "host_rig.cpp"),
            "-o",
            str(executable),
        ],
        check=True,
    )
    stream = subprocess.run(
        [str(executable), "interactive"],
        input=("open\nplant 10 10 300 250 0 0 0\n" + "advance 90\n" * 15),
        text=True,
        capture_output=True,
        check=True,
    ).stdout.splitlines()
    frames = [
        line for line in stream if line.startswith("{") and json.loads(line).get("type") == "sample"
    ]
    assert any(json.loads(b)["t_ms"] == json.loads(a)["t_ms"] for a, b in zip(frames, frames[1:]))
    return frames


@contextmanager
def local_server(server):
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


def http_preflight(service, submission, tmp_path, monkeypatch):
    body = submission.model_dump_json().encode()
    with local_server(create_runner_server("127.0.0.1", 0, service=service)) as runner:
        monkeypatch.setenv("FDM_RUNNER_URL", runner)
        gui = create_gui_server("127.0.0.1", 0, static_dir=tmp_path, data_dir=tmp_path)
        with local_server(gui) as origin:
            request = Request(
                origin + "/api/flexure/preflight",
                data=body,
                headers={"Content-Type": "application/json"},
            )
            with urlopen(request, timeout=30) as reply:
                return json.load(reply)


@pytest.mark.parametrize("scenario", ["legacy", "loss", "same-tick", "long"])
def test_original_immutable_through_queued_reducer_and_replay(
    tmp_path, scenario, request, monkeypatch
):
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

    incomplete = scenario == "loss"
    if scenario == "same-tick":
        submission, original, source = fixture(
            version=3, frames=request.getfixturevalue("same_tick_native")
        )
    elif scenario == "long":
        submission, original, source = fixture((5,) * 50_000, version=3)
        assert 20 * 1024**2 < len(original) < 40 * 1024**2
        assert len(source) < 6 * 1024**2
        assert len(submission.model_dump_json().encode()) <= 64 * 1024**2
    else:
        submission, original, source = fixture(missed=incomplete, exclude=incomplete)
    executor = None if os.getenv("FDM_TEST_RIG_DOCKER") == "1" else Stage()
    service = RunService(tmp_path / "store", executor=executor)
    preflight = (
        http_preflight(service, submission, tmp_path, monkeypatch)
        if scenario in ("long", "same-tick")
        else check_flexure_upload(submission.model_dump_json().encode())
    )

    def wait(job_id):
        deadline = time.monotonic() + 75
        while time.monotonic() < deadline:
            job, run, result = service.read_job_payload(job_id)
            if job.status in ("succeeded", "failed"):
                assert job.status == "succeeded", job.error
                return run, result
            time.sleep(0.01)
        pytest.fail("Rig capture job did not finish in time.")

    run, result = wait(service.enqueue(submission).id)
    assert run.status == "succeeded", run.error
    if scenario in ("legacy", "loss"):
        assert result["trace"][1]["force_n"] is None
    if scenario == "same-tick":
        times = [point["time_s"] for point in result["trace"]]
        assert len(times) == preflight["sample_count"] and any(
            a == b for a, b in zip(times, times[1:])
        )
    assert all(point["deflection_mm"] is None for point in result["trace"])
    if incomplete:
        assert result["metrics"]["peak_force_n"]["reason"] == "incomplete_rig_capture"
    else:
        if scenario == "long":
            assert len(result["trace"]) == 50_000
            assert result["metrics"]["peak_force_n"]["value"] == pytest.approx(2997 * 9.80665)
            assert result["metrics"]["peak_force_n"]["rows"] == [1001]
        elif scenario == "legacy":
            assert result["metrics"]["peak_force_n"]["value"] == pytest.approx(58.8399)
        assert result["metrics"]["flexural_strength_mpa"]["value"] is None
    assert service.read_artifact(run.input_artifacts[1].sha256) == original
    replayed, replayed_result = wait(service.enqueue_replay(run.id).id)
    assert replayed.status == "succeeded", replayed.error
    assert replayed.input_artifacts == run.input_artifacts
    assert replayed_result == result


@pytest.mark.parametrize("key", LOSS_COUNTERS)
def test_missing_counter_is_unknown_on_legacy_and_invalid_in_new_schema(key):
    counts = dict.fromkeys(LOSS_COUNTERS, 0)
    del counts[key]
    req, _, _ = fixture(counts=counts)
    with pytest.raises(ValueError, match="must be explicitly excluded"):
        check_flexure_upload(req.model_dump_json().encode())
    req, _, _ = fixture(counts=counts, exclude=True)
    check_flexure_upload(req.model_dump_json().encode())
    req, _, _ = fixture(counts=counts, version=3, exclude=True)
    with pytest.raises(ValueError, match=key):
        check_flexure_upload(req.model_dump_json().encode())


def test_rollover_ties_reset_and_wrong_source_index():
    req, _, source = fixture(
        version=3, times=(0xFFFFFFFF, 0xFFFFFFFF, 0), sequence_start=0xFFFFFFFE
    )
    preview = check_flexure_upload(req.model_dump_json().encode())["preview"]
    assert [row["time_s"] for row in preview] == [0, 0, 0.001]
    ordinary_source = source.replace(b"raw_frame_index", b"ordinary_row_index")
    generic = req.model_copy(
        update={
            "rig_capture": None,
            "parameters": {**req.parameters, "source_location": "ordinary native CSV"},
            "input_file": req.input_file.model_copy(
                update={
                    "sha256": hashlib.sha256(ordinary_source).hexdigest(),
                    "content_base64": base64.b64encode(ordinary_source).decode(),
                }
            ),
        }
    )
    with pytest.raises(ValueError, match="timestamps must increase"):
        check_flexure_upload(generic.model_dump_json().encode())
    backwards, _, _ = fixture(version=3, times=(100, 99, 101))
    with pytest.raises(ValueError, match="timing/reference is interrupted"):
        check_flexure_upload(backwards.model_dump_json().encode())
    wrong_index, _, _ = fixture(version=3, source_indices=(0, 2, 1))
    with pytest.raises(ValueError, match="acquisition order"):
        check_flexure_upload(wrong_index.model_dump_json().encode())


def test_reported_loss_and_device_counter_wrap_mark_capture_incomplete():
    counts = dict.fromkeys(LOSS_COUNTERS, 0)
    counts["storage_failures"] = 1
    req, _, _ = fixture((5, 5, 5), version=3, counts=counts)
    with pytest.raises(ValueError, match="must be explicitly excluded"):
        check_flexure_upload(req.model_dump_json().encode())
    _, base, _ = fixture((5, 5, 5), version=3)
    frames = [json.loads(line) for line in json.loads(base)["raw_jsonl"].splitlines()]
    frames[0]["tx_dropped"] = 0xFFFFFFFF
    frames[1]["tx_dropped"] = 0
    frames[2]["tx_dropped"] = 0
    native = [json.dumps(frame) for frame in frames]
    req, _, _ = fixture(version=3, frames=native)
    with pytest.raises(ValueError, match="must be explicitly excluded"):
        check_flexure_upload(req.model_dump_json().encode())
    req, _, _ = fixture(version=3, frames=native, exclude=True)
    check_flexure_upload(req.model_dump_json().encode())
