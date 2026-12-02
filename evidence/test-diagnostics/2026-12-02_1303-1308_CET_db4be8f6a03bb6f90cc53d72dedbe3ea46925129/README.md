# Raw Windows test evidence

- Run window: 2026-12-02 13:03:41-13:08:49 Europe/Copenhagen.
- Tested commit: db4be8f6a03bb6f90cc53d72dedbe3ea46925129.
- Branch: fix/reconcile-prehardware-r4-diagnostics.
- Command: uv run --frozen pytest -q.
- Raw full-suite repetitions: 10 on a clean CRLF checkout and 10 on a clean LF checkout.
- Result: all 20 runs exited 0; each run reported 232 passed and no skips.
- M4 solver-backed container test was enabled for every run with FDM_ISOTROPIC_FEM_IMAGE=styrkeanalyse-fdm:reconciliation-a0727b0-isotropic-fem.
- Environment: Windows; CPython 3.12.12; pytest 8.4.2; Docker 29.9.2.
- Final targeted regression: 1 passed, 26 deselected.
- Ruff check and Ruff format check passed.
- The raw runner validates the commit, clean worktree, and checkout EOL before each run. Pytest was not wrapped and no polling helpers were modified.

See R4_Windows_JobStore_Fix_Verification_2026-12-02.md for cause, changes, and scope. Logs and exit-code files are in crlf/ and lf/. raw-full-suite-matrix.txt is the captured matrix summary. SHA256SUMS.txt lists hashes for this evidence bundle.
