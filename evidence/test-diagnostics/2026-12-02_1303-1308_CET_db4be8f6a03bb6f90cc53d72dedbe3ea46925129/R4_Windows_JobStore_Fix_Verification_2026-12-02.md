# R4 Windows JobStore Fix Verification - 2026-12-02

## Result

The Windows JobStore reader/writer race is fixed on branch `fix/reconcile-prehardware-r4-diagnostics`, at code commit `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`. The branch has the permanent fix and a deterministic regression test. The clean raw Windows full-suite matrix passed 20 of 20 runs.

## Cause and fix

`JobStore.put` already held the store's lock while writing a temporary file and replacing the job JSON with `os.replace`. `JobStore.get` read the same path without taking that lock. On Windows, a concurrent reader can keep a file handle open while the writer attempts replacement, causing access denied errors and breaking HTTP job polling.

`JobStore.get` now takes the same lock while reading the bytes, then parses JSON after releasing it. The regression test coordinates a blocked read and a concurrent writer and verifies the atomic replace cannot begin until the read releases the lock.

## Verification

- Clean checkout at final code commit: `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`.
- Raw command: `uv run --frozen pytest -q`.
- 10 full-suite runs on a clean CRLF checkout and 10 on a clean LF checkout.
- Every run exited 0 with 232 passed and no skips.
- Solver-backed M4 container test enabled on every run: `FDM_ISOTROPIC_FEM_IMAGE=styrkeanalyse-fdm:reconciliation-a0727b0-isotropic-fem`.
- Environment: Windows, CPython 3.12.12, pytest 8.4.2, Docker 29.9.2.
- Targeted regression: `uv run --frozen pytest -q tests/test_run_system.py -k job_store_get_serializes_with_atomic_replace` (1 passed, 26 deselected).
- Ruff check and Ruff format check passed on the changed Python files.

The runner script validates the expected commit, clean worktree, and line endings before running. These are standard raw pytest runs: no diagnostic plugins, test hooks, or polling-helper modifications.

## Evidence files

- `raw-full-suite-matrix.txt`: captured 20-run summary.
- `run-raw-windows-matrix-db4be8f.ps1`: raw matrix runner.
- `crlf/full-NN.log` and `.exit`: 10 CRLF checkout runs and process exit codes.
- `lf/full-NN.log` and `.exit`: 10 LF checkout runs and process exit codes.
- `final-targeted-jobstore-regression.log` and `.exit`.
- `final-ruff-check.log` and `.exit`.
- `final-ruff-format-check.log` and `.exit`.
- `SHA256SUMS.txt`: hashes for the complete evidence bundle except the hash list itself.

## Scope

The lock coordinates readers and writers using the same in-process `JobStore` instance. This test does not establish synchronization between separate processes or separate `JobStore` instances pointed at the same directory. The fix and verification are on the feature branch; they are not merged into main.
