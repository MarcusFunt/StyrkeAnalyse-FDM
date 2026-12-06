"""Internal HTTP control plane for immutable Runs and the isolated stage runner."""

from __future__ import annotations

import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from pydantic import ValidationError

from fdm_strength.runner_service import RunService, RunSubmission
from fdm_strength.workbench import (
    capabilities,
    check_flexure_upload,
    compare_flexure_runs,
    list_catalog_jobs,
    list_catalog_runs,
    list_flexure_runs,
    list_jobs,
    source_filename,
)

MAX_REQUEST_BYTES = 64 * 1024 * 1024
DEFAULT_DATA_DIR = Path("/data")
RUN_PATH = re.compile(r"^/api/runs/([0-9a-f-]{36})$")
RUN_ACTION = re.compile(r"^/api/runs/([0-9a-f-]{36})/(replay|retry)$")
JOB_PATH = re.compile(r"^/api/jobs/([0-9a-f-]{36})$")
JOB_CANCEL = re.compile(r"^/api/jobs/([0-9a-f-]{36})/cancel$")
ARTIFACT_PATH = re.compile(r"^/api/artifacts/([0-9a-f]{64})$")
LOGGER = logging.getLogger("fdm_strength.runner")


class RunnerRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    service: RunService

    def handle(self) -> None:
        try:
            super().handle()
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        LOGGER.info("%s - %s", self.address_string(), format % args)

    def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        self._send_bytes(
            status,
            json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _read_body(self) -> bytes | None:
        if "application/json" not in self.headers.get("Content-Type", ""):
            self._send_json(415, {"error": "Send the request as application/json"})
            return None
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length"})
            return None
        if content_length <= 0 or content_length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "Request must be between 1 byte and 64 MB"})
            return None
        body = self.rfile.read(content_length)
        if len(body) != content_length:
            self._send_json(400, {"error": "Request body was incomplete"})
            return None
        return body

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        path = url.path
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "application": "fdm-runner"})
            return
        if path == "/api/runner-status":
            self._send_json(200, capabilities(self.service))
            return
        if path in {
            "/api/flexure/runs",
            "/api/job-history",
            "/api/catalog/runs",
            "/api/catalog/jobs",
        }:
            try:
                options = parse_qs(
                    url.query, max_num_fields=9 if path.startswith("/api/catalog/") else 4
                )
                offset = int(options.get("offset", ["0"])[0])
                if not 0 <= offset <= 100_000:
                    raise ValueError("invalid result offset")
                query = options.get("q", [""])[0].strip().casefold()[:256]
                operation = options.get("operation", [""])[0].strip()[:100]
                if path == "/api/flexure/runs":
                    ids = options["ids"][0].split(",") if options.get("ids") else []
                    payload = list_flexure_runs(self.service, ids=ids, query=query, offset=offset)
                elif path == "/api/job-history":
                    payload = list_jobs(self.service, operation, offset)
                elif path == "/api/catalog/runs":
                    payload = list_catalog_runs(
                        self.service,
                        query=query,
                        operation=operation,
                        offset=offset,
                        before=options.get("before", [""])[0],
                        status=options.get("status", [""])[0].strip(),
                        source_origin=options.get("source_origin", [""])[0].strip(),
                        material_form=options.get("material_form", [""])[0].strip(),
                        evidence_type=options.get("evidence_type", [""])[0].strip(),
                        campaign_id=options.get("campaign_id", [""])[0].strip(),
                    )
                else:
                    payload = list_catalog_jobs(
                        self.service,
                        query=query,
                        operation=operation,
                        offset=offset,
                        before=options.get("before", [""])[0],
                        status=options.get("status", [""])[0].strip(),
                    )
            except ValueError as error:
                self._send_json(400, {"error": str(error)})
                return
            self._send_json(200, payload)
            return
        job_match = JOB_PATH.fullmatch(path)
        if job_match:
            try:
                job, run, result = self.service.read_job_payload(job_match.group(1))
            except FileNotFoundError:
                self._send_json(404, {"error": "Job not found"})
                return
            except ValueError as error:
                self._send_json(500, {"error": str(error)})
                return
            payload: dict[str, Any] = {"job": job.model_dump(mode="json")}
            if run is not None:
                payload["run"] = run.model_dump(mode="json")
                if run.operation in {"flexural", "flexure-trends"}:
                    payload["source_filename"] = source_filename(self.service, run)
            if result is not None:
                payload["result"] = result
            self._send_json(200, payload)
            return
        artifact_match = ARTIFACT_PATH.fullmatch(path)
        if artifact_match:
            try:
                content = self.service.read_artifact(artifact_match.group(1))
            except FileNotFoundError:
                self._send_json(404, {"error": "Artifact not found"})
                return
            except (OSError, ValueError):
                LOGGER.exception("Artifact read failed")
                self._send_json(500, {"error": "Artifact could not be verified"})
                return
            self._send_bytes(200, content, "application/octet-stream")
            return
        match = RUN_PATH.fullmatch(path)
        if match:
            try:
                run, result = self.service.read_run_payload(match.group(1))
            except FileNotFoundError:
                self._send_json(404, {"error": "Run not found"})
                return
            except ValueError as error:
                self._send_json(500, {"error": str(error)})
                return
            payload: dict[str, Any] = {"run": run.model_dump(mode="json")}
            if run.operation in {"flexural", "flexure-trends"}:
                payload["source_filename"] = source_filename(self.service, run)
            if result is not None:
                payload["result"] = result
            self._send_json(200, payload)
            return
        self._send_json(404, {"error": "Runner route not found"})

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        if path in {"/api/flexure/preflight", "/api/flexure/compare"}:
            body = self._read_body()
            if body is None:
                return
            try:
                if path.endswith("/preflight"):
                    result = check_flexure_upload(body)
                else:
                    result = compare_flexure_runs(self.service, json.loads(body))
            except ValidationError as error:
                self._send_json(
                    422,
                    {
                        "error": "Review flexure inputs",
                        "issues": [
                            {
                                "field": ".".join(str(part) for part in item["loc"]),
                                "message": item["msg"],
                            }
                            for item in error.errors(include_url=False)
                        ],
                    },
                )
            except (OSError, ValueError) as error:
                self._send_json(422, {"error": str(error)})
            else:
                self._send_json(200, result)
            return
        run_action = RUN_ACTION.fullmatch(path)
        job_cancel = JOB_CANCEL.fullmatch(path)
        if path != "/api/runs" and not run_action and not job_cancel:
            self._send_json(404, {"error": "Runner route not found"})
            return
        body = self._read_body()
        if body is None:
            return
        try:
            if path == "/api/runs":
                submission = RunSubmission.model_validate_json(body)
                job = self.service.enqueue(submission)
            else:
                try:
                    action_payload = json.loads(body)
                except json.JSONDecodeError as error:
                    raise ValueError("Run action request must be valid JSON") from error
                if action_payload != {}:
                    raise ValueError("Run action request body must be an empty JSON object")
                if job_cancel:
                    job = self.service.cancel_queued_job(job_cancel.group(1))
                    self._send_json(200, {"job": job.model_dump(mode="json")})
                    return
                if run_action.group(2) == "replay":
                    job = self.service.enqueue_replay(run_action.group(1))
                else:
                    job = self.service.enqueue_retry(run_action.group(1))
        except ValidationError as error:
            self._send_json(
                400,
                {
                    "error": "Invalid Run submission",
                    "issues": [
                        {
                            "field": ".".join(str(part) for part in item["loc"]),
                            "message": item["msg"],
                        }
                        for item in error.errors(include_url=False)
                    ],
                },
            )
            return
        except (FileNotFoundError, ValueError) as error:
            self._send_json(400, {"error": str(error)})
            return
        except Exception:
            LOGGER.exception("Run request failed unexpectedly")
            self._send_json(500, {"error": "Runner could not queue the request"})
            return
        self._send_json(202, {"job": job.model_dump(mode="json")})


def create_runner_server(
    host: str = "0.0.0.0",
    port: int = 8020,
    *,
    data_dir: str | Path | None = None,
    service: RunService | None = None,
) -> ThreadingHTTPServer:
    data_root = Path(data_dir or os.environ.get("FDM_RUNNER_DATA_DIR", DEFAULT_DATA_DIR)).resolve()
    run_service = service or RunService(data_root)
    handler = type(
        "ConfiguredRunnerRequestHandler", (RunnerRequestHandler,), {"service": run_service}
    )
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    logging.basicConfig(level=os.environ.get("FDM_RUNNER_LOG_LEVEL", "INFO"))
    host = os.environ.get("FDM_RUNNER_HOST", "0.0.0.0")
    port = int(os.environ.get("FDM_RUNNER_PORT", "8020"))
    server = create_runner_server(host, port)
    LOGGER.info("fdm-runner listening on %s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
