# Historical R4 baseline and live Windows setup (2026-12-02)

> Historical runtime snapshot. For the current source and live runtime, see [Current repository and live runtime status](Current_Runtime_Baseline_2026-12-03.md).

**Recorded:** 2026-12-02 (Europe/Copenhagen)

## Canonical repository version

The current code baseline is GitHub `main` at merge commit `0d75adcd32a7340c83ee101da9c349e874f9ebc0` (PR [#16](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/pull/16), merged 2026-12-02). The merged implementation is pre-hardware software; it does not establish physical rig calibration, safe operation, or validation against machine exports.

The old `feat/published-flexure-data-import` / Best5-specific importer is not part of PR #16 or this baseline. The existing general CSV mapping and reduction workflow remains. Published test files still need an honest source/provenance value before they can be used as formal published-data records.

On Marcus's computer, the canonical checkout is:

- `D:\projects\StyrkeAnalyse-FDM`
- branch `main`
- merge commit `0d75adcd32a7340c83ee101da9c349e874f9ebc0` before this documentation note

Other worktrees remain for traceability. `D:\projects\StyrkeAnalyse-FDM-worktrees\r4-pr-readiness` is the merged PR branch at `112fe6d`; `D:\projects\StyrkeAnalyse-FDM-worktrees\reconciliation-code` is the older R4 branch at `c302c0f`. Neither is the canonical source checkout.

## Running GUI and runner

The working Docker deployment has not been rebuilt from the merge commit. Its components currently come from different revisions:

| Component | Current source | Runtime details |
| --- | --- | --- |
| Browser frontend | GUI image `styrkeanalyse-fdm:lan-hash-112fe6d-gui`, revision `112fe6d40e8ed617d596c222e4ea16fe7513b0fb` | Container `recon-r4fix-ae671eb-gui`; healthy; host `192.168.1.29:18522` to container port 8000 |
| Python application code | Read-only mount of `D:\projects\StyrkeAnalyse-FDM-worktrees\reconciliation-code`, branch `fix/reconcile-prehardware-r4-diagnostics`, commit `c302c0f4395043706c3bba17a75400d83eca8131` | Mounted at `/workspace` in both containers; `PYTHONPATH=/workspace/src` makes this checkout the imported Python code |
| Runner image | Image `styrkeanalyse-fdm:r4fix-ae671eb-runner`, label revision `ae671ebc6d71f9778c99bee2664eb8209dbeda3d` | Container `recon-r4fix-ae671eb-runner`; healthy; port 8020 is internal; Docker socket is mounted for allowlisted stages |

Both containers use the existing `recon-r4-d35cdd0-data` volume. The GUI is bound to the host's Ethernet address at `192.168.1.29:18522`; it has no application sign-in. Keep it on a trusted network. The runner has Docker socket access.

The GUI root and `/api/health` returned HTTP 200 after PR #16 was merged. The separate Wi-Fi check used Marcus_Laptop and completed the synthetic `SYN-001` bending review through this working deployment. That check supports the LAN workflow; it does not make the mixed-revision deployment equivalent to a same-commit build.

**Do not label the running stack as a single `main` build.** Its frontend is from the PR head, its mounted Python application is from the older R4 worktree, and its runner image was built from an intermediate commit. The repository checkout at `D:\projects\StyrkeAnalyse-FDM` is the authoritative code baseline. When the runtime is next rebuilt, build the GUI, runner, and required stage images from one clean `main` revision, keep the existing data volume, and record the resulting image labels and health checks here.
