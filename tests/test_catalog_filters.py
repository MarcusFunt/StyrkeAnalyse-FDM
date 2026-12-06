from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from urllib.parse import urlencode
from urllib.request import urlopen

from fdm_strength import workbench
from fdm_strength.run_jobs import RunJob
from fdm_strength.runner import create_runner_server

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


def _record(index, status="succeeded", operation="flexural", **parameters):
    return SimpleNamespace(
        id=f"abcd0000-0000-4000-8000-{index:012d}",
        created_at=NOW + timedelta(seconds=index),
        operation=operation,
        status=status,
        error=None,
        input_artifacts=(),
        output_artifacts=(),
        result_artifact=None,
        upstream_run_ids=(),
        parameters=parameters,
    )


class Store:
    def __init__(self, path):
        self.root = path
        self.root.mkdir()
        self.records = {}

    def add(self, *records):
        for record in records:
            self.records[record.id] = record
            (self.root / (record.id + ".json")).touch()

    def get(self, record_id):
        return self.records[record_id]


def _service(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        workbench,
        "source_contract",
        lambda _service, record: SimpleNamespace(parameters=record.parameters),
    )
    return SimpleNamespace(runs=Store(tmp_path / "runs"), jobs=Store(tmp_path / "jobs"))


def test_catalogue_http_combines_exact_status_and_cohort_before_limit(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    exact = {
        "campaign_id": "Bench-A",
        "source_origin": "published",
        "material_form": "solid_fdm",
        "evidence_type": "raw_measurement",
        "title": "Expected test",
    }
    match = _record(0, "failed", **exact)
    service.runs.add(
        *[_record(i, **exact) for i in range(10, 59)],
        _record(3, "failed", **(exact | {"campaign_id": "Bench-A-long"})),
        _record(2, "failed", **(exact | {"source_origin": "synthetic"})),
        _record(1, "failed", **(exact | {"evidence_type": "digitized_trace"})),
        match,
    )
    server = create_runner_server("127.0.0.1", 0, service=service)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        # Keep the actual HTTP query parser and limits in scope.
        import json

        params = (exact | {"status": "failed", "q": "expected", "operation": "flexural"}).copy()
        del params["title"]
        url = f"http://127.0.0.1:{server.server_port}/api/catalog/runs?{urlencode(params)}"
        with urlopen(url, timeout=5) as response:
            payload = json.load(response)
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
    assert [row["id"] for row in payload["runs"]] == [match.id]
    assert payload["next_cursor"] is None
    assert payload["next_offset"] is None


def test_catalogue_job_status_and_cursor_survive_newer_job_insertion(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)

    def job(index, status):
        record = _record(index, status=status)
        return RunJob(
            id=record.id,
            operation=record.operation,
            status=status,
            created_at=record.created_at,
            updated_at=record.created_at,
            error="fixture failed" if status == "failed" else None,
        )

    wanted = [job(i, "failed") for i in range(1, 42)]
    service.jobs.add(*wanted, *[job(i, "queued") for i in range(50, 95)])
    filters = {"query": "", "operation": "flexural", "status": "failed"}
    first = workbench.list_catalog_jobs(service, **filters)
    assert [row["id"] for row in first["jobs"]] == [record.id for record in wanted[:0:-1]]
    assert first["next_offset"] == 40
    service.jobs.add(job(100, "failed"))
    second = workbench.list_catalog_jobs(service, before=first["next_cursor"], **filters)
    assert [row["id"] for row in second["jobs"]] == [wanted[0].id]
    assert second["next_cursor"] is None
    # Offset continues to work for callers which have not migrated to cursors.
    legacy = workbench.list_catalog_jobs(service, offset=40, **filters)
    assert len(legacy["jobs"]) == 2


def test_cursor_ties_preserve_id_order(tmp_path, monkeypatch):
    service = _service(tmp_path, monkeypatch)
    runs = [_record(i) for i in range(42)]
    for record in runs:
        record.created_at = NOW
    service.runs.add(*runs)
    first = workbench.list_catalog_runs(service, query="", operation="")
    second = workbench.list_catalog_runs(
        service, query="", operation="", before=first["next_cursor"]
    )
    assert [row["id"] for row in first["runs"] + second["runs"]] == [
        run.id for run in reversed(runs)
    ]
