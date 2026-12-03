# Current repository and live runtime status

**Observed:** 2026-12-03, Europe/Copenhagen. This note supersedes the live-version details in the dated 2026-12-02 R4 baseline snapshot; that earlier record is retained as historical evidence.

## Canonical source

- GitHub `main` and the canonical Windows checkout were both at `daba3de8921f2c49cabd66a7f087cfce115bf64f` (`Add provenance-labeled published flexure references`). The checkout was clean and aligned with `origin/main`.
- The current `main` includes PR #17, which adds provenance-labeled published flexure references. External records remain separate from laboratory comparisons and project-strength qualification.
- Older R4 worktrees remain in the local repository for traceability. Use the clean `main` checkout as the source baseline; do not treat the older reconciliation worktree as current.

## Live runtime observed

- The GUI and runner containers were both running and Docker reported each as healthy.
- Both container image labels identify commit `daba3de8921f2c49cabd66a7f087cfce115bf64f` with `fdm.git.dirty=false`.
- The GUI is published on the host LAN at port `18522`; the runner port remains internal to Docker.
- This confirms container health and source identity. It does not confirm access from another Wi-Fi client or validate the lab workflow against the test stand.

## Software verification on the review branch

The review branch was created from the clean `main` commit above. Verification used the current locked dependencies:

- `uv run --locked ruff check src tests` — passed.
- `uv run --locked ruff format --check src tests` — passed.
- `uv run --locked pytest -q` — 236 passed, 1 skipped. The skip requires the solver-backed isotropic FEM image.
- The first `npm test --prefix frontend` attempt could not start because this new worktree had no `node_modules`. After `npm ci --prefix frontend` installed the locked dependencies, `npm test --prefix frontend` passed: 67 tests across 8 files.
- `npm run build --prefix frontend` — passed. Vite still reports two lazy chunks above 500 kB: `FemWebGLScene` and `ResultsChart`. The chart is lazy-loaded; the warning is a performance follow-up, not a failed build.

These are software checks only. Physical rig calibration, a native test-stand export, acquisition firmware, and laboratory validation remain pending.
