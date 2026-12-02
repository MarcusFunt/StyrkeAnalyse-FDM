from __future__ import annotations

import json
import sys
import threading
import time
import traceback
from urllib.error import HTTPError
from urllib.request import urlopen


class VerboseDiagnosticPlugin:
    def __init__(self):
        self._patched_modules = set()
        self._late_reported = set()
        self._original_get = None
        self._original_put = None

    def pytest_configure(self, config):
        from fdm_strength.run_jobs import JobStore

        self._original_get = JobStore.get
        self._original_put = JobStore.put

        def traced_get(store, job_id):
            started = time.monotonic()
            try:
                return self._original_get(store, job_id)
            except Exception as error:
                print(
                    f"[DIAG] JobStore.get ERROR job={job_id} "
                    f"type={type(error).__name__} error={error!r}",
                    flush=True,
                )
                traceback.print_exc()
                raise
            finally:
                elapsed = time.monotonic() - started
                if elapsed >= 0.25:
                    print(f"[DIAG] JobStore.get SLOW job={job_id} elapsed={elapsed:.3f}s", flush=True)

        def traced_put(store, job):
            started = time.monotonic()
            try:
                return self._original_put(store, job)
            except Exception as error:
                print(
                    f"[DIAG] JobStore.put ERROR job={job.id} status={job.status} "
                    f"type={type(error).__name__} error={error!r}",
                    flush=True,
                )
                traceback.print_exc()
                raise
            finally:
                elapsed = time.monotonic() - started
                if elapsed >= 0.25:
                    print(f"[DIAG] JobStore.put SLOW job={job.id} status={job.status} elapsed={elapsed:.3f}s", flush=True)

        JobStore.get = traced_get
        JobStore.put = traced_put

    def pytest_collection_modifyitems(self, session, config, items):
        for item in items:
            module = item.module
            if module.__name__ in self._patched_modules:
                continue
            if not hasattr(module, "_wait_for_service_job") or not hasattr(module, "_wait_for_job"):
                continue
            self._patched_modules.add(module.__name__)
            module._wait_for_service_job = self.wait_for_service_job
            module._wait_for_job = self.wait_for_http_job
            print(f"[DIAG] patched wait helpers in {module.__name__}", flush=True)

    def dump_threads(self, label):
        print(f"[DIAG] thread stacks at {label}", flush=True)
        for thread in threading.enumerate():
            print(
                f"[DIAG] thread name={thread.name!r} ident={thread.ident} "
                f"alive={thread.is_alive()} daemon={thread.daemon}",
                flush=True,
            )
            if thread.ident is not None:
                frame = sys._current_frames().get(thread.ident)
                if frame is not None:
                    print("".join(traceback.format_stack(frame)), flush=True)

    def report_late(self, label, started, status):
        elapsed = time.monotonic() - started
        key = (label, repr(status))
        if elapsed >= 5 and key not in self._late_reported:
            self._late_reported.add(key)
            print(
                f"[DIAG] wait exceeded original 5s threshold: {label}; "
                f"elapsed={elapsed:.3f}s; state={status!r}",
                flush=True,
            )
            self.dump_threads(label)

    def wait_for_service_job(self, service, job_id):
        started = time.monotonic()
        deadline = started + 30
        last_state = None
        while time.monotonic() < deadline:
            try:
                job = service.read_job(job_id)
                state = job.model_dump(mode="json")
                last_state = state
            except (OSError, ValueError) as error:
                state = f"{type(error).__name__}: {error}"
                last_state = state
                self.report_late(f"service job {job_id}", started, state)
                time.sleep(0.01)
                continue
            self.report_late(f"service job {job_id}", started, state)
            if job.status in {"succeeded", "failed"}:
                if job.status == "failed":
                    raise AssertionError(f"job failed after {time.monotonic()-started:.3f}s: {job.error}")
                print(f"[DIAG] service job {job_id} succeeded after {time.monotonic()-started:.3f}s", flush=True)
                return job
            time.sleep(0.01)
        raise AssertionError(f"diagnostic 30s deadline: job {job_id}; last state={last_state!r}")

    def wait_for_http_job(self, base_url, job_id):
        started = time.monotonic()
        deadline = started + 30
        last_payload = None
        http_errors = 0
        while time.monotonic() < deadline:
            try:
                with urlopen(f"{base_url}/api/jobs/{job_id}", timeout=2) as response:
                    payload = json.load(response)
                last_payload = payload
            except HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")
                http_errors += 1
                print(
                    f"[DIAG] HTTP {error.code} on job poll {job_id}, "
                    f"elapsed={time.monotonic()-started:.3f}s, body={body!r}",
                    flush=True,
                )
                self.report_late(f"HTTP job {job_id}", started, f"HTTP {error.code}: {body}")
                if error.code < 500 or error.code >= 600:
                    raise
                time.sleep(0.02)
                continue
            self.report_late(f"HTTP job {job_id}", started, last_payload)
            status = payload["job"]["status"]
            if status == "succeeded":
                print(f"[DIAG] HTTP job {job_id} succeeded after {time.monotonic()-started:.3f}s", flush=True)
                return payload
            if status == "failed":
                raise AssertionError(f"job failed: {payload!r}")
            time.sleep(0.01)
        raise AssertionError(
            f"diagnostic 30s deadline: job {job_id}; HTTP 5xx count={http_errors}; "
            f"last payload={last_payload!r}"
        )


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main(sys.argv[1:], plugins=[VerboseDiagnosticPlugin()]))
