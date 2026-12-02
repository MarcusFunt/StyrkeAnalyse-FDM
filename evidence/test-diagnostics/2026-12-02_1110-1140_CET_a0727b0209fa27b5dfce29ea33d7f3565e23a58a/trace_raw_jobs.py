from __future__ import annotations

import sys
import time
import traceback


class TracePlugin:
    def pytest_configure(self, config):
        from fdm_strength.run_jobs import JobStore
        from fdm_strength.runner import RunnerRequestHandler
        from fdm_strength.runner_service import RunService

        original_get = JobStore.get
        original_put = JobStore.put
        original_update = RunService._update_job
        original_submission = RunService._execute_submission_job
        original_replay = RunService._execute_replay_job
        original_send_json = RunnerRequestHandler._send_json

        def traced_get(store, job_id):
            try:
                return original_get(store, job_id)
            except Exception as error:
                print(f"[TRACE] JobStore.get error job={job_id}: {error!r}; cause={error.__cause__!r}", flush=True)
                traceback.print_exc()
                raise

        def traced_put(store, job):
            started = time.monotonic()
            try:
                return original_put(store, job)
            except Exception as error:
                print(f"[TRACE] JobStore.put error job={job.id} status={job.status}: {error!r}", flush=True)
                traceback.print_exc()
                raise
            finally:
                elapsed = time.monotonic() - started
                if elapsed >= 0.1:
                    print(f"[TRACE] JobStore.put slow job={job.id} status={job.status} elapsed={elapsed:.3f}s", flush=True)

        def traced_update(service, job_id, *, status, **kwargs):
            started = time.monotonic()
            try:
                return original_update(service, job_id, status=status, **kwargs)
            except Exception as error:
                print(f"[TRACE] _update_job error job={job_id} target_status={status}: {error!r}", flush=True)
                traceback.print_exc()
                raise
            finally:
                elapsed = time.monotonic() - started
                if elapsed >= 0.1:
                    print(f"[TRACE] _update_job slow job={job_id} target_status={status} elapsed={elapsed:.3f}s", flush=True)

        def wrap_worker(original, label):
            def worker(service, job_id, *args, **kwargs):
                started = time.monotonic()
                try:
                    return original(service, job_id, *args, **kwargs)
                except BaseException as error:
                    print(f"[TRACE] worker {label} escaped job={job_id}: {type(error).__name__}: {error!r}", flush=True)
                    traceback.print_exc()
                    raise
                finally:
                    elapsed = time.monotonic() - started
                    if elapsed >= 0.1:
                        print(f"[TRACE] worker {label} finished job={job_id} elapsed={elapsed:.3f}s", flush=True)
            return worker

        def traced_send_json(handler, status, payload):
            if status >= 500:
                print(f"[TRACE] runner HTTP {status} payload={payload!r}", flush=True)
            return original_send_json(handler, status, payload)

        JobStore.get = traced_get
        JobStore.put = traced_put
        RunService._update_job = traced_update
        RunService._execute_submission_job = wrap_worker(original_submission, "submission")
        RunService._execute_replay_job = wrap_worker(original_replay, "replay")
        RunnerRequestHandler._send_json = traced_send_json


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main(sys.argv[1:], plugins=[TracePlugin()]))
