import base64
import hashlib
import json
import socket
import time
from datetime import datetime, timezone
from threading import Event, Thread
from urllib.request import Request, urlopen

import pytest
from pydantic import ValidationError

import fdm_strength.run_jobs as run_jobs_module
from fdm_strength.run_jobs import JobStore, RunJob
from fdm_strength.run_models import ArtifactReference, Run, StageRecord
from fdm_strength.run_store import ArtifactStore, RunStore
from fdm_strength.runner import create_runner_server
from fdm_strength.runner_service import (
    RunService,
    RunSubmission,
    StageExecution,
    StageImage,
    _send_archive_to_work,
    _validate_formal_image,
)
from fdm_strength.stage_contract import StageContract, load_stage_contract


def test_artifacts_are_content_addressed_and_byte_preserving(tmp_path):
    store = ArtifactStore(tmp_path)
    original = b"force_N,travel_mm\r\n0,0\r\n"

    first = store.put_bytes(original, media_type="text/csv")
    second = store.put_bytes(original, media_type="text/csv")

    assert first == second
    assert first.sha256 == "cee8d050ec3a14c4ef49f0c2a4acf3b07003209128aaa0e166bfeb3ed00ab676"
    assert first.size_bytes == len(original)
    assert store.get_bytes(first.sha256) == original


def test_artifact_store_rejects_tampered_content(tmp_path):
    store = ArtifactStore(tmp_path)
    reference = store.put_bytes(b"original", media_type="text/plain")
    artifact_path = store.path_for(reference.sha256)
    artifact_path.write_bytes(b"changed")

    with pytest.raises(ValueError, match="digest mismatch"):
        store.get_bytes(reference.sha256)


def test_artifact_reference_and_run_records_are_strict_and_immutable():
    with pytest.raises(ValidationError):
        ArtifactReference(sha256="nope", size_bytes=1, media_type="text/plain")

    run = _sample_run()
    with pytest.raises(ValidationError):
        run.status = "failed"
    with pytest.raises(ValidationError):
        Run.model_validate({**run.model_dump(mode="json"), "mutable_extra": True})


def test_run_store_creates_immutable_records(tmp_path):
    store = RunStore(tmp_path)
    run = _sample_run()
    store.create(run)

    assert store.get(run.id) == run
    with pytest.raises(FileExistsError, match="immutable"):
        store.create(run)
    assert json.loads(store.path_for(run.id).read_text()) == run.model_dump(mode="json")


def test_run_store_rejects_malformed_or_misfiled_run(tmp_path):
    store = RunStore(tmp_path)
    malformed_id = "8e02d8f8-b1ab-4abc-9fe5-2f65173b6704"
    store.path_for(malformed_id).parent.mkdir(parents=True)
    store.path_for(malformed_id).write_text("{bad json")

    with pytest.raises(ValueError, match="invalid run record"):
        store.get(malformed_id)


