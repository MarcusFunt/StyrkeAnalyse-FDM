# Raw Windows full-suite matrix

- Run window: 2026-12-02 12:52:48-12:58:15 Europe/Copenhagen (UTC+01:00).
- Tested code commit: `447b530eed77ffdda6cdc95c84366f0962c666c3`.
- Windows worktrees were clean at that commit; source/test files were CRLF in `crlf/` and LF in `lf/`.
- Command for every run: `uv run --frozen pytest -q`.
- Environment: CPython 3.12.12, pytest 8.4.2, Docker 29.9.2; `FDM_ISOTROPIC_FEM_IMAGE=styrkeanalyse-fdm:reconciliation-a0727b0-isotropic-fem`.
- Diagnostic plugins and modified polling helpers were not used.

## Result

All 20 raw full-suite runs exited 0: ten CRLF and ten LF. Every run reported 232 passed, including the solver-backed M4 container test. No test was skipped.

The only follow-up after this tested commit was a Ruff formatting-only line wrap in the regression test, committed as `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`. The final branch head is being rechecked separately; see its dated evidence folder.

Each `crlf/` and `lf/` directory contains ten complete pytest logs and matching `.exit` files. `raw-full-suite-matrix.txt` records the run window and per-run result.