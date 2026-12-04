"""Read-only queries and preflight checks for the experiment workbench."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator

from fdm_strength.flexure import _normalise, _repeated_time_rows, validate_flexure_parameters
from fdm_strength.flexure_campaign import STRATUM, summarize_flexure
from fdm_strength.runner_service import (
    RunService,
    RunSubmission,
    _decode_input,
    _validate_formal_image,
)
from fdm_strength.stage_contract import StageContract
from fdm_strength.stage_registry import STAGES, stage_for_operation

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
MAX_LINKS = 250


def _run_ids(values: object, *, limit: int = MAX_LINKS) -> list[str]:
    if (
        not isinstance(values, list)
        or not 1 <= len(values) <= limit
        or any(not isinstance(value, str) or not UUID.fullmatch(value) for value in values)
    ):
        raise ValueError(f"provide 1 to {limit} valid run IDs")
    if len(set(values)) != len(values):
        raise ValueError("run IDs must be unique")
    return values


def check_flexure_upload(body: bytes) -> dict:
    submission = RunSubmission.model_validate_json(body)
    if submission.operation != "flexural":
        raise ValueError("metadata: choose a three-point bending test")
    settings = validate_flexure_parameters(submission.parameters)
    source = _decode_input(submission.input_file)
    if hashlib.sha256(source).hexdigest() != submission.input_file.sha256:
        raise ValueError("source: supplied bytes do not match the CSV hash")
    try:
        trace, zero, displacement_reason = _normalise(source, settings)
    except ValueError as error:
        for field in ("time_column", "force_column", "direct_column", "crosshead_column"):
            name = getattr(settings.csv, field)
            if name is not None and str(error) == f"{name!r} is not in list":
                raise ValueError(f"csv.{field}: source column {name!r} is missing") from error
        missing = re.fullmatch(r"declared source row (\d+) is missing", str(error))
        if missing:
            row = int(missing[1])
            fields = (
                ("window.origin_row", settings.window.origin_row),
                ("window.contact_row", settings.window.contact_row),
                ("window.loading_start_row", settings.window.loading_start_row),
                ("window.loading_end_row", settings.window.loading_end_row),
                ("window.tare_row", settings.window.tare_row),
                ("peak_event.row", settings.peak_event.row if settings.peak_event else None),
                ("break_event.row", settings.break_event.row if settings.break_event else None),
            )
            for path, referenced in fields:
                if referenced == row:
                    raise ValueError(f"{path}: source row {row} is missing") from error
        raise
    window = settings.window
    loading = [
        point
        for point in trace
        if window.loading_start_row <= point["row"] <= window.loading_end_row
    ]
    peak = max(
        (point for point in loading if point["force_n"] is not None),
        key=lambda point: point["force_n"],
        default=None,
    )
    time_gaps = sum(
        left["time_s"] is not None
        and right["time_s"] is not None
        and right["time_s"] - left["time_s"] > window.max_gap_s
        for left, right in zip(loading, loading[1:])
    )
    return {
        "sample_count": len(trace),
        "loading_samples": len(loading),
        "loading_review": {
            "first": loading[0] if loading else None,
            "last": loading[-1] if loading else None,
            "largest_mapped_force": peak,
            "rows_without_force": sum(point["force_n"] is None for point in loading),
            "rows_without_time": sum(point["time_s"] is None for point in loading),
            "time_gaps_above_limit": time_gaps,
        },
        "preview": trace[:5],
        "zero": zero,
        "displacement_reason": displacement_reason,
        "exact_time_duplicate_count": (
            len(_repeated_time_rows(trace)) if settings.csv.allow_exact_time_duplicates else 0
        ),
    }


def capabilities(service: RunService) -> dict:
    operations = {}
    for stage in STAGES.values():
        try:
            _validate_formal_image(service.executor.inspect_image(stage.image_reference))
        except Exception:
            status = {
                "ready": False,
                "detail": f"Start Docker and check the {stage.stage_id} image.",
            }
        else:
            status = {"ready": True, "detail": stage.stage_id}
        for operation in stage.operations:
            operations[operation] = status
    return {"status": "ok", "operations": operations}


def source_contract(service: RunService, run) -> StageContract:
    return StageContract.model_validate_json(service.read_artifact(run.spec_artifact.sha256))


def source_filename(service: RunService, run) -> str | None:
    try:
        return source_contract(service, run).parameters.get("_source_filename")
    except (OSError, ValueError):
        return None


def _flexure_summary(service: RunService, run) -> dict:
    settings = source_contract(service, run).parameters
    return {
        "id": run.id,
        "created_at": run.created_at.isoformat(),
        "status": run.status,
        "error": run.error,
        "source_filename": settings.get("_source_filename"),
        **{
            field: settings.get(field)
            for field in (
                "specimen_id",
                "campaign_id",
                "configuration_id",
                "orientation",
                "source_origin",
            )
        },
    }


def _records(store):
    for path in store.root.glob("*.json"):
        try:
            yield store.get(path.stem)
        except (OSError, ValueError):
            continue


def list_flexure_runs(service: RunService, *, ids: list[str], query: str, offset: int) -> dict:
    if ids:
        entries = []
        for run_id in _run_ids(ids):
            try:
                run = service.read_run(run_id)
                if run.operation == "flexural":
                    entries.append(_flexure_summary(service, run))
            except (OSError, ValueError):
                continue
        found = {item["id"] for item in entries}
        return {
            "runs": entries,
            "missing": [run_id for run_id in ids if run_id not in found],
            "next_offset": None,
        }

    runs = sorted(
        (run for run in _records(service.runs) if run.operation == "flexural"),
        key=lambda run: (run.created_at, run.id),
        reverse=True,
    )
    results = []
    skipped = 0
    for run in runs:
        try:
            summary = _flexure_summary(service, run)
        except (OSError, ValueError):
            continue
        if query and not any(query in str(value).casefold() for value in summary.values()):
            continue
        if skipped < offset:
            skipped += 1
            continue
        results.append(summary)
        if len(results) > 40:
            break
    return {"runs": results[:40], "next_offset": offset + 40 if len(results) > 40 else None}


def list_jobs(service: RunService, operation: str, offset: int) -> dict:
    stage_for_operation(operation)
    jobs = sorted(
        (job for job in _records(service.jobs) if job.operation == operation),
        key=lambda job: (job.created_at, job.id),
        reverse=True,
    )
    return {
        "jobs": [job.model_dump(mode="json") for job in jobs[offset : offset + 40]],
        "next_offset": offset + 40 if len(jobs) > offset + 40 else None,
    }


def compare_flexure_runs(service: RunService, payload: dict) -> dict:
    if not isinstance(payload, dict) or set(payload) != {"run_ids", "comparison"}:
        raise ValueError("provide run IDs and a declared flat/upright comparison")
    ids = _run_ids(payload["run_ids"])

    def sealed_results() -> Iterator[dict]:
        reference_origin = None
        for run_id in ids:
            record, result = service.read_run_payload(run_id)
            if record.operation != "flexural" or record.status != "succeeded" or not result:
                raise ValueError(f"run {run_id} has no completed flexure result")
            origin = result["metadata"]["source_origin"]
            if origin not in ("laboratory", "synthetic"):
                raise ValueError(
                    "published reference runs are not eligible for project comparisons"
                )
            if reference_origin is not None and origin != reference_origin:
                raise ValueError("do not mix laboratory and synthetic runs in one comparison")
            reference_origin = origin
            yield result

    report = summarize_flexure(sealed_results(), [payload["comparison"]])
    return {
        "specimen_metrics": report["specimen_metrics"],
        "groups": report["groups"],
        "contrasts": report["contrasts"],
        "unmatched_comparisons": report["unmatched_comparisons"],
        "setup_fields": list(STRATUM),
    }