def test_stage_contract_checks_input_digest_size_and_confines_names(tmp_path):
    source = b"force_N,travel_mm\n0,0\n"
    (tmp_path / "in").mkdir()
    (tmp_path / "out").mkdir()
    (tmp_path / "in" / "source.csv").write_bytes(source)
    manifest = {
        "schema_version": 1,
        "run_id": "8e02d8f8-b1ab-4abc-9fe5-2f65173b6704",
        "stage_id": "experimental-reduction",
        "operation": "tensile",
        "inputs": [
            {
                "name": "source.csv",
                "sha256": hashlib.sha256(source).hexdigest(),
                "size_bytes": len(source),
                "media_type": "text/csv",
            }
        ],
        "parameters": {"force_column": "force_N"},
        "expected_outputs": ["result.json"],
    }
    (tmp_path / "run.json").write_text(json.dumps(manifest))

    contract = load_stage_contract(tmp_path)
    assert contract.inputs[0].name == "source.csv"

    manifest["inputs"][0]["name"] = "../source.csv"
    (tmp_path / "run.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="safe filename"):
        load_stage_contract(tmp_path)


def test_stage_contract_fails_closed_on_modified_input(tmp_path):
    source = b"expected"
    (tmp_path / "in").mkdir()
    (tmp_path / "out").mkdir()
    (tmp_path / "in" / "source.csv").write_bytes(b"modified")
    manifest = {
        "schema_version": 1,
        "run_id": "8e02d8f8-b1ab-4abc-9fe5-2f65173b6704",
        "stage_id": "experimental-reduction",
        "operation": "tensile",
        "inputs": [
            {
                "name": "source.csv",
                "sha256": hashlib.sha256(source).hexdigest(),
                "size_bytes": len(source),
                "media_type": "text/csv",
            }
        ],
        "parameters": {},
        "expected_outputs": ["result.json"],
    }
    (tmp_path / "run.json").write_text(json.dumps(manifest))

    with pytest.raises(ValueError, match="digest mismatch"):
        load_stage_contract(tmp_path)


def test_archive_transfer_supports_file_like_docker_sockets():
    class FileLikeSocket:
        def __init__(self):
            self.received = bytearray()
            self.closed = False

        def write(self, content):
            chunk = bytes(content[:3])
            self.received.extend(chunk)
            return len(chunk)

        def close(self):
            self.closed = True

    class FakeDockerAPI:
        def __init__(self, stream):
            self.stream = stream

        def exec_create(self, *_args, **_kwargs):
            return {"Id": "transfer-exec"}

        def exec_start(self, *_args, **_kwargs):
            return self.stream

        def exec_inspect(self, _exec_id):
            return {"ExitCode": 0, "Running": False}

    class FakeContainer:
        id = "stage-container"

    payload = b"contract and source archive"
    stream = FileLikeSocket()
    client = type("FakeDockerClient", (), {"api": FakeDockerAPI(stream)})()

    _send_archive_to_work(client, FakeContainer(), payload, timeout_seconds=1)

    assert bytes(stream.received) == payload
    assert stream.closed


def test_archive_transfer_uses_writable_socket_inside_read_only_socketio():
    sender, receiver = socket.socketpair()
    stream = socket.SocketIO(sender, "r")

    class FakeDockerAPI:
        def exec_create(self, *_args, **_kwargs):
            return {"Id": "transfer-exec"}

        def exec_start(self, *_args, **_kwargs):
            return stream

        def exec_inspect(self, _exec_id):
            return {"ExitCode": 0, "Running": False}

    class FakeContainer:
        id = "stage-container"

    payload = b"contract and source archive"
    client = type("FakeDockerClient", (), {"api": FakeDockerAPI()})()

    try:
        _send_archive_to_work(client, FakeContainer(), payload, timeout_seconds=1)
        assert receiver.recv(len(payload)) == payload
        assert receiver.recv(1) == b""
    finally:
        receiver.close()


def test_runner_creates_a_run_and_replay_uses_saved_artifacts_and_image(tmp_path):
    executor = _FakeStageExecutor()
    service = RunService(tmp_path, executor=executor)
    source = b"force_N,travel_mm\n0,0\n"
    submission = RunSubmission(
        operation="tensile",
        input_file={
            "filename": "raw.csv",
            "media_type": "text/csv",
            "sha256": hashlib.sha256(source).hexdigest(),
            "content_base64": base64.b64encode(source).decode("ascii"),
        },
        parameters={"force_column": "force_N"},
        upstream_run_ids=(),
    )

    original, original_result = service.submit(submission)
    replay, replay_result = service.replay(original.id)

    assert original.status == "succeeded"
    assert service.artifacts.get_bytes(original.input_artifacts[0].sha256) == source
    assert original.stages[0].image_digest == "sha256:" + "b" * 64
    assert replay.id != original.id
    assert replay.stages[0].image_digest == original.stages[0].image_digest
    assert original_result == replay_result
    assert executor.seen_source_bytes == [source, source]
    assert executor.seen_contracts[0].expected_outputs == ("result.json", "provenance.json")
    assert len(original.stages[0].output_artifacts) == 2
    stage_provenance = json.loads(
        service.artifacts.get_bytes(original.stages[0].output_artifacts[1].sha256)
    )
    assert stage_provenance["run_id"] == original.id
    assert stage_provenance["inputs"][0]["sha256"] == original.input_artifacts[0].sha256


def test_isotropic_fem_runs_as_a_persistent_job_and_replays_saved_request(tmp_path):
    executor = _FakeStageExecutor()
    service = RunService(tmp_path, executor=executor)

    queued = service.enqueue(_fem_submission())
    completed = _wait_for_service_job(service, queued.id)
    run = service.read_run(completed.run_id)
    contract_value = StageContract.model_validate_json(
        service.read_artifact(run.spec_artifact.sha256)
    )

    assert run.status == "succeeded"
    assert contract_value.operation == "fdm-l2-isotropic"
    assert contract_value.inputs[0].name == "request.json"
    assert contract_value.parameters == {}
    assert contract_value.solver_name == "DOLFINx"
    assert contract_value.mesh_sha256 is None
    assert contract_value.mesh_parameters == {
        "max_cell_size_mm": 2.5,
        "element_order": 2,
        "optimize": True,
    }
    assert len(run.stages[0].output_artifacts) == 6
    assert {item.media_type for item in run.stages[0].output_artifacts} == {
        "application/vnd.styrkeanalyse.fem-result+json",
        "application/vnd.gmsh.msh",
        "application/vnd.xdmf+xml",
        "application/x-hdf5",
        "application/vnd.styrkeanalyse.fem-field-preview+json",
        "application/vnd.styrkeanalyse.stage-provenance+json",
    }
    provenance_reference = next(
        item
        for item in run.stages[0].output_artifacts
        if item.media_type == "application/vnd.styrkeanalyse.stage-provenance+json"
    )
    fem_provenance = json.loads(service.read_artifact(provenance_reference.sha256))
    mesh_reference = next(
        item
        for item in run.stages[0].output_artifacts
        if item.media_type == "application/vnd.gmsh.msh"
    )
    assert fem_provenance["mesh_sha256"] == mesh_reference.sha256
    from fdm_strength.cli import _validate_manifest_against_run
    from fdm_strength.provenance import StageProvenance

    _validate_manifest_against_run(
        run.id,
        run.stages[0],
        contract_value,
        StageProvenance.model_validate_json(service.read_artifact(provenance_reference.sha256)),
    )

    replay_queued = service.enqueue_replay(run.id)
    replay_job = _wait_for_service_job(service, replay_queued.id)
    replay = service.read_run(replay_job.run_id)
    assert replay.status == "succeeded"
    assert replay.id != run.id
    assert executor.seen_source_bytes == [
        service.read_artifact(run.input_artifacts[0].sha256),
        service.read_artifact(run.input_artifacts[0].sha256),
    ]


def test_replay_of_pre_preview_fem_run_uses_saved_output_contract(tmp_path, monkeypatch):
    from dataclasses import replace

    import fdm_strength.runner_service as runner_service_module
    from fdm_strength.stage_registry import stage_for_operation

    current_lookup = runner_service_module.stage_for_operation
    current_definition = stage_for_operation("fdm-l2-isotropic")
    legacy_outputs = tuple(
        name for name in current_definition.expected_outputs if name != "field-preview.json"
    )
    executor = _FakeStageExecutor()
    service = RunService(tmp_path, executor=executor)

    monkeypatch.setattr(
        runner_service_module,
        "stage_for_operation",
        lambda operation: replace(current_lookup(operation), expected_outputs=legacy_outputs),
    )
    original, _ = service.submit(_fem_submission())
    assert original.status == "succeeded"
    assert "field-preview.json" not in executor.seen_contracts[0].expected_outputs

    monkeypatch.undo()
    replay, _ = service.replay(original.id)

    assert replay.status == "succeeded"
    assert executor.seen_contracts[1].expected_outputs == legacy_outputs


def test_isotropic_fem_rejects_noncanonical_request_and_generic_parameters(tmp_path):
    service = RunService(tmp_path, executor=_FakeStageExecutor())
    request_submission = _fem_submission()
    input_data = request_submission.input_file.model_dump()
    original_bytes = base64.b64decode(input_data["content_base64"])
    noncanonical = original_bytes + b" "
    input_data["sha256"] = hashlib.sha256(noncanonical).hexdigest()
    input_data["content_base64"] = base64.b64encode(noncanonical).decode("ascii")

    with pytest.raises(ValueError, match="canonical JSON"):
        service.submit(
            RunSubmission(
                operation="fdm-l2-isotropic",
                input_file=input_data,
                parameters={},
                upstream_run_ids=(),
            )
        )
    with pytest.raises(ValueError, match="sealed in request.json"):
        service.submit(
            request_submission.model_copy(update={"parameters": {"youngs_modulus": 2000}})
        )


def test_runner_rejects_uploaded_content_that_does_not_match_provenance(tmp_path):
    service = RunService(tmp_path, executor=_FakeStageExecutor())
    source = b"not the claimed input"
    submission = RunSubmission(
        operation="tensile",
        input_file={
            "filename": "raw.csv",
            "media_type": "text/csv",
            "sha256": "0" * 64,
            "content_base64": base64.b64encode(source).decode("ascii"),
        },
        parameters={},
        upstream_run_ids=(),
    )

    with pytest.raises(ValueError, match="uploaded file SHA-256 does not match"):
        service.submit(submission)


def test_runner_rejects_malformed_campaign_before_starting_a_stage(tmp_path):
    executor = _FakeStageExecutor()
    service = RunService(tmp_path, executor=executor)
    source = json.dumps(
        {"format": "styrkeanalyse-fdm-study", "version": 3, "specimens": []}
    ).encode()
    submission = RunSubmission(
        operation="campaign",
        input_file={
            "filename": "study.fdmstudy.json",
            "media_type": "application/json",
            "sha256": hashlib.sha256(source).hexdigest(),
            "content_base64": base64.b64encode(source).decode("ascii"),
        },
        parameters={},
        upstream_run_ids=(),
    )

    with pytest.raises(ValueError, match="invalid campaign workspace"):
        service.submit(submission)
    assert executor.seen_source_bytes == []


def test_runner_http_api_submits_reads_and_replays_an_immutable_run(tmp_path):
    service = RunService(tmp_path, executor=_FakeStageExecutor())
    server = create_runner_server("127.0.0.1", 0, service=service)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    source = b"force_N,travel_mm\n0,0\n"
    try:
        payload = {
            "operation": "tensile",
            "input_file": {
                "filename": "input.csv",
                "media_type": "text/csv",
                "sha256": hashlib.sha256(source).hexdigest(),
                "content_base64": base64.b64encode(source).decode("ascii"),
            },
            "parameters": {"force_column": "force_N"},
        }
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/runs",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            assert response.status == 202
            queued = json.load(response)
        created = _wait_for_job(
            f"http://127.0.0.1:{server.server_port}",
            queued["job"]["id"],
        )
        run_id = created["run"]["id"]
        digest = created["run"]["input_artifacts"][0]["sha256"]

        with urlopen(f"http://127.0.0.1:{server.server_port}/api/runs/{run_id}") as response:
            stored = json.load(response)
        with urlopen(f"http://127.0.0.1:{server.server_port}/api/artifacts/{digest}") as response:
            restored_source = response.read()

        replay = Request(
            f"http://127.0.0.1:{server.server_port}/api/runs/{run_id}/replay",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(replay) as response:
            assert response.status == 202
            replay_job = json.load(response)
        replayed = _wait_for_job(
            f"http://127.0.0.1:{server.server_port}",
            replay_job["job"]["id"],
        )

        assert stored["run"]["id"] == run_id
        assert restored_source == source
        assert replayed["result"] == created["result"]
        assert (
            replayed["run"]["stages"][0]["image_digest"]
            == created["run"]["stages"][0]["image_digest"]
        )
    finally:
        server.shutdown()
        server.server_close()


def test_persistent_job_store_enumerates_unresolved_handles(tmp_path):
    store = JobStore(tmp_path)
    now = datetime.now(timezone.utc)
    job = RunJob(
        id="8e02d8f8-b1ab-4abc-9fe5-2f65173b6704",
        operation="tensile",
        status="queued",
        created_at=now,
        updated_at=now,
    )
    store.put(job)

    assert store.interrupted() == [job]
    assert store.get(job.id).status == "queued"


def test_job_store_get_serializes_with_atomic_replace(tmp_path, monkeypatch):
    store = JobStore(tmp_path)
    now = datetime.now(timezone.utc)
    queued = RunJob(
        id="8e02d8f8-b1ab-4abc-9fe5-2f65173b6706",
        operation="tensile",
        status="queued",
        created_at=now,
        updated_at=now,
    )
    running = queued.model_copy(update={"status": "running", "started_at": now, "updated_at": now})
    store.put(queued)
    job_path = store.path_for(queued.id)

    read_entered = Event()
    release_read = Event()
    replace_entered = Event()
    results = {}
    original_read_bytes = run_jobs_module.Path.read_bytes
    original_replace = run_jobs_module.os.replace

    def paused_read_bytes(path):
        if path == job_path:
            read_entered.set()
            if not release_read.wait(timeout=5):
                raise TimeoutError("test read was not released")
        return original_read_bytes(path)

    def observed_replace(source, destination):
        if destination == job_path:
            replace_entered.set()
        return original_replace(source, destination)

    monkeypatch.setattr(run_jobs_module.Path, "read_bytes", paused_read_bytes)
    monkeypatch.setattr(run_jobs_module.os, "replace", observed_replace)

    def read_job():
        try:
            results["read"] = store.get(queued.id)
        except BaseException as error:
            results["read_error"] = error

    def write_job():
        try:
            store.put(running)
        except BaseException as error:
            results["write_error"] = error

    reader = Thread(target=read_job, daemon=True)
    writer = Thread(target=write_job, daemon=True)
    reader.start()
    try:
        assert read_entered.wait(timeout=5)
        writer.start()
        assert not replace_entered.wait(timeout=1)
    finally:
        release_read.set()
        reader.join(timeout=5)
        if writer.ident is not None:
            writer.join(timeout=5)

    assert not reader.is_alive()
    assert writer.ident is not None and not writer.is_alive()
    assert "read_error" not in results
    assert "write_error" not in results
    assert results["read"].status == "queued"
    assert replace_entered.is_set()
    assert store.get(queued.id).status == "running"


def test_queued_cancel_never_runs_and_retry_gets_a_new_attempt(tmp_path):
    class MissingImage(_FakeStageExecutor):
        def inspect_image(self, image_reference=None):
            raise ValueError("the stage image is missing")

    source = b"force_N,travel_mm\n0,0\n"
    submission = RunSubmission(
        operation="tensile",
        input_file={
            "filename": "input.csv",
            "media_type": "text/csv",
            "sha256": hashlib.sha256(source).hexdigest(),
            "content_base64": base64.b64encode(source).decode(),
        },
        parameters={"force_column": "force_N"},
    )
    service = RunService(tmp_path, executor=MissingImage())
    release = Event()
    waiting = service.job_pool.submit(release.wait, 5)
    try:
        queued = service.enqueue(submission)
        cancelled = service.cancel_queued_job(queued.id)
        assert cancelled.status == "cancelled"
        assert cancelled.started_at is None
        assert cancelled.completed_at is not None
    finally:
        release.set()
        waiting.result(timeout=5)

    failed, _ = service.submit(submission)
    assert failed.status == "failed"
    service.executor = _FakeStageExecutor()
    retried = service.enqueue_retry(failed.id)
    service.job_pool.shutdown(wait=True)
    finished = service.read_job(retried.id)
    assert finished.status == "succeeded"
    assert finished.retry_of_run_id == failed.id
    assert finished.run_id is not None and finished.run_id != failed.id
    retried_run = service.read_run(finished.run_id)
    assert retried_run.input_artifacts == failed.input_artifacts
    assert finished.created_at <= finished.started_at <= finished.completed_at
    assert service.read_job(queued.id).status == "cancelled"
    assert service.read_run(failed.id) == failed


def test_run_service_restart_fails_queued_and_running_attempts_closed(tmp_path):
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    store = JobStore(tmp_path)
    queued = RunJob(
        id="8e02d8f8-b1ab-4abc-9fe5-2f65173b6704",
        operation="tensile",
        status="queued",
        created_at=now - timedelta(seconds=2),
        updated_at=now - timedelta(seconds=2),
    )
    started_at = now - timedelta(seconds=1)
    running = RunJob(
        id="8e02d8f8-b1ab-4abc-9fe5-2f65173b6705",
        operation="tensile",
        status="running",
        created_at=now - timedelta(seconds=2),
        updated_at=started_at,
        started_at=started_at,
    )
    store.put(queued)
    store.put(running)

    service = RunService(tmp_path, executor=_FakeStageExecutor())
    try:
        for original in (queued, running):
            recovered = service.read_job(original.id)
            assert recovered.status == "failed"
            assert recovered.error == "runner restarted before this job completed"
            assert recovered.run_id is None
            assert recovered.completed_at is not None
            payload = service.read_job_payload(original.id)
            assert payload[1:] == (None, None)
    finally:
        service.job_pool.shutdown(wait=True)


def _restartable_submission():
    source = b"force_N,travel_mm\n0,0\n"
    return RunSubmission(
        operation="tensile",
        input_file={
            "filename": "coupon-data.csv",
            "media_type": "text/csv",
            "sha256": hashlib.sha256(source).hexdigest(),
            "content_base64": base64.b64encode(source).decode(),
        },
        parameters={"force_column": "force_N"},
    )


def test_restart_resumes_durable_queued_submission_and_replay(tmp_path, monkeypatch):
    session = RunService(tmp_path, executor=_FakeStageExecutor())
    original, _ = session.submit(_restartable_submission())
    monkeypatch.setattr(session.job_pool, "submit", lambda *args: None)
    initial = session.enqueue(_restartable_submission())
    replay = session.enqueue_replay(original.id)
    session.job_pool.shutdown(wait=True)
    assert session.jobs.get_intent(initial.id)
    assert session.jobs.get_intent(replay.id)
    assert not ({"input_file", "parameters", "submission"} & initial.model_dump().keys())

    resumed = RunService(tmp_path, executor=_FakeStageExecutor())
    resumed.job_pool.shutdown(wait=True)

    for job in (initial, replay):
        completed, run, result = resumed.read_job_payload(job.id)
        assert completed.id == job.id and completed.status == "succeeded"
        assert completed.replay_of_run_id == job.replay_of_run_id
        assert run.id != job.id and run.status == "succeeded"
        assert run.input_artifacts == original.input_artifacts
        assert result is not None
        with pytest.raises(FileNotFoundError):
            resumed.jobs.get_intent(job.id)


def test_running_job_can_retry_from_sealed_inputs_after_restart(tmp_path, monkeypatch):
    class StageCannotStart(_FakeStageExecutor):
        def inspect_image(self, image_reference=None):
            pytest.fail("startup recovery must not start a second stage")

    original = RunService(tmp_path, executor=_FakeStageExecutor())
    monkeypatch.setattr(original.job_pool, "submit", lambda *args: None)
    submission = _restartable_submission()
    attempt = original.enqueue(submission)
    assert original._start_job(attempt.id)
    original.job_pool.shutdown(wait=True)

    restarted = RunService(tmp_path, executor=StageCannotStart())
    interrupted, failed, result = restarted.read_job_payload(attempt.id)
    assert interrupted.status == "failed"
    assert "retry from the preserved inputs" in interrupted.error
    assert failed is not None and failed.status == "failed" and failed.stages == ()
    assert failed.input_artifacts[0].sha256 == submission.input_file.sha256
    assert result is None

    restarted.executor = _FakeStageExecutor()
    retry = restarted.enqueue_retry(failed.id)
    restarted.job_pool.shutdown(wait=True)
    completed = restarted.read_job(retry.id)
    assert completed.status == "succeeded" and completed.retry_of_run_id == failed.id
    assert restarted.read_run(completed.run_id).input_artifacts == failed.input_artifacts


def test_restart_reconciles_committed_run_without_duplicate_execution(tmp_path, monkeypatch):
    class StageCannotStart(_FakeStageExecutor):
        def inspect_image(self, image_reference=None):
            pytest.fail("a committed outcome must not start another stage")

    session = RunService(tmp_path, executor=_FakeStageExecutor())
    monkeypatch.setattr(session.job_pool, "submit", lambda *args: None)
    submission = _restartable_submission()
    attempt = session.enqueue(submission)
    assert session._start_job(attempt.id)
    completed, _ = session.submit(submission, _run_id=session._planned_run_id(attempt.id))
    session.job_pool.shutdown(wait=True)

    restarted = RunService(tmp_path, executor=StageCannotStart())
    restarted.job_pool.shutdown(wait=True)
    status, recovered, _ = restarted.read_job_payload(attempt.id)
    assert status.status == "succeeded" and status.run_id == completed.id
    assert recovered == completed
    assert list(restarted.runs.root.glob("*.json")) == [restarted.runs.path_for(completed.id)]


def test_restart_refuses_persisted_source_with_invalid_digest(tmp_path, monkeypatch):
    class StageCannotStart(_FakeStageExecutor):
        def inspect_image(self, image_reference=None):
            pytest.fail("an invalid source must not start a stage")

    session = RunService(tmp_path, executor=_FakeStageExecutor())
    monkeypatch.setattr(session.job_pool, "submit", lambda *args: None)
    submission = _restartable_submission()
    attempt = session.enqueue(submission)
    session.job_pool.shutdown(wait=True)
    session.artifacts.path_for(submission.input_file.sha256).write_bytes(b"tampered")

    restarted = RunService(tmp_path, executor=StageCannotStart())
    restarted.job_pool.shutdown(wait=True)
    status, run, result = restarted.read_job_payload(attempt.id)
    assert status.status == "failed" and "digest mismatch" in status.error
    assert run is None and result is None


def test_running_attempt_cannot_be_cancelled_and_finishes_normally(tmp_path):
    class BlockingExecutor(_FakeStageExecutor):
        def __init__(self):
            super().__init__()
            self.entered = Event()
            self.release = Event()

        def execute(self, contract_bytes, inputs, image_digest, definition):
            self.entered.set()
            if not self.release.wait(timeout=5):
                raise TimeoutError("test executor was not released")
            return super().execute(contract_bytes, inputs, image_digest, definition)

    source = b"force_N,travel_mm\n0,0\n"
    submission = RunSubmission(
        operation="tensile",
        input_file={
            "filename": "input.csv",
            "media_type": "text/csv",
            "sha256": hashlib.sha256(source).hexdigest(),
            "content_base64": base64.b64encode(source).decode("ascii"),
        },
        parameters={"force_column": "force_N"},
    )
    executor = BlockingExecutor()
    service = RunService(tmp_path, executor=executor)
    try:
        queued = service.enqueue(submission)
        assert executor.entered.wait(timeout=5)
        running = service.read_job(queued.id)
        assert running.status == "running"
        with pytest.raises(ValueError, match="only a queued attempt can be cancelled"):
            service.cancel_queued_job(queued.id)
        assert service.read_job(queued.id).status == "running"
        assert service.read_job(queued.id).run_id is None

        executor.release.set()
        completed = _wait_for_service_job(service, queued.id)
        assert completed.status == "succeeded"
        assert completed.run_id is not None
    finally:
        executor.release.set()
        service.job_pool.shutdown(wait=True)


def test_duplicate_submissions_create_distinct_attempts_with_same_source(tmp_path):
    source = b"force_N,travel_mm\n0,0\n"
    submission = RunSubmission(
        operation="tensile",
        input_file={
            "filename": "input.csv",
            "media_type": "text/csv",
            "sha256": hashlib.sha256(source).hexdigest(),
            "content_base64": base64.b64encode(source).decode("ascii"),
        },
        parameters={"force_column": "force_N"},
    )
    executor = _FakeStageExecutor()
    service = RunService(tmp_path, executor=executor)
    try:
        first_queued = service.enqueue(submission)
        second_queued = service.enqueue(submission)
        first_job = _wait_for_service_job(service, first_queued.id)
        second_job = _wait_for_service_job(service, second_queued.id)
        first = service.read_run(first_job.run_id)
        second = service.read_run(second_job.run_id)

        assert first_job.id != second_job.id
        assert first.id != second.id
        assert first.input_artifacts == second.input_artifacts
        assert first.result_artifact.sha256 != second.result_artifact.sha256
        assert service.read_artifact(first.input_artifacts[0].sha256) == source
        assert executor.seen_source_bytes == [source, source]
    finally:
        service.job_pool.shutdown(wait=True)


def test_formal_image_provenance_fails_closed():
    _validate_formal_image(
        StageImage(
            digest="sha256:" + "a" * 64,
            reference="repo/image@sha256:" + "b" * 64,
            git_commit="1" * 40,
            git_dirty=False,
            base_image_reference="python:3.12-slim-bookworm@sha256:" + "c" * 64,
            dependency_lock_sha256="d" * 64,
        )
    )
    with pytest.raises(ValueError, match="Git commit"):
        _validate_formal_image(
            StageImage(
                digest="sha256:" + "a" * 64,
                reference="sha256:" + "a" * 64,
                git_commit="unknown",
                git_dirty=False,
                base_image_reference="python:3.12-slim-bookworm@sha256:" + "c" * 64,
                dependency_lock_sha256="d" * 64,
            )
        )
    with pytest.raises(ValueError, match="clean Git checkout"):
        _validate_formal_image(
            StageImage(
                digest="sha256:" + "a" * 64,
                reference="sha256:" + "a" * 64,
                git_commit="1" * 40,
                git_dirty=True,
                base_image_reference="python:3.12-slim-bookworm@sha256:" + "c" * 64,
                dependency_lock_sha256="d" * 64,
            )
        )


def _wait_for_job(base_url: str, job_id: str) -> dict:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        with urlopen(f"{base_url}/api/jobs/{job_id}") as response:
            payload = json.load(response)
        if payload["job"]["status"] == "succeeded":
            return payload
        if payload["job"]["status"] == "failed":
            raise AssertionError(payload)
        time.sleep(0.01)
    raise AssertionError(f"job {job_id} did not finish")


class _FakeStageExecutor:
    def __init__(self):
        self.seen_source_bytes = []
        self.seen_contracts = []

    def inspect_image(self, image_reference=None):
        from fdm_strength.runner_service import StageImage

        return StageImage(
            digest="sha256:" + "b" * 64,
            reference="sha256:" + "b" * 64,
            git_commit="1" * 40,
            git_dirty=False,
            base_image_reference="python:3.12-slim-bookworm@sha256:" + "a" * 64,
            dependency_lock_sha256="d" * 64,
        )

    def execute(self, contract_bytes, inputs, image_digest, definition):
        from datetime import datetime, timezone

        from fdm_strength.stage_contract import StageContract

        contract = StageContract.model_validate_json(contract_bytes)
        self.seen_contracts.append(contract)
        assert definition.stage_id == contract.stage_id
        source = inputs[contract.inputs[0].sha256]
        self.seen_source_bytes.append(source)
        if contract.operation == "fdm-l2-isotropic":
            return self._execute_fem(contract, contract_bytes, source)
        result = json.dumps(
            {"schema_version": 1, "run_id": contract.run_id, "result": {"source": source.decode()}},
            sort_keys=True,
        ).encode()
        now = datetime.now(timezone.utc)
        from fdm_strength.provenance import ProvenanceArtifact, StageProvenance

        provenance = (
            StageProvenance(
                run_id=contract.run_id,
                stage_id=contract.stage_id,
                operation=contract.operation,
                image_reference=contract.image_reference,
                image_digest=contract.image_digest,
                base_image_reference=contract.base_image_reference,
                dependency_lock_sha256=contract.dependency_lock_sha256,
                contract_sha256=hashlib.sha256(contract_bytes).hexdigest(),
                entrypoint=contract.entrypoint,
                inputs=tuple(
                    ProvenanceArtifact(
                        name=item.name,
                        sha256=item.sha256,
                        size_bytes=item.size_bytes,
                        media_type=item.media_type,
                    )
                    for item in contract.inputs
                ),
                outputs=(
                    ProvenanceArtifact(
                        name="result.json",
                        sha256=hashlib.sha256(result).hexdigest(),
                        size_bytes=len(result),
                        media_type="application/vnd.styrkeanalyse.experimental-reduction+json",
                    ),
                ),
                git_commit=contract.git_commit,
                git_dirty=contract.git_dirty,
                mpi_ranks=contract.mpi_ranks,
                omp_threads=contract.omp_threads,
                openblas_threads=contract.openblas_threads,
                cpu_count=contract.cpu_count,
                memory_limit_bytes=contract.memory_limit_bytes,
                started_at=now,
                completed_at=now,
                runtime_versions={"python": "3.12", "pydantic": "2.13.5"},
            )
            .model_dump_json()
            .encode()
        )
        return StageExecution(
            success=True,
            outputs={"result.json": result, "provenance.json": provenance},
            stdout=b"stage completed",
            stderr=b"",
            started_at=now,
            completed_at=now,
            error=None,
        )

    def _execute_fem(self, contract, contract_bytes, source):
        from datetime import datetime, timezone

        from fdm_strength.fem_models import (
            IsotropicTensileRequest,
            analytical_tensile_response,
            model_sha256,
        )
        from fdm_strength.fem_preview import build_surface_field_preview
        from fdm_strength.provenance import ProvenanceArtifact, StageProvenance

        request = IsotropicTensileRequest.model_validate_json(source)
        analytical = analytical_tensile_response(request)
        mesh = b"fake-gmsh-mesh"
        xdmf = b"fake-xdmf-fields"
        fields = b"fake-hdf5-fields"
        mesh_digest = hashlib.sha256(mesh).hexdigest()
        field_preview = build_surface_field_preview(
            points_mm=((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
            tetrahedra=((0, 1, 2, 3),),
            von_mises_mpa=(analytical.nominal_stress_mpa,),
            axial_stress_mpa=(analytical.nominal_stress_mpa,),
            axial_displacement_mm=(analytical.axial_displacement_mm / 2,),
            mesh_sha256=mesh_digest,
        )
        runtime_versions = {"python": "3.12", "pydantic": "2.13.5", "dolfinx": "0.11.0.post0"}
        media_types = {
            "result.json": "application/vnd.styrkeanalyse.fem-result+json",
            "mesh.msh": "application/vnd.gmsh.msh",
            "fields.xdmf": "application/vnd.xdmf+xml",
            "fields.h5": "application/x-hdf5",
            "field-preview.json": "application/vnd.styrkeanalyse.fem-field-preview+json",
        }
        artifacts = {
            "mesh.msh": mesh,
            "fields.xdmf": xdmf,
            "fields.h5": fields,
        }
        if "field-preview.json" in contract.expected_outputs:
            artifacts["field-preview.json"] = field_preview
        result = {
            "schema_version": 1,
            "run_id": contract.run_id,
            "stage_id": contract.stage_id,
            "specimen": request.specimen.model_dump(mode="json"),
            "material": {
                **request.material.model_dump(mode="json"),
                "sha256": model_sha256(request.material),
            },
            "boundary_conditions": {
                **request.boundary_conditions.model_dump(mode="json"),
                "sha256": model_sha256(request.boundary_conditions),
            },
            "mesh": {
                **request.mesh.model_dump(mode="json"),
                "sha256": mesh_digest,
                "cell_count": 1,
            },
            "solver_metadata": {
                "name": contract.solver_name,
                "version": contract.solver_version,
                "runtime_versions": runtime_versions,
            },
            "fields": {
                "displacement": "fields.xdmf:/displacement_mm",
                "cauchy_stress": "fields.xdmf:/cauchy_stress_mpa",
                "von_mises_stress": "fields.xdmf:/von_mises_stress_mpa",
            },
            "verification_status": "not_assessed",
            "artifacts": {
                name: {
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "size_bytes": len(content),
                    "media_type": media_types[name],
                }
                for name, content in artifacts.items()
            },
            "result": {
                "reaction_force_n": analytical.reaction_force_n,
                "imposed_force_n": analytical.reaction_force_n,
                "measured_axial_displacement_mm": analytical.axial_displacement_mm,
                "nominal_stress_mpa": analytical.nominal_stress_mpa,
                "nominal_strain": analytical.nominal_strain,
                "volume_average_axial_stress_mpa": analytical.nominal_stress_mpa,
                "peak_von_mises_stress_mpa": analytical.nominal_stress_mpa,
                "axial_stress_uniformity_relative_range": 0.0,
                "strain_energy_n_mm": 1.0,
            },
        }
        result_bytes = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
        outputs = {"result.json": result_bytes, **artifacts}
        now = datetime.now(timezone.utc)
        provenance = (
            StageProvenance(
                run_id=contract.run_id,
                stage_id=contract.stage_id,
                operation=contract.operation,
                image_reference=contract.image_reference,
                image_digest=contract.image_digest,
                base_image_reference=contract.base_image_reference,
                dependency_lock_sha256=contract.dependency_lock_sha256,
                contract_sha256=hashlib.sha256(contract_bytes).hexdigest(),
                entrypoint=contract.entrypoint,
                inputs=tuple(
                    ProvenanceArtifact(
                        name=item.name,
                        sha256=item.sha256,
                        size_bytes=item.size_bytes,
                        media_type=item.media_type,
                    )
                    for item in contract.inputs
                ),
                outputs=tuple(
                    ProvenanceArtifact(
                        name=name,
                        sha256=hashlib.sha256(content).hexdigest(),
                        size_bytes=len(content),
                        media_type=media_types[name],
                    )
                    for name, content in sorted(outputs.items())
                ),
                git_commit=contract.git_commit,
                git_dirty=contract.git_dirty,
                solver_name=contract.solver_name,
                solver_version=contract.solver_version,
                mesh_sha256=hashlib.sha256(mesh).hexdigest(),
                mesh_parameters=contract.mesh_parameters,
                material_profile_id=contract.material_profile_id,
                material_profile_sha256=contract.material_profile_sha256,
                boundary_condition_set_id=contract.boundary_condition_set_id,
                boundary_condition_set_sha256=contract.boundary_condition_set_sha256,
                mpi_ranks=contract.mpi_ranks,
                omp_threads=contract.omp_threads,
                openblas_threads=contract.openblas_threads,
                cpu_count=contract.cpu_count,
                memory_limit_bytes=contract.memory_limit_bytes,
                started_at=now,
                completed_at=now,
                runtime_versions=runtime_versions,
            )
            .model_dump_json()
            .encode()
        )
        outputs["provenance.json"] = provenance
        return StageExecution(
            success=True,
            outputs=outputs,
            stdout=b"fake FEM stage completed",
            stderr=b"",
            started_at=now,
            completed_at=now,
            error=None,
        )


def _fem_submission():
    from fdm_strength.fem_models import (
        BoundaryConditionSet,
        GmshMeshSettings,
        IsotropicMaterialProfile,
        IsotropicTensileRequest,
        RectangularTensileSpecimen,
        TensileLoad,
        canonical_json_bytes,
    )

    request = IsotropicTensileRequest(
        specimen=RectangularTensileSpecimen(
            specimen_id="SYN-T01", length_mm=50.0, width_mm=10.0, thickness_mm=2.0
        ),
        material=IsotropicMaterialProfile(
            profile_id="PLA-isotropic-v1", youngs_modulus_mpa=2000.0, poissons_ratio=0.35
        ),
        load=TensileLoad(force_n=100.0),
        boundary_conditions=BoundaryConditionSet(set_id="axial-pull-v1"),
        mesh=GmshMeshSettings(max_cell_size_mm=2.5, element_order=2),
    )
    content = canonical_json_bytes(request)
    return RunSubmission(
        operation="fdm-l2-isotropic",
        input_file={
            "filename": "request.json",
            "media_type": "application/vnd.styrkeanalyse.fem-request+json",
            "sha256": hashlib.sha256(content).hexdigest(),
            "content_base64": base64.b64encode(content).decode("ascii"),
        },
        parameters={},
        upstream_run_ids=(),
    )


def _wait_for_service_job(service, job_id):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            job = service.read_job(job_id)
        except (OSError, ValueError):
            # Windows can briefly deny reads while the atomic job-file replace completes.
            time.sleep(0.01)
            continue
        if job.status in {"succeeded", "failed"}:
            assert job.status == "succeeded", job.error
            return job
        time.sleep(0.01)
    raise AssertionError(f"job {job_id} did not finish")


def _sample_run() -> Run:
    now = datetime.now(timezone.utc)
    artifact = ArtifactReference(
        sha256="a" * 64,
        size_bytes=3,
        media_type="application/json",
    )
    stage = StageRecord(
        stage_id="experimental-reduction",
        operation="tensile",
        status="succeeded",
        image_digest="sha256:" + "b" * 64,
        command=("python", "-m", "fdm_strength.exp_reduction_stage"),
        input_artifacts=(artifact,),
        output_artifacts=(artifact,),
        started_at=now,
        completed_at=now,
        duration_ms=0,
        git_commit="1" * 40,
        git_dirty=False,
        cpu_count=1,
        memory_limit_bytes=1024,
    )
    return Run(
        id="8e02d8f8-b1ab-4abc-9fe5-2f65173b6704",
        created_at=now,
        operation="tensile",
        status="succeeded",
        spec_artifact=artifact,
        input_artifacts=(artifact,),
        output_artifacts=(artifact,),
        result_artifact=artifact,
        stages=(stage,),
        upstream_run_ids=(),
    )


def _run_tensile_worker(tmp_path, source: bytes, parameters: dict):
    from pathlib import Path

    from fdm_strength.exp_reduction_stage import main
    from fdm_strength.stage_contract import StageInput

    repo = Path(__file__).resolve().parents[1]
    work = tmp_path / "worker"
    (work / "in").mkdir(parents=True)
    (work / "out").mkdir()
    source_digest = hashlib.sha256(source).hexdigest()
    contract = StageContract(
        schema_version=1,
        run_id="8e02d8f8-b1ab-4abc-9fe5-2f65173b6704",
        stage_id="experimental-reduction",
        operation="tensile",
        inputs=(
            StageInput(
                name="source.csv",
                sha256=source_digest,
                size_bytes=len(source),
                media_type="text/csv",
            ),
        ),
        parameters=parameters,
        expected_outputs=("result.json", "provenance.json"),
    )
    contract_bytes = contract.model_dump_json().encode("utf-8")
    (work / "run.json").write_bytes(contract_bytes)
    (work / "in" / "source.csv").write_bytes(source)

    assert main(work, repo / "uv.lock") == 0
    result = json.loads((work / "out" / "result.json").read_bytes())
    provenance = json.loads((work / "out" / "provenance.json").read_bytes())
    return result["result"], provenance


@pytest.mark.parametrize(("raw_sign", "direction"), [(1, "positive"), (-1, "negative")])
def test_tensile_worker_normalizes_force_units_and_displacement_reference(
    tmp_path, raw_sign, direction
):
    source = (
        "Load kN;Travel cm\r\n"
        f"0;10,0000\r\n"
        f"{raw_sign * 0.01};10,0005\r\n"
        f"{raw_sign * 0.03};10,0015\r\n"
        f"{raw_sign * 0.05};10,0025\r\n"
        f"{raw_sign * 0.04};10,0020\r\n"
    ).encode()
    parameters = {
        "force_column": "Load kN",
        "displacement_column": "Travel cm",
        "width_mm": 5,
        "thickness_mm": 2,
        "gauge_length_mm": 10,
        "force_unit": "kN",
        "displacement_unit": "cm",
        "decimal_separator": ",",
        "tension_direction": direction,
        "specimen_id": "worker-sign-units",
        "sensor_source": "extensometer",
        "compliance_correction": {"method": "not_required"},
    }

    result, provenance = _run_tensile_worker(tmp_path, source, parameters)

    points = result["analysis"]["points"]
    assert [point["row_number"] for point in points] == [1, 2, 3, 4, 5]
    assert [point["force_n"] for point in points] == pytest.approx([0, 10, 30, 50, 40])
    assert [point["displacement_mm"] for point in points] == pytest.approx(
        [100, 100.005, 100.015, 100.025, 100.02]
    )
    assert [point["extension_mm"] for point in points] == pytest.approx(
        [0, 0.005, 0.015, 0.025, 0.02]
    )
    assert [point["strain"] for point in points] == pytest.approx(
        [0, 0.0005, 0.0015, 0.0025, 0.002]
    )
    assert [point["stress_mpa"] for point in points] == pytest.approx([0, 1, 3, 5, 4])
    reduction = result["specimen_reduction"]
    assert reduction["status"] == "eligible", reduction
    assert reduction["modulus_mpa"] == pytest.approx(2000)
    assert provenance["inputs"][0]["sha256"] == hashlib.sha256(source).hexdigest()
    assert provenance["inputs"][0]["size_bytes"] == len(source)


def test_tensile_worker_rejects_nonmonotone_compliance_corrected_strain(tmp_path):
    source = ("force_N,travel_mm\n0,0\n10,0.015\n20,0.030\n14,0.021\n50,0.075\n").encode("ascii")
    parameters = {
        "force_column": "force_N",
        "displacement_column": "travel_mm",
        "width_mm": 5,
        "thickness_mm": 2,
        "gauge_length_mm": 10,
        "force_unit": "N",
        "displacement_unit": "mm",
        "decimal_separator": ".",
        "tension_direction": "positive",
        "specimen_id": "worker-crosshead-reversal",
        "sensor_source": "crosshead",
        "compliance_correction": {
            "method": "machine_compliance",
            "compliance_mm_per_n": 0.001,
            "calibration_source": "frozen worker regression fixture",
        },
    }

    result, provenance = _run_tensile_worker(tmp_path, source, parameters)

    points = result["analysis"]["points"]
    assert [point["row_number"] for point in points] == [1, 2, 3, 4, 5]
    assert [point["force_n"] for point in points] == pytest.approx([0, 10, 20, 14, 50])
    assert [point["extension_mm"] for point in points] == pytest.approx(
        [0, 0.015, 0.03, 0.021, 0.075]
    )
    reduction = result["specimen_reduction"]
    assert reduction["status"] == "ineligible"
    assert reduction["modulus_mpa"] is None
    assert "non-monotonic" in reduction["reason"]
    assert provenance["inputs"][0]["sha256"] == hashlib.sha256(source).hexdigest()


def test_flexure_runner_replays_exact_csv_through_experimental_entrypoint(tmp_path):
    from dataclasses import replace
    from pathlib import Path

    from fdm_strength.exp_reduction_stage import main
    from fdm_strength.workbench import check_flexure_upload, compare_flexure_runs, list_flexure_runs

    repo = Path(__file__).resolve().parents[1]
    source = (repo / "examples/flexure/golden.csv").read_bytes()
    settings = json.loads((repo / "examples/flexure/golden.json").read_bytes())
    digest = hashlib.sha256(source).hexdigest()

    class LocalStage(_FakeStageExecutor):
        def inspect_image(self, image_reference=None):
            image = super().inspect_image(image_reference)
            return replace(
                image,
                dependency_lock_sha256=hashlib.sha256((repo / "uv.lock").read_bytes()).hexdigest(),
            )

        def execute(self, contract_bytes, inputs, image_digest, definition):
            contract = StageContract.model_validate_json(contract_bytes)
            self.seen_contracts.append(contract)
            work = tmp_path / contract.run_id
            (work / "in").mkdir(parents=True)
            (work / "out").mkdir()
            (work / "run.json").write_bytes(contract_bytes)
            for entry in contract.inputs:
                (work / "in" / entry.name).write_bytes(inputs[entry.sha256])
            started = datetime.now(timezone.utc)
            assert main(work, repo / "uv.lock") == 0
            return StageExecution(
                success=True,
                outputs={
                    name: (work / "out" / name).read_bytes() for name in definition.expected_outputs
                },
                stdout=b"",
                stderr=b"",
                started_at=started,
                completed_at=datetime.now(timezone.utc),
                error=None,
            )

    stage = LocalStage()
    service = RunService(tmp_path / "runs", executor=stage)
    request = RunSubmission(
        operation="flexural",
        input_file={
            "filename": "lab-reference.csv",
            "media_type": "text/csv",
            "sha256": digest,
            "content_base64": base64.b64encode(source).decode(),
        },
        parameters=settings,
    )
    preview = check_flexure_upload(request.model_dump_json().encode())
    assert preview["sample_count"] == 8
    assert preview["loading_samples"] == 7
    review = preview["loading_review"]
    assert review["first"]["row"] == 2 and review["last"]["row"] == 8
    assert review["largest_mapped_force"]["force_n"] == 120
    assert review["largest_mapped_force"]["row"] == 6
    assert review["rows_without_force"] == review["rows_without_time"] == 0
    assert review["time_gaps_above_limit"] == 0
    malformed = {**settings, "csv": {**settings["csv"], "force_column": "bad-force-column"}}
    with pytest.raises(ValueError, match="csv.force_column"):
        check_flexure_upload(
            request.model_copy(update={"parameters": malformed}).model_dump_json().encode()
        )
    run, result = service.submit(request)
    assert run.status == "succeeded", run.error
    assert result["metrics"]["peak_nominal_stress_mpa"]["value"] == 72
    assert service.read_artifact(digest) == source
    assert stage.seen_contracts[0].inputs[0].name == "source.csv"
    replay, new_result = service.replay(run.id)
    assert replay.status == "succeeded", replay.error
    assert new_result == result
    assert replay.id != run.id
    summary = list_flexure_runs(service, ids=[run.id], query="", offset=0)["runs"][0]
    assert summary["source_filename"] == "lab-reference.csv"
    assert summary["specimen_id"] == "SYN-001"
    assert summary["source_origin"] == "synthetic"
    upright_bytes = source.replace(b"-900", b"-901")
    upright_request = request.model_copy(
        update={
            "input_file": request.input_file.model_copy(
                update={
                    "sha256": hashlib.sha256(upright_bytes).hexdigest(),
                    "content_base64": base64.b64encode(upright_bytes).decode(),
                }
            ),
            "parameters": {
                **settings,
                "raw_run_id": "SYN-RAW-002",
                "specimen_id": "SYN-002",
                "configuration_id": "SYN-DENSE-UPRIGHT",
                "orientation": "upright",
            },
        }
    )
    upright, _ = service.submit(upright_request)
    assert upright.status == "succeeded"
    comparison = {
        "campaign_id": settings["campaign_id"],
        "flat_configuration_id": settings["configuration_id"],
        "upright_configuration_id": "SYN-DENSE-UPRIGHT",
        "evidence_id": "synthetic-pair",
    }
    report = compare_flexure_runs(
        service, {"run_ids": [run.id, upright.id], "comparison": comparison}
    )
    assert not report["unmatched_comparisons"]
    assert any(
        item["metric"] == "peak_force_n" and item["upright_minus_flat"] == 0
        for item in report["contrasts"]
    )
    with pytest.raises(ValueError, match="duplicate specimen_id"):
        compare_flexure_runs(service, {"run_ids": [run.id, replay.id], "comparison": comparison})
    with pytest.raises(ValueError, match="gauge_length_mm"):
        service.submit(
            request.model_copy(update={"parameters": {**settings, "gauge_length_mm": 64}})
        )
