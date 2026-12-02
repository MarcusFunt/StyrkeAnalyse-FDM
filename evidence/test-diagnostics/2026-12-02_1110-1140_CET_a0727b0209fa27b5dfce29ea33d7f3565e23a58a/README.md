# R4 Windows diagnostics

- Test window: 2026-12-02 11:10-11:38 Europe/Copenhagen; report finalized at approximately 11:40.
- Tested source version: `a0727b0209fa27b5dfce29ea33d7f3565e23a58a`.
- Tested in both LF and CRLF worktrees on Marcus's Windows computer.
- Python 3.12.12 and pytest 8.4.2.
- Branch carrying the reconciliation work and this evidence: `fix/reconcile-prehardware-r4-diagnostics`.
- R4 remains blocked; this folder records diagnosis, not a source-code fix.

## Contents

- `R4_Windows_JobStore_Race_Diagnosis_2026-12-02.md`: finding, code path, failures, test matrix, and recommended fix.
- `*.log`: full pytest outputs, including raw baseline runs and diagnostic runs.
- `*.txt`: run summaries and captured exit-code files.
- `*.ps1` and `*.py`: repeat-run scripts and temporary diagnostic instrumentation used for these tests.
- The 5,682,791-byte `preserved-pytest-temp.zip` was removed from the PR's final tree after inspection: it contains 6,520 generated files from 20 raw C-drive runs (10,386,300 bytes uncompressed), including JSON job records, CSVs, and solver artifacts. It remains retrievable from the original R4 branch at commit `c302c0f4395043706c3bba17a75400d83eca8131`; its SHA-256 is `5318aa589ba2b93e34e5391d10b5871f75bca6dbfb064083563bb222589d266b`. The captured logs, exit codes, summaries, and diagnostic scripts remain here. Removing the file from the final tree does not remove it from ancestor commits; a squash merge is needed if the goal is to keep that archive out of main's reachable history.

## Result summary

- Raw CRLF/LF suites on the default C-drive temp location were intermittent. The repeated batch passed 17/20 suites; observation-only tracing passed 14/20 and captured Windows access-denied errors.
- A separate raw batch using a dedicated D-drive temp location passed 20/20.
- With a temporary in-memory lock around `JobStore.get`, 10 CRLF and 10 LF full-suite runs passed 20/20 on the C-drive temp location.
- A separate 20-run CRLF batch used extended diagnostic polling and HTTP 5xx retries; it passed 20/20 but is not a raw acceptance run.
- Full-suite runs reported 230 passed and one expected M4 container-test skip because `FDM_ISOTROPIC_FEM_IMAGE` was unset.

See the diagnosis report for exact code paths, observed exceptions, and limitations of each batch.