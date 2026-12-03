# Current repository and live runtime status

**Observed:** 2026-12-03, Europe/Copenhagen. This note supersedes the live-version details in the dated 2026-12-02 R4 baseline snapshot; that earlier record is retained as historical evidence.

## Canonical source

- GitHub `main` and the canonical Windows checkout remain at `daba3de8921f2c49cabd66a7f087cfce115bf64f` (`Add provenance-labeled published flexure references`). The canonical checkout is clean and aligned with `origin/main`.
- The current `main` includes PR #17, which adds provenance-labeled published flexure references. External records remain separate from laboratory comparisons and project-strength qualification.
- The GUI correction is on `codex/flexure-gui-review-20261203`, based on that main commit. It has not been merged or pushed.

## Live runtime observed

- The GUI and runner containers are healthy. The GUI image is `styrkeanalyse-fdm:gui-review-94ad668`, built from review commit `94ad6688cf7471f17fa81027655f3f0dfb736d11` with `fdm.git.dirty=false`. The runner remains on `styrkeanalyse-fdm:main-daba3de-runner`.
- The GUI remains published at `192.168.1.29:18522`; the runner port remains internal to Docker.
- The GUI and runner still use the existing `recon-r4-d35cdd0-data` volume. The previous layout-fixed GUI image remains stopped as `recon-r4fix-ae671eb-gui-layout-backup-20261203`, and the prior main GUI remains stopped as `recon-r4fix-ae671eb-gui-main-backup-20261203` for rollback.
- This updates only the GUI image. It does not change the runner, saved data, or GitHub `main`.

## Browser access diagnosis

- Docker publishes the GUI on the private LAN address `192.168.1.29`, not on host loopback `127.0.0.1`. On Marcus's PC, `GET http://192.168.1.29:18522/` and `GET /api/health` returned HTTP 200; `127.0.0.1:18522` refused the connection.
- The cloud browser runs outside Marcus's private LAN. Its attempt ended with `ERR_CERT_COMMON_NAME_INVALID`, while host-side Playwright reached the same GUI over its plain HTTP LAN URL. The GUI was running; the cloud browser was in the wrong network context for this private address.
- Cross-device Wi-Fi access was not checked from a second device.

## GUI review and fix

- The setup screen previously rendered its metadata fieldset about 307 px wide inside a 1,118 px panel; its grid overflowed and most of the panel was blank. Cause: `.flexure-panel form` used `justify-items: start`.
- The CSS now uses `justify-items: stretch`. Playwright measured the fixed fieldset at 1,064 px inside the same 1,118 px panel.
- The GUI health response now lists both `tensile-baseline` and `flexural`; a regression test covers the flexural capability.
- Host-side Playwright reviewed the live overview and three-point-bending setup, loaded the synthetic example, and completed preflight. It reported no page errors, browser console errors, or HTTP errors.
- The full synthetic reduction and results view were inspected on the isolated E2E stack, keeping test runs out of the live data volume. The result showed 120 N observed peak, 72 MPa synthetic qualified-strength rule outcome, 3,000 MPa apparent modulus, trace plot, calculation details, and export controls. Accessibility checks found no serious or critical violations. Desktop and mobile E2E checks passed.

## Software verification

- Backend on the review branch: `uv run --locked ruff check src tests` and `uv run --locked ruff format --check src tests` passed; latest `uv run --locked pytest -q`: 237 passed, 1 skipped. The skip requires the solver-backed isotropic FEM image.
- Frontend unit tests: 67 passed across 8 files. `npm run build --prefix frontend` passed.
- Playwright: 5 focused desktop/mobile tests passed, including synthetic reduction, published-data separation, mobile navigation, and narrow-screen result inspection. The live GUI preflight also passed on Marcus's PC.
- Vite still reports two lazy chunks above 500 kB: `FemWebGLScene` and `ResultsChart`. Build completed successfully; treat this as a performance follow-up.

## Remaining physical validation

Physical rig calibration, a native test-stand export, acquisition firmware, and laboratory validation remain pending. The GUI accepts captured CSV/TSV files; it does not stream measurements directly from an ESP32-family board.
