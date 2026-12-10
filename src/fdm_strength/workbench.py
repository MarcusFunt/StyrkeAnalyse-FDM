"""Read-only queries and preflight checks for the experiment workbench."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from datetime import datetime

from fdm_strength.flexure import _normalise, validate_flexure_parameters
from fdm_strength.flexure_campaign import STRATUM, summarize_flexure
from fdm_strength.runner_service import (
    RunService,
    RunSubmission,
    _decode_input,
    _validate_formal_image,
    _validate_rig_capture_submission,
    _validate_stage_operation,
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
    original = _validate_rig_capture_submission(
        submission, source, settings.model_dump(mode="json")
    )
    try:
        trace, zero, displacement_reason = _normalise(
            source, settings, verified_rig_capture=original is not None
        )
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
    return {
        "sample_count": len(trace),
        "loading_samples": sum(
            window.loading_start_row <= point["row"] <= window.loading_end_row for point in trace
        ),
        "preview": trace[:5],
        "zero": zero,
        "displacement_reason": displacement_reason,
    }


def capabilities(service: RunService) -> dict:
    operations = {}
    for stage in STAGES.values():
        try:
            image = service.executor.inspect_image(stage.image_reference)
            _validate_formal_image(image)
        except Exception:
            for operation in stage.operations:
                operations[operation] = {
                    "ready": False,
                    "detail": f"Start Docker and check the {stage.stage_id} image.",
                }
            continue
        for operation in stage.operations:
            try:
                _validate_stage_operation(image, operation)
            except ValueError as error:
                operations[operation] = {"ready": False, "detail": str(error)}
            else:
                operations[operation] = {"ready": True, "detail": stage.stage_id}
                if operation == "flexure-trends":
                    operations[operation]["contract_version"] = image.flexure_trends_contract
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
                "specimen_record_id",
                "study_id",
                "group_id",
                "campaign_id",
                "configuration_id",
                "orientation",
                "source_origin",
                "evidence_type",
                "material_form",
                "material_name",
                "material_batch_id",
                "profile",
                "geometry_basis",
                "width_mm",
                "depth_mm",
                "span_mm",
                "rate_mm_min",
                "print_run_id",
                "nozzle_diameter_mm",
                "layer_height_mm",
                "infill_percent",
                "infill_pattern",
                "wall_count",
                "top_layers",
                "bottom_layers",
                "nozzle_temperature_c",
                "bed_temperature_c",
                "print_speed_mm_s",
                "conditioning_id",
                "conditioning_temperature_c",
                "conditioning_relative_humidity_pct",
                "conditioning_duration_hours",
                "source_location",
                "source_record_id",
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


def _catalog_run_summary(service: RunService, run) -> dict:
    parameters: dict = {}
    try:
        parameters = source_contract(service, run).parameters
    except (OSError, ValueError):
        pass
    material_form = parameters.get("material_form")
    return {
        "id": run.id,
        "operation": run.operation,
        "status": run.status,
        "created_at": run.created_at.isoformat(),
        "error": run.error,
        "source_origin": parameters.get("source_origin"),
        "campaign_id": parameters.get("campaign_id"),
        "study_id": parameters.get("study_id") or parameters.get("campaign_id"),
        "group_id": parameters.get("group_id") or parameters.get("configuration_id"),
        "specimen_id": parameters.get("specimen_id"),
        "title": parameters.get("title"),
        "material_form": material_form,
        "cohort": material_form,
        "evidence_type": parameters.get("evidence_type"),
        "source_filename": parameters.get("_source_filename"),
        "upstream_run_ids": list(run.upstream_run_ids),
        "artifact_count": (
            1
            + len(run.input_artifacts)
            + len(run.output_artifacts)
            + int(run.result_artifact is not None)
        ),
    }


def _catalog_cursor(before: str, offset: int) -> tuple[datetime, str] | None:
    if not before:
        return None
    if offset:
        raise ValueError("use a catalogue cursor or an offset, not both")
    stamp, separator, record_id = before.partition("|")
    if len(before) > 85 or not separator or not UUID.fullmatch(record_id):
        raise ValueError("invalid catalogue cursor")
    try:
        when = datetime.fromisoformat(stamp)
    except ValueError as error:
        raise ValueError("invalid catalogue cursor") from error
    if when.utcoffset() is None:
        raise ValueError("invalid catalogue cursor")
    return when, record_id


def _catalog_page(
    records, *, page_key: str, offset: int, before: str, operation: str, status: str, meets
) -> dict:
    boundary = _catalog_cursor(before, offset)
    ordered = sorted(records, key=lambda record: (record.created_at, record.id), reverse=True)
    results: list[dict] = []
    skipped = 0
    cursor = None
    for record in ordered:
        if boundary is not None and (record.created_at, record.id) >= boundary:
            continue
        if (operation and record.operation != operation) or (status and record.status != status):
            continue
        summary = meets(record)
        if summary is None:
            continue
        if skipped < offset:
            skipped += 1
            continue
        if len(results) == 40:
            return {page_key: results, "next_offset": offset + 40, "next_cursor": cursor}
        results.append(summary)
        cursor = f"{record.created_at.isoformat()}|{record.id}"
    return {page_key: results, "next_offset": None, "next_cursor": None}


def list_catalog_runs(
    service: RunService,
    *,
    query: str,
    operation: str,
    offset: int = 0,
    before: str = "",
    status: str = "",
    source_origin: str = "",
    material_form: str = "",
    evidence_type: str = "",
    campaign_id: str = "",
) -> dict:
    needle = query.casefold()
    cohort = {
        "source_origin": source_origin,
        "material_form": material_form,
        "evidence_type": evidence_type,
        "campaign_id": campaign_id,
    }

    def matching_summary(run) -> dict | None:
        summary = _catalog_run_summary(service, run)
        if any(value and summary.get(key) != value for key, value in cohort.items()):
            return None
        if needle and not any(needle in str(value).casefold() for value in summary.values()):
            return None
        return summary

    return _catalog_page(
        _records(service.runs),
        page_key="runs",
        offset=offset,
        before=before,
        operation=operation,
        status=status,
        meets=matching_summary,
    )


def list_catalog_jobs(
    service: RunService,
    *,
    query: str,
    operation: str,
    offset: int = 0,
    before: str = "",
    status: str = "",
) -> dict:
    needle = query.casefold()

    def matching_summary(job) -> dict | None:
        summary = job.model_dump(mode="json")
        if needle and not any(needle in str(value).casefold() for value in summary.values()):
            return None
        return summary

    return _catalog_page(
        _records(service.jobs),
        page_key="jobs",
        offset=offset,
        before=before,
        operation=operation,
        status=status,
        meets=matching_summary,
    )


def compare_flexure_runs(service: RunService, payload: dict) -> dict:
    if not isinstance(payload, dict) or set(payload) != {"run_ids", "comparison"}:
        raise ValueError("provide run IDs and a declared flat/upright comparison")
    ids = _run_ids(payload["run_ids"])
    run_sources = {}

    def sealed_results() -> Iterator[dict]:
        for run_id in ids:
            record, result = service.read_run_payload(run_id)
            if (
                record.operation != "flexural"
                or record.status != "succeeded"
                or record.result_artifact is None
                or not result
            ):
                raise ValueError(f"run {run_id} has no completed flexure result")
            run_sources[result["processing_id"]] = {
                "run_id": record.id,
                "spec_sha256": record.spec_artifact.sha256,
                "result_sha256": record.result_artifact.sha256,
            }
            yield result

    report = summarize_flexure(sealed_results(), [payload["comparison"]])
    return {
        "run_sources": run_sources,
        "specimen_metrics": report["specimen_metrics"],
        "groups": report["groups"],
        "contrasts": report["contrasts"],
        "unmatched_comparisons": report["unmatched_comparisons"],
        "setup_fields": list(STRATUM),
    }
