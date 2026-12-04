"""Formal Run lifecycle and isolated Docker stage execution."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import os
import re
import socket
import tarfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from fdm_strength.fem_models import (
    AnyIsotropicTensileRequest,
    D638IsotropicTensileRequest,
    canonical_json_bytes,
    model_sha256,
    parse_isotropic_tensile_request,
)
from fdm_strength.flexure import validate_flexure_parameters
from fdm_strength.provenance import StageProvenance
from fdm_strength.run_jobs import JobStore, RunJob
from fdm_strength.run_models import ArtifactReference, Run, StageRecord
from fdm_strength.run_store import ArtifactStore, RunStore
from fdm_strength.specimen_catalog import d638_geometry_metadata
from fdm_strength.stage_contract import (
    StageContract,
    StageInput,
    canonical_contract_bytes,
)
from fdm_strength.stage_registry import StageDefinition, stage_for_operation
from fdm_strength.study_models import StudyWorkspaceV3, migrate_workspace_v2_to_v3
from fdm_strength.toolpath_job import (
    TOOLPATH_FLEXURE_OPERATION,
    TOOLPATH_FLEXURE_OUTPUT_MEDIA,
    TOOLPATH_FLEXURE_REQUEST_MEDIA,
    parse_toolpath_job,
)

MAX_INPUT_BYTES = 24 * 1024 * 1024
DOCKER_API_TIMEOUT_SECONDS = 30
ISOTROPIC_FEM_OPERATION = "fdm-l2-isotropic"
_ISOTROPIC_FEM_MEDIA_TYPES = {
    "result.json": "application/vnd.styrkeanalyse.fem-result+json",
    "mesh.msh": "application/vnd.gmsh.msh",
    "fields.xdmf": "application/vnd.xdmf+xml",
    "fields.h5": "application/x-hdf5",
    "field-preview.json": "application/vnd.styrkeanalyse.fem-field-preview+json",
}


class SealedRunInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    filename: str = Field(min_length=1, max_length=255)
    media_type: str = Field(min_length=1, max_length=255)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("filename cannot contain a NUL character")
        return value


class RunInputFile(SealedRunInput):
    content_base64: str = Field(min_length=1)


class RunSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    operation: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    input_file: RunInputFile
    parameters: dict[str, Any]
    upstream_run_ids: tuple[str, ...] = ()

    @field_validator("upstream_run_ids")
    @classmethod
    def validate_upstream_ids(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        try:
            canonical = tuple(str(uuid.UUID(value)) for value in values)
        except (ValueError, AttributeError, TypeError) as error:
            raise ValueError("upstream_run_ids must contain UUIDs") from error
        if canonical != values or len(set(values)) != len(values):
            raise ValueError("upstream run IDs must be unique canonical UUIDs")
        return values


class _JobIntent(BaseModel):
    """Private, restart-safe metadata; source bytes live in the artifact store."""

    model_config = ConfigDict(extra="forbid", strict=True)

    submission: SealedRunInput | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    upstream_run_ids: tuple[str, ...] = ()
    replay_of_run_id: str | None = None
    operation: str

    @model_validator(mode="after")
    def has_one_action(self) -> _JobIntent:
        if (self.submission is None) == (self.replay_of_run_id is None):
            raise ValueError("job intent must describe exactly one action")
        if self.replay_of_run_id is not None and (self.parameters or self.upstream_run_ids):
            raise ValueError("a replay intent must use the original Run inputs")
        return self


@dataclass(frozen=True)
class StageImage:
    digest: str
    reference: str
    git_commit: str
    git_dirty: bool | None
    base_image_reference: str | None = None
    dependency_lock_sha256: str | None = None


@dataclass(frozen=True)
class StageExecution:
    success: bool
    outputs: dict[str, bytes]
    stdout: bytes
    stderr: bytes
    started_at: datetime
    completed_at: datetime
    error: str | None


class DockerStageExecutor:
    """Runs a baked image with no network, source mounts, or writable root."""

    def __init__(self, *, docker_timeout_seconds: int = DOCKER_API_TIMEOUT_SECONDS):
        self.docker_timeout_seconds = docker_timeout_seconds

    def inspect_image(self, image_reference: str | None = None) -> StageImage:
        import docker

        client = docker.from_env(timeout=self.docker_timeout_seconds)
        try:
            if not image_reference:
                raise ValueError("stage image reference is required")
            try:
                image = client.images.get(image_reference)
            except Exception:
                if "@sha256:" not in image_reference:
                    raise
                image = client.images.pull(image_reference)
            labels = (image.attrs.get("Config") or {}).get("Labels") or {}
            commit = labels.get("fdm.git.commit") or labels.get("org.opencontainers.image.revision")
            dirty = labels.get("fdm.git.dirty")
            dependency_lock_sha256 = labels.get("fdm.dependency-lock.sha256")
            base_image_reference = labels.get("fdm.base-image.reference") or None
            if not isinstance(dependency_lock_sha256, str) or not re.fullmatch(
                r"[0-9a-f]{64}", dependency_lock_sha256
            ):
                raise ValueError(
                    "stage image has no valid dependency-lock label; rebuild the pinned stage image"
                )
            if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise ValueError("stage image has no valid source revision label")
            if not isinstance(dirty, str) or dirty.lower() not in {"true", "false"}:
                raise ValueError("stage image has no git-dirty label")
            repo_digests = image.attrs.get("RepoDigests") or []
            immutable_reference = next(
                (value for value in repo_digests if isinstance(value, str) and "@sha256:" in value),
                image.id,
            )
            return StageImage(
                digest=image.id,
                reference=immutable_reference,
                git_commit=commit,
                git_dirty=dirty.lower() == "true",
                base_image_reference=base_image_reference,
                dependency_lock_sha256=dependency_lock_sha256,
            )
        finally:
            client.close()

    def execute(
        self,
        contract_bytes: bytes,
        inputs: dict[str, bytes],
        image_digest: str,
        definition: StageDefinition,
    ) -> StageExecution:
        import docker

        started_at = datetime.now(timezone.utc)
        stdout = b""
        stderr = b""
        container = None
        client = docker.from_env(timeout=self.docker_timeout_seconds)
        try:
            container = client.containers.create(
                image_digest,
                command=(
                    "python",
                    "-c",
                    f"import time; time.sleep({definition.timeout_seconds + 60})",
                ),
                name=f"fdm-stage-{uuid.uuid4().hex}",
                user="10001:10001",
                network_mode="none",
                read_only=True,
                security_opt=["no-new-privileges:true"],
                cap_drop=["ALL"],
                pids_limit=128,
                mem_limit=definition.memory_limit_bytes,
                nano_cpus=definition.cpu_count * 1_000_000_000,
                environment={
                    "OMP_NUM_THREADS": str(definition.omp_threads),
                    "OPENBLAS_NUM_THREADS": str(definition.openblas_threads),
                    "FDM_MPI_RANKS": str(definition.mpi_ranks),
                    "MPI_RANKS": str(definition.mpi_ranks),
                    "MKL_NUM_THREADS": str(definition.omp_threads),
                    "NUMEXPR_NUM_THREADS": str(definition.omp_threads),
                },
                tmpfs={
                    "/work": (
                        "rw,noexec,nosuid,nodev,"
                        f"size={definition.work_size_bytes},uid=10001,gid=10001,mode=0770"
                    ),
                    "/tmp": ("rw,exec,nosuid,nodev,size=268435456,uid=10001,gid=10001,mode=0700"),
                },
            )
            container.start()
            entries: dict[str, bytes] = {"run.json": contract_bytes}
            for digest, content in inputs.items():
                input_name = _contract_input_name(contract_bytes, digest)
                entries[f"in/{input_name}"] = content
            _send_archive_to_work(client, container, _make_tar(entries), definition.timeout_seconds)

            stage_stdout, stage_stderr, exit_code = self._exec_with_timeout(container, definition)
            stdout = stage_stdout
            stderr = stage_stderr
            outputs: dict[str, bytes] = {}
            if exit_code == 0:
                contract = StageContract.model_validate_json(contract_bytes)
                outputs = _read_stage_outputs(
                    client,
                    container,
                    contract.expected_outputs,
                    definition.timeout_seconds,
                    definition.max_output_bytes,
                )
            success = exit_code == 0
            error = (
                None
                if success
                else _bounded_error(stderr or stdout or b"stage exited unsuccessfully")
            )
            return StageExecution(
                success=success,
                outputs=outputs,
                stdout=stdout,
                stderr=stderr,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
                error=error,
            )
        except Exception as error:
            return StageExecution(
                success=False,
                outputs={},
                stdout=stdout,
                stderr=str(error).encode("utf-8", errors="replace")[:16_000],
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
                error=_bounded_error(str(error).encode("utf-8", errors="replace")),
            )
        finally:
            if container is not None:
                try:
                    container.remove(force=True, v=True)
                except Exception:
                    pass
            client.close()

    def _exec_with_timeout(
        self,
        container: Any,
        definition: StageDefinition,
    ) -> tuple[bytes, bytes, int]:
        timer = threading.Timer(definition.timeout_seconds, _kill_container, args=(container,))
        timer.daemon = True
        timer.start()
        start = time.monotonic()
        try:
            result = container.exec_run(
                definition.command,
                workdir="/work",
                user="10001:10001",
                demux=True,
            )
        finally:
            timer.cancel()
        if time.monotonic() - start >= definition.timeout_seconds:
            raise TimeoutError(f"stage exceeded {definition.timeout_seconds} seconds")
        output = result.output
        if isinstance(output, tuple):
            stdout = output[0] or b""
            stderr = output[1] or b""
        else:
            stdout, stderr = output or b"", b""
        return stdout, stderr, int(result.exit_code)


class RunService:
    def __init__(self, data_root: str | os.PathLike[str], *, executor: Any | None = None):
        self.artifacts = ArtifactStore(data_root)
        self.runs = RunStore(data_root)
        self.jobs = JobStore(data_root)
        self.executor = executor or DockerStageExecutor()
        self.job_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="fdm-runner")
        # A long research solve must not make new laboratory files wait.
        self.toolpath_job_pool = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="fdm-toolpath"
        )
        self._job_start_lock = threading.Lock()
        self._recover_jobs()

    def enqueue(self, submission: RunSubmission, *, retry_of_run_id: str | None = None) -> RunJob:
        """Queue a formal calculation and return immediately with a persistent job handle."""
        # Seal validated bytes and intent before accepting the asynchronous work.
        input_bytes, parameters, _, _ = self._validate_submission(submission)
        self.artifacts.put_bytes(input_bytes, media_type=submission.input_file.media_type)
        intent = _JobIntent(
            operation=submission.operation,
            submission=SealedRunInput.model_validate(
                submission.input_file.model_dump(exclude={"content_base64"})
            ),
            parameters=parameters,
            upstream_run_ids=submission.upstream_run_ids,
        )
        now = datetime.now(timezone.utc)
        job = RunJob(
            id=str(uuid.uuid4()),
            operation=submission.operation,
            status="queued",
            created_at=now,
            updated_at=now,
            retry_of_run_id=retry_of_run_id,
        )
        return self._accept_job(job, intent)

    def enqueue_replay(self, run_id: str) -> RunJob:
        original = self.runs.get(run_id)
        if original.status != "succeeded":
            raise ValueError("only successful Runs can be replayed")
        now = datetime.now(timezone.utc)
        job = RunJob(
            id=str(uuid.uuid4()),
            operation=original.operation,
            status="queued",
            created_at=now,
            updated_at=now,
            replay_of_run_id=run_id,
        )
        return self._accept_job(job, _JobIntent(operation=job.operation, replay_of_run_id=run_id))

    def _accept_job(self, job: RunJob, intent: _JobIntent) -> RunJob:
        # Keep the intent private, outside the mutable record returned by HTTP.
        self.jobs.put_intent(job.id, intent.model_dump_json().encode("utf-8"))
        try:
            self.jobs.put(job)
        except Exception:
            self.jobs.discard_intent(job.id)
            raise
        self._submit_job_worker(job)
        return job

    def _submit_job_worker(self, job: RunJob) -> None:
        worker = (
            self.toolpath_job_pool if job.operation == TOOLPATH_FLEXURE_OPERATION else self.job_pool
        )
        worker.submit(self._execute_job, job.id)

    def enqueue_retry(self, run_id: str) -> RunJob:
        original = self.runs.get(run_id)
        if original.status != "failed":
            raise ValueError("use replay to repeat a successful run")
        contract = self._saved_contract(original)
        if contract.stage_id != stage_for_operation(original.operation).stage_id:
            raise ValueError("saved run uses a retired stage")
        return self.enqueue(self._source_submission(original, contract), retry_of_run_id=run_id)

    def cancel_queued_job(self, job_id: str) -> RunJob:
        with self._job_start_lock:
            if self.jobs.get(job_id).status != "queued":
                raise ValueError("only a queued attempt can be cancelled")
            job = self._update_job(job_id, status="cancelled")
            self.jobs.discard_intent(job_id)
            return job

    def _start_job(self, job_id: str) -> bool:
        with self._job_start_lock:
            if self.jobs.get(job_id).status != "queued":
                return False
            self._update_job(job_id, status="running")
            return True

    def read_job(self, job_id: str) -> RunJob:
        return self.jobs.get(job_id)

    def read_job_payload(
        self,
        job_id: str,
    ) -> tuple[RunJob, Run | None, dict[str, Any] | None]:
        job = self.jobs.get(job_id)
        if job.run_id is None:
            return job, None, None
        run, result = self.read_run_payload(job.run_id)
        return job, run, result

    def read_run_payload(self, run_id: str) -> tuple[Run, dict[str, Any] | None]:
        run = self.runs.get(run_id)
        return run, self._read_result_value(run)

    def _read_result_value(self, run: Run) -> dict[str, Any] | None:
        if run.result_artifact is None:
            return None
        try:
            envelope = json.loads(self.artifacts.get_bytes(run.result_artifact.sha256))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Run {run.id} result artifact is invalid JSON") from error
        if (
            not isinstance(envelope, dict)
            or envelope.get("run_id") != run.id
            or not isinstance(envelope.get("result"), dict)
        ):
            raise ValueError(f"Run {run.id} result artifact has an invalid envelope")
        return envelope["result"]

    @staticmethod
    def _planned_run_id(job_id: str) -> str:
        # Fixed across new attempts to reconcile the crash window between committing
        # an immutable Run and recording the outcome on its asynchronous handle.
        return str(uuid.uuid5(uuid.UUID(job_id), "styrkeanalyse-formal-run-v1"))

    def _job_intent(self, job: RunJob) -> _JobIntent:
        intent = _JobIntent.model_validate_json(self.jobs.get_intent(job.id))
        if intent.operation != job.operation or intent.replay_of_run_id != job.replay_of_run_id:
            raise ValueError("saved intent does not match the job")
        return intent

    def _intent_submission(self, intent: _JobIntent) -> RunSubmission:
        assert intent.submission is not None
        source = self.artifacts.get_bytes(intent.submission.sha256)
        return RunSubmission(
            operation=intent.operation,
            input_file=RunInputFile(
                **intent.submission.model_dump(),
                content_base64=base64.b64encode(source).decode("ascii"),
            ),
            parameters=intent.parameters,
            upstream_run_ids=intent.upstream_run_ids,
        )

    def _recover_jobs(self) -> None:
        for job in self.jobs.interrupted():
            try:
                try:
                    run = self.runs.get(self._planned_run_id(job.id))
                except FileNotFoundError:
                    run = None
                if run is not None:
                    if run.operation != job.operation:
                        raise ValueError("saved outcome does not match the job's operation")
                    if run.status == "succeeded" and self._read_result_value(run) is None:
                        raise ValueError("saved outcome is missing its successful result")
                    self._complete_job(job.id, run)
                    continue
                try:
                    intent = self._job_intent(job)
                except FileNotFoundError:
                    self._fail_job(job.id, "runner restarted before this job completed")
                    continue
                if job.status == "queued":
                    self._submit_job_worker(job)
                    continue
                # The old Docker stage could still be alive. Do not silently run
                # another stage or claim to resume a solver checkpoint. Preserve
                # the source as an immutable failed Run usable by the Retry API.
                reason = "runner restarted during execution; retry from the preserved inputs"
                if intent.replay_of_run_id:
                    original = self.runs.get(intent.replay_of_run_id)
                    submission = self._source_submission(original, self._saved_contract(original))
                    reason += f" or replay the original Run {original.id} with its pinned image"
                else:
                    submission = self._intent_submission(intent)
                run, _ = self.submit(
                    submission,
                    _run_id=self._planned_run_id(job.id),
                    _interrupted_reason=reason,
                )
                self._complete_job(job.id, run)
            except (OSError, ValueError) as error:
                self._fail_job(job.id, f"could not recover saved job: {error}")

    def _execute_job(self, job_id: str) -> None:
        if not self._start_job(job_id):
            return
        try:
            job = self.jobs.get(job_id)
            intent = self._job_intent(job)
            planned = self._planned_run_id(job_id)
            if intent.replay_of_run_id:
                run, _ = self.replay(intent.replay_of_run_id, _run_id=planned)
            else:
                run, _ = self.submit(self._intent_submission(intent), _run_id=planned)
        except Exception as error:
            self._fail_job(job_id, str(error) or type(error).__name__)
            return
        self._complete_job(job_id, run)

    def _complete_job(self, job_id: str, run: Run) -> None:
        if run.status == "succeeded":
            self._update_job(job_id, status="succeeded", run_id=run.id)
        else:
            self._update_job(
                job_id, status="failed", run_id=run.id, error=run.error or "Run failed"
            )
        self.jobs.discard_intent(job_id)

    def _fail_job(self, job_id: str, error: str) -> None:
        self._update_job(job_id, status="failed", error=error[:4000])
        self.jobs.discard_intent(job_id)

    def _update_job(
        self,
        job_id: str,
        *,
        status: str,
        run_id: str | None = None,
        error: str | None = None,
    ) -> RunJob:
        job = self.jobs.get(job_id)
        now = max(datetime.now(timezone.utc), job.updated_at)
        updated = job.model_copy(
            update={
                "status": status,
                "updated_at": now,
                "started_at": now if status == "running" else job.started_at,
                "completed_at": now if status in {"succeeded", "failed", "cancelled"} else None,
                "run_id": run_id if run_id is not None else job.run_id,
                "error": error,
            }
        )
        # Re-validate because model_copy intentionally skips validation.
        updated = RunJob.model_validate(updated.model_dump(mode="python"))
        self.jobs.put(updated)
        return updated

    def _validate_submission(
        self, submission: RunSubmission
    ) -> tuple[bytes, dict[str, Any], AnyIsotropicTensileRequest | None, tuple[Run, ...]]:
        input_bytes = _decode_input(submission.input_file)
        if hashlib.sha256(input_bytes).hexdigest() != submission.input_file.sha256:
            raise ValueError("uploaded file SHA-256 does not match its provenance")
        if len(input_bytes) > MAX_INPUT_BYTES:
            raise ValueError(f"input file exceeds {MAX_INPUT_BYTES // (1024 * 1024)} MB")
        stage_for_operation(submission.operation)
        _validate_input_media_type(submission.operation, submission.input_file.media_type)
        parameters = _json_object(submission.parameters, "parameters")
        if submission.operation == "flexural":
            parameters = validate_flexure_parameters(parameters).model_dump(mode="json")
        if submission.operation == TOOLPATH_FLEXURE_OPERATION:
            if parameters or submission.upstream_run_ids:
                raise ValueError("toolpath flexure inputs must be sealed together in request.json")
            parse_toolpath_job(input_bytes)
        fem_request = None
        if submission.operation == ISOTROPIC_FEM_OPERATION:
            if parameters:
                raise ValueError("all isotropic FEM inputs must be sealed in request.json")
            if submission.upstream_run_ids:
                raise ValueError("isotropic FEM requests cannot depend on upstream Runs")
            try:
                fem_request = parse_isotropic_tensile_request(input_bytes)
            except (UnicodeDecodeError, ValidationError, ValueError) as error:
                raise ValueError(f"invalid isotropic FEM request: {error}") from error
            if canonical_json_bytes(fem_request) != input_bytes:
                raise ValueError("isotropic FEM request.json must use canonical JSON encoding")
        return (
            input_bytes,
            parameters,
            fem_request,
            self._resolve_upstream_runs(submission, input_bytes),
        )

    def submit(
        self,
        submission: RunSubmission,
        *,
        image_reference: str | None = None,
        replay_expected_outputs: tuple[str, ...] | None = None,
        _run_id: str | None = None,
        _interrupted_reason: str | None = None,
    ) -> tuple[Run, dict[str, Any] | None]:
        input_bytes, parameters, fem_request, upstream_runs = self._validate_submission(submission)
        definition = stage_for_operation(submission.operation)
        expected_outputs = definition.expected_outputs
        if replay_expected_outputs is not None:
            accepted_replay_outputs = {
                definition.expected_outputs,
                *definition.replay_output_contracts,
            }
            if replay_expected_outputs not in accepted_replay_outputs:
                raise ValueError("saved Run uses an unsupported stage output contract")
            expected_outputs = replay_expected_outputs
        run_id = _run_id or str(uuid.uuid4())
        source_artifact = self.artifacts.put_bytes(
            input_bytes,
            media_type=submission.input_file.media_type,
        )
        source_name = _source_input_name(submission.operation)
        stage_inputs: list[StageInput] = [
            StageInput(
                name=source_name,
                sha256=source_artifact.sha256,
                size_bytes=source_artifact.size_bytes,
                media_type=source_artifact.media_type,
            )
        ]
        direct_inputs: list[ArtifactReference] = [source_artifact]
        input_payloads: dict[str, bytes] = {source_artifact.sha256: input_bytes}

        if submission.operation == "campaign":
            upstream_manifest_bytes = self._campaign_upstream_manifest(upstream_runs)
            upstream_manifest_artifact = self.artifacts.put_bytes(
                upstream_manifest_bytes,
                media_type="application/vnd.styrkeanalyse.upstream-results+json",
            )
            stage_inputs.append(
                StageInput(
                    name="upstream-results.json",
                    sha256=upstream_manifest_artifact.sha256,
                    size_bytes=upstream_manifest_artifact.size_bytes,
                    media_type=upstream_manifest_artifact.media_type,
                )
            )
            direct_inputs.append(upstream_manifest_artifact)
            input_payloads[upstream_manifest_artifact.sha256] = upstream_manifest_bytes

        stage_parameters = (
            {}
            if fem_request is not None
            else {**parameters, "_source_filename": submission.input_file.filename}
        )
        direct_input_tuple = tuple(direct_inputs)
        run_inputs = _unique_artifacts(
            (
                *direct_input_tuple,
                *(
                    reference
                    for parent in upstream_runs
                    for reference in (*parent.input_artifacts, *parent.output_artifacts)
                ),
            )
        )
        started_before_inspect = datetime.now(timezone.utc)
        try:
            if _interrupted_reason is not None:
                # Record recovery from sealed inputs, without claiming an image ran.
                raise ValueError(_interrupted_reason)
            image = self.executor.inspect_image(image_reference or definition.image_reference)
            _validate_formal_image(image)
        except Exception as error:
            failed_contract = StageContract(
                schema_version=1,
                run_id=run_id,
                stage_id=definition.stage_id,
                operation=submission.operation,
                inputs=tuple(stage_inputs),
                parameters=stage_parameters,
                expected_outputs=expected_outputs,
            )
            spec_artifact = self.artifacts.put_bytes(
                canonical_contract_bytes(failed_contract),
                media_type="application/vnd.styrkeanalyse.stage-contract+json",
            )
            run = Run(
                id=run_id,
                created_at=started_before_inspect,
                operation=submission.operation,
                status="failed",
                spec_artifact=spec_artifact,
                input_artifacts=run_inputs,
                output_artifacts=(),
                result_artifact=None,
                stages=(),
                upstream_run_ids=submission.upstream_run_ids,
                error=_bounded_error(str(error).encode("utf-8", errors="replace")),
            )
            self.runs.create(run)
            return run, None

        contract = StageContract(
            schema_version=2,
            run_id=run_id,
            stage_id=definition.stage_id,
            operation=submission.operation,
            image_reference=image.reference,
            image_digest=image.digest,
            base_image_reference=image.base_image_reference,
            dependency_lock_sha256=image.dependency_lock_sha256,
            git_commit=image.git_commit,
            git_dirty=image.git_dirty,
            entrypoint=definition.command,
            mpi_ranks=definition.mpi_ranks,
            omp_threads=definition.omp_threads,
            openblas_threads=definition.openblas_threads,
            cpu_count=definition.cpu_count,
            memory_limit_bytes=definition.memory_limit_bytes,
            inputs=tuple(stage_inputs),
            parameters=stage_parameters,
            expected_outputs=expected_outputs,
            **(
                {
                    "solver_name": "DOLFINx",
                    "solver_version": "0.11.0.post0",
                    "mesh_parameters": fem_request.mesh.model_dump(mode="json"),
                    "material_profile_id": fem_request.material.profile_id,
                    "material_profile_sha256": model_sha256(fem_request.material),
                    "boundary_condition_set_id": fem_request.boundary_conditions.set_id,
                    "boundary_condition_set_sha256": model_sha256(fem_request.boundary_conditions),
                }
                if fem_request is not None
                else {}
            ),
        )
        contract_bytes = canonical_contract_bytes(contract)
        spec_artifact = self.artifacts.put_bytes(
            contract_bytes,
            media_type="application/vnd.styrkeanalyse.stage-contract+json",
        )

        execution = self.executor.execute(
            contract_bytes,
            input_payloads,
            image.digest,
            definition,
        )
        outputs: list[ArtifactReference] = []
        result_artifact: ArtifactReference | None = None
        result_value: dict[str, Any] | None = None
        if execution.success:
            output_bytes = execution.outputs.get("result.json")
            if output_bytes is None:
                execution = _replace_execution_failure(execution, "stage omitted result.json")
            else:
                try:
                    result_payload = json.loads(output_bytes)
                    if (
                        not isinstance(result_payload, dict)
                        or result_payload.get("schema_version") != 1
                        or result_payload.get("run_id") != run_id
                        or not isinstance(result_payload.get("result"), dict)
                    ):
                        raise ValueError("stage result has an invalid envelope")
                    if submission.operation == "flexural":
                        scientific = result_payload["result"]
                        if (
                            scientific.get("schema_version") != 1
                            or scientific.get("operation") != "flexural"
                            or scientific.get("raw_sha256") != source_artifact.sha256
                            or scientific.get("metadata") != parameters
                        ):
                            raise ValueError("flexural stage result does not match its inputs")
                    provenance_bytes = execution.outputs.get("provenance.json")
                    if provenance_bytes is None:
                        raise ValueError("stage omitted provenance.json")
                    if set(execution.outputs) != set(contract.expected_outputs):
                        raise ValueError("stage outputs do not match the immutable contract")
                    stage_provenance = StageProvenance.model_validate_json(provenance_bytes)
                    expected_inputs = [
                        {
                            "name": item.name,
                            "sha256": item.sha256,
                            "size_bytes": item.size_bytes,
                            "media_type": item.media_type,
                        }
                        for item in contract.inputs
                    ]
                    output_media_types = _output_media_types(submission.operation)
                    if submission.operation == TOOLPATH_FLEXURE_OPERATION:
                        _validate_toolpath_result(
                            result_payload["result"], input_bytes, execution.outputs
                        )
                    expected_manifest_outputs = [
                        {
                            "name": name,
                            "sha256": hashlib.sha256(execution.outputs[name]).hexdigest(),
                            "size_bytes": len(execution.outputs[name]),
                            "media_type": output_media_types[name],
                        }
                        for name in sorted(set(contract.expected_outputs) - {"provenance.json"})
                    ]
                    if (
                        stage_provenance.run_id != run_id
                        or stage_provenance.stage_id != contract.stage_id
                        or stage_provenance.operation != contract.operation
                        or stage_provenance.image_reference != contract.image_reference
                        or stage_provenance.image_digest != contract.image_digest
                        or stage_provenance.base_image_reference != contract.base_image_reference
                        or stage_provenance.dependency_lock_sha256
                        != contract.dependency_lock_sha256
                        or stage_provenance.contract_sha256 != spec_artifact.sha256
                        or stage_provenance.entrypoint != contract.entrypoint
                        or stage_provenance.git_commit != contract.git_commit
                        or stage_provenance.git_dirty != contract.git_dirty
                        or stage_provenance.solver_name != contract.solver_name
                        or stage_provenance.solver_version != contract.solver_version
                        or (
                            contract.mesh_sha256 is not None
                            and stage_provenance.mesh_sha256 != contract.mesh_sha256
                        )
                        or stage_provenance.mesh_parameters != contract.mesh_parameters
                        or stage_provenance.material_profile_id != contract.material_profile_id
                        or stage_provenance.material_profile_sha256
                        != contract.material_profile_sha256
                        or stage_provenance.boundary_condition_set_id
                        != contract.boundary_condition_set_id
                        or stage_provenance.boundary_condition_set_sha256
                        != contract.boundary_condition_set_sha256
                        or stage_provenance.mpi_ranks != contract.mpi_ranks
                        or stage_provenance.omp_threads != contract.omp_threads
                        or stage_provenance.openblas_threads != contract.openblas_threads
                        or stage_provenance.cpu_count != contract.cpu_count
                        or stage_provenance.memory_limit_bytes != contract.memory_limit_bytes
                        or [item.model_dump(mode="json") for item in stage_provenance.inputs]
                        != expected_inputs
                        or [item.model_dump(mode="json") for item in stage_provenance.outputs]
                        != expected_manifest_outputs
                        or not {"python", "pydantic"}.issubset(stage_provenance.runtime_versions)
                        or not (
                            execution.started_at
                            <= stage_provenance.started_at
                            <= stage_provenance.completed_at
                            <= execution.completed_at
                        )
                    ):
                        raise ValueError(
                            "stage provenance does not match its immutable contract, image, "
                            "or artifacts"
                        )
                    if submission.operation == ISOTROPIC_FEM_OPERATION:
                        _validate_isotropic_fem_outputs(
                            result_payload,
                            fem_request,
                            contract,
                            execution.outputs,
                            stage_provenance,
                        )
                except (
                    UnicodeDecodeError,
                    json.JSONDecodeError,
                    ValidationError,
                    ValueError,
                ) as error:
                    execution = _replace_execution_failure(execution, str(error))
                else:
                    output_artifacts: dict[str, ArtifactReference] = {}
                    for name, content in execution.outputs.items():
                        media_type = (
                            "application/vnd.styrkeanalyse.stage-provenance+json"
                            if name == "provenance.json"
                            else output_media_types[name]
                        )
                        output_artifacts[name] = self.artifacts.put_bytes(
                            content,
                            media_type=media_type,
                        )
                    result_artifact = output_artifacts["result.json"]
                    ordered_names = ["result.json"]
                    ordered_names.extend(
                        sorted(set(output_artifacts) - {"result.json", "provenance.json"})
                    )
                    ordered_names.append("provenance.json")
                    outputs.extend(output_artifacts[name] for name in ordered_names)
                    result_value = result_payload["result"]

        logs = _logs_bytes(execution.stdout, execution.stderr)
        log_artifact = (
            self.artifacts.put_bytes(logs, media_type="text/plain; charset=utf-8") if logs else None
        )
        if log_artifact is not None:
            outputs.append(log_artifact)
        stage = StageRecord(
            provenance_schema_version=contract.schema_version,
            stage_id=definition.stage_id,
            operation=submission.operation,
            status="succeeded" if execution.success else "failed",
            image_digest=image.digest,
            image_reference=contract.image_reference,
            base_image_reference=contract.base_image_reference,
            dependency_lock_sha256=contract.dependency_lock_sha256,
            command=definition.command,
            input_artifacts=(spec_artifact, *direct_input_tuple),
            output_artifacts=tuple(artifact for artifact in outputs if artifact != log_artifact),
            started_at=execution.started_at,
            completed_at=execution.completed_at,
            duration_ms=max(
                0, round((execution.completed_at - execution.started_at).total_seconds() * 1000)
            ),
            git_commit=image.git_commit,
            git_dirty=image.git_dirty,
            cpu_count=definition.cpu_count,
            memory_limit_bytes=definition.memory_limit_bytes,
            mpi_ranks=definition.mpi_ranks,
            omp_threads=definition.omp_threads,
            openblas_threads=definition.openblas_threads,
        )
        run = Run(
            schema_version=contract.schema_version,
            id=run_id,
            created_at=execution.completed_at,
            operation=submission.operation,
            status="succeeded" if execution.success else "failed",
            spec_artifact=spec_artifact,
            input_artifacts=run_inputs,
            output_artifacts=tuple(outputs),
            result_artifact=result_artifact,
            stages=(stage,),
            upstream_run_ids=submission.upstream_run_ids,
            error=execution.error,
        )
        self.runs.create(run)
        return run, result_value

    def replay(
        self, run_id: str, *, _run_id: str | None = None
    ) -> tuple[Run, dict[str, Any] | None]:
        original = self.runs.get(run_id)
        if original.status != "succeeded" or not original.stages:
            raise ValueError("only successful Runs can be replayed")
        contract = self._saved_contract(original)
        original_stage = original.stages[0]
        definition = stage_for_operation(contract.operation)
        if (
            contract.stage_id != original_stage.stage_id
            or contract.operation != original_stage.operation
            or contract.image_digest != original_stage.image_digest
            or (
                contract.image_reference is not None
                and original_stage.image_reference is not None
                and contract.image_reference != original_stage.image_reference
            )
            or contract.expected_outputs
            not in {definition.expected_outputs, *definition.replay_output_contracts}
        ):
            raise ValueError("saved Run stage contract does not match its approved immutable stage")
        return self.submit(
            self._source_submission(original, contract),
            image_reference=original.stages[0].image_reference or original.stages[0].image_digest,
            replay_expected_outputs=contract.expected_outputs,
            _run_id=_run_id,
        )

    def _saved_contract(self, original: Run) -> StageContract:
        try:
            contract = StageContract.model_validate_json(
                self.artifacts.get_bytes(original.spec_artifact.sha256)
            )
        except (FileNotFoundError, ValidationError, ValueError) as error:
            raise ValueError(f"saved run {original.id} has an unreadable stage contract") from error
        if contract.run_id != original.id or contract.operation != original.operation:
            raise ValueError("saved run stage contract does not match its immutable record")
        return contract

    def _source_submission(self, original: Run, contract: StageContract) -> RunSubmission:
        source_name = _source_input_name(contract.operation)
        input_info = next((item for item in contract.inputs if item.name == source_name), None)
        if input_info is None:
            raise ValueError("saved Run stage contract has no replayable source input")
        source_bytes = self.artifacts.get_bytes(input_info.sha256)
        parameters = dict(contract.parameters)
        filename = parameters.pop("_source_filename", "input.csv")
        return RunSubmission(
            operation=contract.operation,
            input_file=RunInputFile(
                filename=filename,
                media_type=input_info.media_type,
                sha256=input_info.sha256,
                content_base64=base64.b64encode(source_bytes).decode("ascii"),
            ),
            parameters=parameters,
            upstream_run_ids=original.upstream_run_ids,
        )

    def read_run(self, run_id: str) -> Run:
        return self.runs.get(run_id)

    def read_artifact(self, digest: str) -> bytes:
        return self.artifacts.get_bytes(digest)

    def _campaign_upstream_manifest(self, parents: tuple[Run, ...]) -> bytes:
        runs: dict[str, dict[str, Any]] = {}
        for parent in parents:
            if parent.result_artifact is None:
                raise ValueError(f"upstream Run {parent.id} has no immutable result artifact")
            try:
                payload = json.loads(self.artifacts.get_bytes(parent.result_artifact.sha256))
            except (FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError(
                    f"upstream Run {parent.id} result artifact could not be read"
                ) from error
            if (
                not isinstance(payload, dict)
                or payload.get("schema_version") != 1
                or payload.get("run_id") != parent.id
                or not isinstance(payload.get("result"), dict)
            ):
                raise ValueError(f"upstream Run {parent.id} result envelope is invalid")
            specimen_reduction = payload["result"].get("specimen_reduction")
            if not isinstance(specimen_reduction, dict):
                raise ValueError(f"upstream Run {parent.id} result omitted specimen_reduction")
            runs[parent.id] = {
                "result_artifact_sha256": parent.result_artifact.sha256,
                "specimen_reduction": specimen_reduction,
            }
        return (
            json.dumps(
                {"schema_version": 1, "runs": runs},
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
            + b"\n"
        )

    def _resolve_upstream_runs(
        self,
        submission: RunSubmission,
        input_bytes: bytes,
    ) -> tuple[Run, ...]:
        linked_run_ids: set[str] = set()
        workspace: dict[str, Any] | None = None
        if submission.operation == "campaign":
            try:
                workspace = json.loads(input_bytes)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("campaign input must be a JSON study workspace") from error
            if not isinstance(workspace, dict):
                raise ValueError("campaign input must be a JSON study workspace")
            try:
                if workspace.get("version") == 2:
                    workspace = migrate_workspace_v2_to_v3(workspace)
                else:
                    StudyWorkspaceV3.model_validate(workspace)
            except (ValidationError, ValueError) as error:
                raise ValueError(f"invalid campaign workspace: {error}") from error
            specimens = workspace.get("specimens", [])
            if not isinstance(specimens, list):
                raise ValueError("campaign specimens must be a list")
            for specimen in specimens:
                if not isinstance(specimen, dict):
                    raise ValueError("campaign specimen must be an object")
                test_runs = specimen.get("test_runs", [])
                if not isinstance(test_runs, list):
                    raise ValueError("specimen test_runs must be a list")
                for test_run in test_runs:
                    if not isinstance(test_run, dict):
                        raise ValueError("specimen test run must be an object")
                    if test_run.get("primary_for_reduction") and test_run.get("run_id"):
                        if not isinstance(test_run["run_id"], str):
                            raise ValueError("linked specimen Run IDs must be strings")
                        linked_run_ids.add(test_run["run_id"])
            if linked_run_ids != set(submission.upstream_run_ids):
                raise ValueError("campaign upstream runs must match its linked specimen Runs")
        elif submission.upstream_run_ids:
            raise ValueError(f"{submission.operation} Runs cannot depend on upstream Runs")

        resolved: list[Run] = []
        for upstream_id in submission.upstream_run_ids:
            try:
                parent = self.runs.get(upstream_id)
            except FileNotFoundError as error:
                raise ValueError(f"upstream Run {upstream_id} was not found") from error
            if parent.status != "succeeded" or parent.operation != "tensile":
                raise ValueError(f"upstream Run {upstream_id} is not a successful tensile Run")
            resolved.append(parent)
        if workspace is not None:
            self._validate_campaign_run_links(workspace, resolved)
        return tuple(resolved)

    def _validate_campaign_run_links(self, workspace: dict[str, Any], parents: list[Run]) -> None:
        parent_by_id = {parent.id: parent for parent in parents}
        for specimen in workspace.get("specimens", []):
            if not isinstance(specimen, dict):
                raise ValueError("campaign specimen must be an object")
            geometry = specimen.get("geometry") or {}
            if not isinstance(geometry, dict):
                raise ValueError("linked specimen geometry must be an object")
            for test_run in specimen.get("test_runs", []):
                if not isinstance(test_run, dict):
                    raise ValueError("specimen test run must be an object")
                if not test_run.get("primary_for_reduction") or not test_run.get("run_id"):
                    continue
                input_file = test_run.get("input_file")
                if not isinstance(input_file, dict):
                    raise ValueError("linked test run requires input-file provenance")
                parent = parent_by_id[test_run["run_id"]]
                try:
                    contract = StageContract.model_validate_json(
                        self.artifacts.get_bytes(parent.spec_artifact.sha256)
                    )
                    parent_result = json.loads(
                        self.artifacts.get_bytes(parent.result_artifact.sha256)
                    )["result"]
                except (FileNotFoundError, KeyError, ValidationError, ValueError) as error:
                    raise ValueError(
                        f"linked Run {parent.id} has incomplete immutable artifacts"
                    ) from error
                parameters = contract.parameters
                if (
                    len(contract.inputs) != 1
                    or input_file.get("sha256") != contract.inputs[0].sha256
                ):
                    raise ValueError(f"specimen input file does not match linked Run {parent.id}")
                if test_run.get("result") != parent_result.get("analysis"):
                    raise ValueError(f"specimen result does not match linked Run {parent.id}")
                setting_pairs = {
                    "forceColumn": "force_column",
                    "displacementColumn": "displacement_column",
                    "forceUnit": "force_unit",
                    "displacementUnit": "displacement_unit",
                    "decimalSeparator": "decimal_separator",
                    "tensionDirection": "tension_direction",
                }
                settings = test_run.get("settings") or {}
                if not isinstance(settings, dict):
                    raise ValueError("linked test-run settings must be an object")
                if any(
                    settings.get(saved) != parameters.get(source)
                    for saved, source in setting_pairs.items()
                ):
                    raise ValueError(f"specimen settings do not match linked Run {parent.id}")
                dimension_pairs = {
                    "width_mm": "width_mm",
                    "thickness_mm": "thickness_mm",
                    "gauge_length_mm": "gauge_length_mm",
                }
                if any(
                    geometry.get(saved) != parameters.get(source)
                    for saved, source in dimension_pairs.items()
                ):
                    raise ValueError(f"specimen dimensions do not match linked Run {parent.id}")
                if specimen.get("id") != parameters.get("specimen_id"):
                    raise ValueError(f"specimen identity does not match linked Run {parent.id}")
                if test_run.get("sensor_source") != parameters.get("sensor_source"):
                    raise ValueError(f"sensor source does not match linked Run {parent.id}")
                correction = test_run.get("compliance_correction") or {}
                recorded_correction = parameters.get("compliance_correction") or {}
                if not isinstance(correction, dict) or not isinstance(recorded_correction, dict):
                    raise ValueError("linked compliance correction must be an object")
                for key in ("method", "compliance_mm_per_n", "calibration_source"):
                    if correction.get(key) != recorded_correction.get(key):
                        raise ValueError(
                            f"compliance metadata does not match linked Run {parent.id}"
                        )


def _validate_formal_image(image: StageImage) -> None:
    if (
        not isinstance(image.git_commit, str)
        or re.fullmatch(r"[0-9a-f]{40}", image.git_commit) is None
    ):
        raise ValueError("formal stage image must record a lowercase 40-character Git commit")
    if image.git_dirty is not False:
        raise ValueError("formal stage image must be built from a clean Git checkout")
    if re.fullmatch(r"sha256:[0-9a-f]{64}", image.digest) is None:
        raise ValueError("formal stage image must have an immutable local sha256 image ID")
    if not image.reference or any(character.isspace() for character in image.reference):
        raise ValueError("formal stage image must have an immutable resolved reference")
    if (
        not isinstance(image.base_image_reference, str)
        or re.search(r"@sha256:[0-9a-f]{64}$", image.base_image_reference) is None
    ):
        raise ValueError("formal stage image must record a digest-pinned base image")
    if (
        not isinstance(image.dependency_lock_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", image.dependency_lock_sha256) is None
    ):
        raise ValueError("formal stage image must record a dependency-lock hash")


def _decode_input(source: RunInputFile) -> bytes:
    try:
        content = base64.b64decode(source.content_base64, validate=True)
    except (ValueError, TypeError) as error:
        raise ValueError("content_base64 must contain valid base64") from error
    return content


def _validate_input_media_type(operation: str, media_type: str) -> None:
    if operation in {"tensile", "flexural"} and media_type not in {
        "text/csv",
        "text/tab-separated-values",
        "application/vnd.ms-excel",
    }:
        raise ValueError(f"{operation} input must be a CSV or tab-separated file")
    if operation == "campaign" and media_type not in {
        "application/json",
        "application/vnd.styrkeanalyse.study+json",
    }:
        raise ValueError("campaign input must be a JSON study workspace")
    if operation == TOOLPATH_FLEXURE_OPERATION and media_type != TOOLPATH_FLEXURE_REQUEST_MEDIA:
        raise ValueError("toolpath flexure expects a paired G-code request")
    if operation == ISOTROPIC_FEM_OPERATION and media_type != (
        "application/vnd.styrkeanalyse.fem-request+json"
    ):
        raise ValueError("fdm-l2-isotropic input must be a canonical FEM request JSON file")


def _source_input_name(operation: str) -> str:
    if operation in {"tensile", "flexural"}:
        return "source.csv"
    if operation in {ISOTROPIC_FEM_OPERATION, TOOLPATH_FLEXURE_OPERATION}:
        return "request.json"
    return "workspace.json"


def _output_media_types(operation: str) -> dict[str, str]:
    if operation == ISOTROPIC_FEM_OPERATION:
        return _ISOTROPIC_FEM_MEDIA_TYPES
    if operation == TOOLPATH_FLEXURE_OPERATION:
        return TOOLPATH_FLEXURE_OUTPUT_MEDIA
    return {"result.json": "application/vnd.styrkeanalyse.experimental-reduction+json"}


def _validate_toolpath_result(
    result: dict[str, Any], source: bytes, outputs: dict[str, bytes]
) -> None:
    replay_bytes = outputs.get("replay.json", b"")
    if not replay_bytes or len(replay_bytes) > MAX_INPUT_BYTES:
        raise ValueError("toolpath stage replay is missing or oversized")
    if (
        result.get("operation") != TOOLPATH_FLEXURE_OPERATION
        or result.get("source_sha256") != hashlib.sha256(source).hexdigest()
        or result.get("replay_sha256") != hashlib.sha256(replay_bytes).hexdigest()
    ):
        raise ValueError("toolpath stage result is not linked to the paired request and replay")

    def as_object(value: Any, label: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError(f"{label} must be a JSON object")
        return value

    summary = as_object(result.get("summary"), "toolpath summary")
    replay = as_object(json.loads(replay_bytes), "toolpath replay")
    if (
        summary.get("geometry_mode") != "toolpath_occupancy"
        or summary.get("status") != "simulation_only_not_material_validated"
        or "failure_prediction" not in summary
        or summary["failure_prediction"] is not None
        or replay.get("schema_version") != 1
        or replay.get("geometry_mode") != "toolpath_occupancy"
    ):
        raise ValueError("toolpath stage returned an unsupported model or replay status")
    request = parse_toolpath_job(source)
    summary_cases = as_object(summary.get("cases"), "toolpath summary cases")
    replay_cases = as_object(replay.get("cases"), "toolpath replay cases")
    if "model_evidence" in replay:
        model = as_object(json.loads(request.material_request_json), "material request")
        assumptions = as_object(replay["model_evidence"], "simulation evidence")
        source_label = model.get("material_source")
        if (
            not isinstance(source_label, str)
            or assumptions.get("research_only") is not True
            or source_label.strip() != assumptions.get("source")
            or assumptions.get("source") != summary.get("material_source")
            or assumptions.get("elastic_constants") != model.get("material")
            or assumptions.get("calculix_version") != summary.get("calculix_version")
            or assumptions.get("voxel_mm") != request.voxel_pitch_mm
            or assumptions.get("fe_cell_edges_mm") != request.fe_pitch_mm
            or assumptions.get("gcode_sha256")
            != {"flat": request.flat.sha256, "upright": request.upright.sha256}
        ):
            raise ValueError("toolpath replay assumptions do not match the paired request")
    for direction, file in (("flat", request.flat), ("upright", request.upright)):
        case = as_object(summary_cases.get(direction), direction)
        run_case = as_object(replay_cases.get(direction), direction)
        evidence = as_object(case.get("geometry_evidence"), "G-code evidence")
        if (
            evidence.get("gcode_sha256") != file.sha256
            or evidence.get("voxel_mm") != request.voxel_pitch_mm
            or evidence.get("fe_cell_edges_mm") != request.fe_pitch_mm
            or case.get("reference_force_n") != run_case.get("reference_force_n")
            or type(case.get("reference_force_n")) not in (int, float)
            or not 0 < case["reference_force_n"] <= 1e12
        ):
            raise ValueError(
                f"{direction} toolpath replay does not verify against its sealed input"
            )


def _validate_isotropic_fem_outputs(
    result_payload: dict[str, Any],
    request: AnyIsotropicTensileRequest | None,
    contract: StageContract,
    outputs: dict[str, bytes],
    provenance: StageProvenance,
) -> None:
    if request is None:
        raise ValueError("isotropic FEM request was not validated by the runner")
    if result_payload.get("stage_id") != ISOTROPIC_FEM_OPERATION:
        raise ValueError("isotropic FEM result has an unexpected stage identity")
    if result_payload.get("specimen") != request.specimen.model_dump(mode="json"):
        raise ValueError("isotropic FEM result specimen does not match request.json")
    if isinstance(request, D638IsotropicTensileRequest):
        expected_geometry = d638_geometry_metadata(
            request.specimen.specimen_type,
            request.specimen.thickness_mm,
        )
        if result_payload.get("geometry_source") != expected_geometry:
            raise ValueError("ASTM D638 result geometry source does not match the checked catalog")

    material = result_payload.get("material")
    if (
        not isinstance(material, dict)
        or any(
            material.get(key) != value
            for key, value in request.material.model_dump(mode="json").items()
        )
        or material.get("sha256") != model_sha256(request.material)
    ):
        raise ValueError("isotropic FEM result material does not match request.json")

    boundary_conditions = result_payload.get("boundary_conditions")
    if (
        not isinstance(boundary_conditions, dict)
        or any(
            boundary_conditions.get(key) != value
            for key, value in request.boundary_conditions.model_dump(mode="json").items()
        )
        or boundary_conditions.get("sha256") != model_sha256(request.boundary_conditions)
    ):
        raise ValueError("isotropic FEM result boundary conditions do not match request.json")

    mesh = result_payload.get("mesh")
    mesh_digest = hashlib.sha256(outputs["mesh.msh"]).hexdigest()
    if (
        not isinstance(mesh, dict)
        or any(
            mesh.get(key) != value for key, value in request.mesh.model_dump(mode="json").items()
        )
        or mesh.get("sha256") != mesh_digest
        or not isinstance(mesh.get("cell_count"), int)
        or mesh["cell_count"] <= 0
    ):
        raise ValueError("isotropic FEM result mesh metadata does not match mesh.msh")
    if (
        provenance.mesh_sha256 != mesh_digest
        or provenance.mesh_parameters != request.mesh.model_dump(mode="json")
        or contract.mesh_parameters != request.mesh.model_dump(mode="json")
    ):
        raise ValueError("isotropic FEM mesh provenance does not match the generated mesh")

    solver = result_payload.get("solver_metadata")
    if (
        not isinstance(solver, dict)
        or solver.get("name") != contract.solver_name
        or solver.get("version") != contract.solver_version
        or solver.get("runtime_versions") != provenance.runtime_versions
        or provenance.runtime_versions.get("dolfinx") != contract.solver_version
    ):
        raise ValueError("isotropic FEM solver metadata does not match its contract")

    fields = result_payload.get("fields")
    expected_fields = {
        "displacement": "fields.xdmf:/displacement_mm",
        "cauchy_stress": "fields.xdmf:/cauchy_stress_mpa",
        "von_mises_stress": "fields.xdmf:/von_mises_stress_mpa",
    }
    if fields != expected_fields:
        raise ValueError("isotropic FEM result does not identify its field datasets")

    artifact_manifest = result_payload.get("artifacts")
    expected_artifact_names = set(contract.expected_outputs) - {"result.json", "provenance.json"}
    required_artifacts = {"mesh.msh", "fields.xdmf", "fields.h5"}
    if frozenset(expected_artifact_names) not in {
        frozenset(required_artifacts),
        frozenset(required_artifacts | {"field-preview.json"}),
    }:
        raise ValueError("isotropic FEM contract has an unsupported artifact set")
    if not isinstance(artifact_manifest, dict) or set(artifact_manifest) != expected_artifact_names:
        raise ValueError("isotropic FEM result has an incomplete field artifact manifest")
    for name in sorted(expected_artifact_names):
        record = artifact_manifest[name]
        content = outputs[name]
        if (
            not isinstance(record, dict)
            or record.get("sha256") != hashlib.sha256(content).hexdigest()
            or record.get("size_bytes") != len(content)
            or record.get("media_type") != _ISOTROPIC_FEM_MEDIA_TYPES[name]
        ):
            raise ValueError(f"isotropic FEM result manifest does not match {name}")

    if "field-preview.json" in expected_artifact_names:
        from fdm_strength.fem_preview import validate_surface_field_preview

        validate_surface_field_preview(
            outputs["field-preview.json"],
            mesh_sha256=mesh_digest,
            cell_count=mesh["cell_count"],
        )

    result = result_payload["result"]
    required_scalar_results = (
        "reaction_force_n",
        "imposed_force_n",
        "measured_axial_displacement_mm",
        "nominal_stress_mpa",
        "nominal_strain",
        "volume_average_axial_stress_mpa",
        "peak_von_mises_stress_mpa",
        "axial_stress_uniformity_relative_range",
        "strain_energy_n_mm",
    )
    if any(
        isinstance(result.get(key), bool)
        or not isinstance(result.get(key), (int, float))
        or not math.isfinite(result[key])
        for key in required_scalar_results
    ):
        raise ValueError("isotropic FEM result is missing finite scalar results")


def _json_object(value: dict[str, Any], label: str) -> dict[str, Any]:
    try:
        return json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must contain finite JSON values") from error


def _unique_artifacts(artifacts: tuple[ArtifactReference, ...]) -> tuple[ArtifactReference, ...]:
    by_digest: dict[str, ArtifactReference] = {}
    for artifact in artifacts:
        by_digest.setdefault(artifact.sha256, artifact)
    return tuple(by_digest.values())


def _logs_bytes(stdout: bytes, stderr: bytes) -> bytes:
    parts = []
    if stdout:
        parts.append(b"--- stdout ---\n" + stdout)
    if stderr:
        parts.append(b"--- stderr ---\n" + stderr)
    return b"\n".join(parts)


def _bounded_error(content: bytes) -> str:
    return content.decode("utf-8", errors="replace")[:4000] or "stage failed without details"


def _replace_execution_failure(execution: StageExecution, error: str) -> StageExecution:
    return StageExecution(
        success=False,
        outputs={},
        stdout=execution.stdout,
        stderr=execution.stderr,
        started_at=execution.started_at,
        completed_at=execution.completed_at,
        error=error[:4000],
    )


def _make_tar(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for directory in ("in/", "out/"):
            info = tarfile.TarInfo(directory)
            info.type = tarfile.DIRTYPE
            info.mode = 0o770
            info.uid = 10001
            info.gid = 10001
            archive.addfile(info)
        for name, content in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            info.mode = 0o444 if name == "run.json" else 0o400
            info.uid = 10001
            info.gid = 10001
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def _send_archive_to_work(
    client: Any, container: Any, archive: bytes, timeout_seconds: int
) -> None:
    transfer_command = (
        "python",
        "-c",
        "import sys,tarfile; "
        "archive=tarfile.open(fileobj=sys.stdin.buffer, mode='r|'); "
        "archive.extractall('/work', filter='data')",
    )
    created = client.api.exec_create(
        container.id,
        transfer_command,
        stdin=True,
        stdout=False,
        stderr=False,
        tty=False,
        user="10001:10001",
        workdir="/work",
    )
    transfer_socket = client.api.exec_start(created["Id"], tty=False, socket=True)
    set_timeout = getattr(transfer_socket, "settimeout", None)
    if callable(set_timeout):
        set_timeout(timeout_seconds)
    timer = threading.Timer(timeout_seconds, _kill_container, args=(container,))
    timer.daemon = True
    timer.start()
    try:
        sendall = getattr(transfer_socket, "sendall", None)
        raw_socket = None
        if not callable(sendall):
            # docker-py returns a read-only SocketIO wrapper for Unix socket
            # exec streams, even though the wrapped socket is duplex.
            raw_socket = getattr(transfer_socket, "_sock", None)
            sendall = getattr(raw_socket, "sendall", None)
        if callable(sendall):
            sendall(archive)
        else:
            write = getattr(transfer_socket, "write", None)
            if not callable(write):
                raise TypeError("Docker input stream does not support writing")
            remaining = memoryview(archive)
            while remaining:
                written = write(remaining)
                if not isinstance(written, int) or written <= 0:
                    raise OSError("Docker input stream stopped accepting stage files")
                remaining = remaining[written:]
        shutdown = getattr(transfer_socket, "shutdown", None)
        if not callable(shutdown):
            shutdown = getattr(raw_socket, "shutdown", None)
        if callable(shutdown):
            try:
                shutdown(socket.SHUT_WR)
            except (OSError, NotImplementedError):
                pass
    finally:
        try:
            transfer_socket.close()
        except OSError:
            pass
        timer.cancel()
    deadline = time.monotonic() + timeout_seconds
    while True:
        status = client.api.exec_inspect(created["Id"])
        if not status.get("Running"):
            exit_code = status.get("ExitCode")
            break
        if time.monotonic() >= deadline:
            raise TimeoutError(f"stage input transfer exceeded {timeout_seconds} seconds")
        time.sleep(0.05)
    if exit_code != 0:
        raise RuntimeError(f"stage input archive transfer failed with exit code {exit_code}")


def _read_stage_outputs(
    client: Any,
    container: Any,
    output_names: tuple[str, ...],
    timeout_seconds: int,
    max_output_bytes: int,
) -> dict[str, bytes]:
    names_literal = repr(output_names)
    export_command = (
        "python",
        "-c",
        "import sys,tarfile; "
        "archive=tarfile.open(fileobj=sys.stdout.buffer, mode='w|'); "
        f"[archive.add('/work/out/'+name, arcname=name, recursive=False) "
        f"for name in {names_literal}]; "
        "archive.close()",
    )
    created = client.api.exec_create(
        container.id,
        export_command,
        stdin=False,
        stdout=True,
        stderr=True,
        tty=False,
        user="10001:10001",
        workdir="/work",
    )
    timer = threading.Timer(timeout_seconds, _kill_container, args=(container,))
    timer.daemon = True
    timer.start()
    stdout = bytearray()
    stderr = bytearray()
    try:
        stream = client.api.exec_start(created["Id"], tty=False, stream=True, demux=True)
        for output, error in stream:
            if output:
                stdout.extend(output)
                if len(stdout) > max_output_bytes:
                    raise ValueError(
                        f"stage outputs exceed configured limit of {max_output_bytes} bytes"
                    )
            if error:
                stderr.extend(error)
                if len(stderr) > 16_000:
                    del stderr[16_000:]
    finally:
        timer.cancel()
        try:
            stream.close()
        except (UnboundLocalError, AttributeError, OSError):
            pass
    status = client.api.exec_inspect(created["Id"])
    exit_code = status.get("ExitCode")
    if exit_code != 0:
        details = bytes(stderr).decode("utf-8", errors="replace")
        message = f"stage output export failed with exit code {exit_code}: {details[:2000]}"
        raise RuntimeError(message)
    try:
        with tarfile.open(fileobj=io.BytesIO(stdout), mode="r:*") as archive:
            members = archive.getmembers()
            if {member.name for member in members} != set(output_names):
                raise ValueError("stage output archive does not match its declared outputs")
            outputs: dict[str, bytes] = {}
            for member in members:
                if not member.isfile():
                    raise ValueError(f"stage output {member.name} is not a regular file")
                content = archive.extractfile(member)
                if content is None:
                    raise ValueError(f"stage output {member.name} could not be read")
                outputs[member.name] = content.read()
    except tarfile.TarError as error:
        raise ValueError("stage output archive is invalid") from error
    return outputs


def _contract_input_name(contract_bytes: bytes, digest: str) -> str:
    contract = StageContract.model_validate_json(contract_bytes)
    for item in contract.inputs:
        if item.sha256 == digest:
            return item.name
    raise ValueError(f"artifact {digest} is not declared in the stage contract")


def _kill_container(container: Any) -> None:
    try:
        container.kill()
    except Exception:
        pass
