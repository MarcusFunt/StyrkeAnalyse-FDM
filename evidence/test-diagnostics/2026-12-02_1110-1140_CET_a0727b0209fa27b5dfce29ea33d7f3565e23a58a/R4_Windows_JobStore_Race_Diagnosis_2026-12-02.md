# R4 Windows JobStore race diagnosis - 2026-12-02

## Finding

R4 remains blocked by an intermittent Windows job-record race in the runner. `JobStore.put` locks while it writes a temporary JSON file and calls `os.replace`. `JobStore.get` reads the same status file without taking that lock. Concurrent reads and replaces produced `PermissionError(13)` / `[WinError 5] Access is denied` on Marcus's Windows machine. Failed reads became HTTP 500 responses. Failed status writes left jobs stored as `queued` or `running`, and the async tests timed out at their five-second deadlines.

This occurred in both LF and CRLF checkouts; source line endings are not the cause.

## Code path

- `src/fdm_strength/run_jobs.py:85-108`: `JobStore.put` holds the per-store RLock and atomically replaces the status file.
- `src/fdm_strength/run_jobs.py:113-120`: `JobStore.get` reads without the same lock and converts an OSError to `ValueError`.
- `src/fdm_strength/runner.py:104-109`: the HTTP job endpoint returns status 500 when it receives that ValueError.
- `src/fdm_strength/runner_service.py:391-400, 409-418`: the final successful status update can fail outside the execution exception handler, leaving the last persisted state as `running`.
- `tests/test_run_system.py:683, 975-987`: polling helpers use five-second deadlines; the HTTP helper does not retry the transient 500.

## Captured failures

Observation-only tracing retained the original test behavior and captured the following:

1. `test_running_attempt_cannot_be_cancelled_and_finishes_normally`: persisting `status="succeeded"` raised `[WinError 5]` at `os.replace`; the worker exited and the job remained `running`.
2. `test_runner_http_api_submits_reads_and_replays_an_immutable_run`: `JobStore.get` received `PermissionError`, wrapped it as `ValueError`, and the API returned HTTP 500.
3. Other captures recorded the same replace failure while writing `running` or `succeeded`, leaving queued or running records.

Both LF and CRLF produced the errors. The tested style-only commit does not change `run_jobs.py`, `runner_service.py`, `runner.py`, or `tests/test_run_system.py`.

## Test matrix

All full-suite results below used Python 3.12.12 and pytest 8.4.2. A normal full run reported 230 passed and one expected M4 skip. The M4 container image environment variable was unset.

| Batch | Result |
|---|---|
| Initial raw LF/CRLF, 10 runs each, default C-drive temp | 19/20 passed; one FEM replay timeout |
| Repeated raw LF/CRLF, 10 runs each, default C-drive temp | 17/20 passed; three suite runs failed across four async test cases |
| Raw LF/CRLF, 10 runs each, dedicated D-drive temp | 20/20 passed |
| Observation-only traced raw LF/CRLF, 10 runs each, default C-drive temp | 14/20 passed; six failed runs, with direct read/write access-denied traces |
| Temporary in-memory lock around `JobStore.get`, 10 LF and 10 CRLF, default C-drive temp | 20/20 passed; no queued or running jobs remained |
| CRLF diagnostic polling, 20 runs, extended wait and HTTP 5xx retry | 20/20 passed; modified helper behavior means this is supporting evidence, not a raw acceptance run |

The temporary lock was installed only in the diagnostic pytest process. No repository source or test code was changed by these experiments.

Most direct traces: `lf-traced-raw-02.log`, `lf-traced-raw-03.log`, `crlf-traced-raw-05.log`, `lf-traced-raw-06.log`, `crlf-traced-raw-08.log`, and `lf-traced-raw-09.log`.

## Recommendation and gate status

Synchronize `JobStore.get` with the existing per-store lock, then add a concurrent read/write regression test and rerun the raw LF and CRLF Windows full-suite gates. A bounded retry for transient Windows `PermissionError` at `os.replace` is prudent for external file handles. Report transient HTTP read failures clearly. Increasing the test timeout alone would not resolve jobs left permanently in `running`.

R4 should remain blocked until the permanent change is reviewed and the raw full-suite gate passes without job-store I/O errors.

## Version

- Tested candidate commit: `a0727b0209fa27b5dfce29ea33d7f3565e23a58a`.
- Evidence folder date and test window are encoded in this folder name.