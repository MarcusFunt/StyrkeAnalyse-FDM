# R4 live-source Docker configuration

> Historical configuration snapshot. The current post-PR runtime, including the frontend image revision and the older mounted backend checkout, is recorded in [Current R4 baseline](R4_Current_Baseline_2026-12-02.md).

**Recorded:** 2026-12-02, Europe/Copenhagen
**Host:** Marcus's Windows 11 Home PC, build 26200
**Repository:** `MarcusFunt/StyrkeAnalyse-FDM`
**Branch:** `fix/reconcile-prehardware-r4-diagnostics`
**Image source commit:** `ae671ebc6d71f9778c99bee2664eb8209dbeda3d`
**Tested code commit:** `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`. Commits after this are evidence/configuration changes; Python source is unchanged.

## Current checkout and source mount

- Windows checkout: `D:\projects\StyrkeAnalyse-FDM-worktrees\reconciliation-code`.
- Both GUI and runner mount that whole checkout read-only at `/workspace`.
- Docker Desktop resolves the host mount as `/run/desktop/mnt/host/d/projects/StyrkeAnalyse-FDM-worktrees/reconciliation-code:/workspace:ro`.
- Both containers set `PYTHONPATH=/workspace/src`. Verified imports: `/workspace/src/fdm_strength/web.py` and `/workspace/src/fdm_strength/run_jobs.py`.
- Container working directory is `/app`. The GUI's compiled static frontend is at `/app/frontend/dist`, built into the GUI image from the same commit.
- Python code is read from the mounted checkout. Restart the GUI/runner after Python source edits. Rebuild the GUI image after frontend edits.
- Stage containers are not bind-mounted; their images were built from the same source commit.

## Running containers

| Role | Container / image | Image digest | State and endpoint |
| --- | --- | --- | --- |
| GUI | `recon-r4fix-ae671eb-gui` / `styrkeanalyse-fdm:r4fix-ae671eb-gui` | `sha256:c28d8875dcdfbd7a1a6456cec5635838ec2c64b47de6d227e44d5479ebf81601` | Healthy; `127.0.0.1:18522 -> 8000`; open [http://127.0.0.1:18522](http://127.0.0.1:18522). |
| Runner | `recon-r4fix-ae671eb-runner` / `styrkeanalyse-fdm:r4fix-ae671eb-runner` | `sha256:dbe1a1e94bc338ac758408166ef275683ba38d34184d4e1ae165bd76b66f6273` | Healthy; port 8020 is internal to the Docker network only. |

Both image labels report Git commit `ae671ebc6d71f9778c99bee2664eb8209dbeda3d` and `fdm.git.dirty=false`. Container IDs: GUI `02231265ba048cbf8a26a689d68f82ec211fd972f54e499a7b309e3073a3460c`; runner `99bc1fa0744969bb4aab5cdae18048aceac2043df7040c5940747951788478c2`. Both run Python 3.12.16 and use restart policy `unless-stopped`; no CPU or memory limits are configured. Host tooling: Docker Engine 29.9.2; branch virtual environment CPython 3.12.12, `uv` 0.11.21 and pytest 8.4.2.

### Container settings

- GUI command: `python -m fdm_strength.web`, user `gui`, working directory `/app`.
- GUI environment: `FDM_GUI_HOST=0.0.0.0`, `FDM_GUI_PORT=8000`, `FDM_GUI_STATIC_DIR=/app/frontend/dist`, `FDM_GUI_DATA_DIR=/data`, `FDM_RUNNER_URL=http://runner:8020`.
- Runner command: `python -m fdm_strength.runner`, user `0:0`, working directory `/app`.
- Runner environment: `FDM_RUNNER_HOST=0.0.0.0`, `FDM_RUNNER_PORT=8020`, `FDM_RUNNER_DATA_DIR=/data`.
- Both mount the existing named volume `recon-r4-d35cdd0-data` at `/data`, preserving existing job and result data. Docker's volume path is `/var/lib/docker/volumes/recon-r4-d35cdd0-data/_data`.
- Network: `recon-r4fix-ae671eb-net`; runner alias `runner`; runner is `192.168.208.2`, GUI is `192.168.208.3`.
- Runner mounts Docker Desktop's socket at `/var/run/docker.sock` so it can start allowlisted stage images. The socket resolves to `/run/host-services/docker.proxy.sock` in Docker Desktop.
- Health checks: GUI `http://127.0.0.1:8000/api/health`; runner `http://127.0.0.1:8020/api/health`.

## Stage images and build identity

The runner's allowlist uses `styrkeanalyse-fdm:exp-reduction` and `styrkeanalyse-fdm:isotropic-fem`. Both were rebuilt from this checkout and labeled with commit `ae671ebc6d71f9778c99bee2664eb8209dbeda3d`.

- Experimental reduction image: `sha256:70ac92f9c72d44ec0bacd035a133e03bba1e6018cfdc2ba8c6d73d745dd04aba`; Python 3.12.14.
- Isotropic FEM image: `sha256:fc7530d4ba4aba98fc7b7b6d17c53602f6ad1906eadbdd2b5dde137693f39852`; Python 3.12.3 from the pinned DOLFINx image.
- `uv.lock` SHA-256: `08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd`.
- Pinned DOLFINx base: `ghcr.io/fenics/dolfinx/dolfinx:v0.11.0@sha256:2ae4bfbc0d9077268880faf04c72750528bee986c94ab223a2c159969bd56fa8`.
- Build verification: all four GUI, runner, experimental-reduction, and isotropic-FEM image builds completed successfully.

## .env and Jupyter token

No `.env` file was created for the live GUI/runner stack; those two containers do not use Jupyter. The Compose file also defines notebook services, and its required `JUPYTER_TOKEN` interpolation must be set before Compose can parse the file.

The root `.env.example` should contain:

```dotenv
JUPYTER_TOKEN=replace-with-a-long-random-token
DOLFINX_IMAGE=ghcr.io/fenics/dolfinx/dolfinx:v0.11.0@sha256:2ae4bfbc0d9077268880faf04c72750528bee986c94ab223a2c159969bd56fa8
FDM_DEPENDENCY_LOCK_SHA256=08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd
```

Generate your own token locally in PowerShell from the checkout root:

```powershell
$token = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
@"
JUPYTER_TOKEN=$token
DOLFINX_IMAGE=ghcr.io/fenics/dolfinx/dolfinx:v0.11.0@sha256:2ae4bfbc0d9077268880faf04c72750528bee986c94ab223a2c159969bd56fa8
FDM_DEPENDENCY_LOCK_SHA256=08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd
"@ | Set-Content -Encoding ascii .env
```

The token is a locally generated secret that Jupyter accepts as its login token; it is not obtained from an account or service. Use it at `http://127.0.0.1:8888/lab?token=<your-token>` when the `analysis` service is running. The `fenicsx` and `rve` notebook services use the same token at ports 8889 and 8890. The optional `LOCAL_UID`, `LOCAL_GID` and `OMP_NUM_THREADS` values default in `compose.yaml`.

Keep `.env` private. Git ignores it, and `.dockerignore` now excludes `.env` and `.env.*` from build contexts. The live GUI/runner stack does not need the token or `.env`.

## Verification and state

- GUI root returned HTTP 200; GUI and runner health endpoints returned HTTP 200; both containers report healthy.
- Runner imports `JobStore` from the mounted Windows checkout, including the synchronized read/replace fix.
- Raw Windows full-suite evidence remains the 20-run CRLF/LF matrix at tested source commit `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`; this container setup is a separate runtime smoke check, not another full-suite run.
- The previous `recon-r4-d35cdd0-gui` and `recon-r4-d35cdd0-runner` containers are stopped, not removed. Their data volume was reused. Separate CASES containers were left untouched.
- The repository's default Compose GUI mapping is port 8010; the live-source instance deliberately uses 18522. The running containers have no Compose project labels and were created as a separate Docker network/container stack.


## LAN access addition — 2026-12-02

- Marcus's PC is connected through its Realtek 2.5GbE Ethernet adapter at DHCP address `192.168.1.29`, gateway `192.168.1.1`. Its Wi-Fi adapter is disconnected. Devices joined to the same home LAN can open the GUI at [http://192.168.1.29:18522](http://192.168.1.29:18522), provided the router is not isolating Wi-Fi clients from wired devices.
- The active GUI container now publishes `192.168.1.29:18522 -> 8000/tcp`. It retains image `styrkeanalyse-fdm:r4fix-ae671eb-gui`, the read-only checkout mount at `/workspace`, and the existing `recon-r4-d35cdd0-data` volume at `/data`. Runner container and network are unchanged; runner has no host-published port.
- The previous loopback-only GUI is preserved stopped as `recon-r4fix-ae671eb-gui-loopback-backup-20261202` for rollback. No data volume was removed or replaced.
- Ethernet uses DHCP, so its address can change. Reserve `192.168.1.29` for this PC in the router if the address needs to remain stable; otherwise update the container's published host address after a lease change.
- The effective Windows Firewall policy defaults to inbound block, but the existing Docker Desktop Backend rule allows inbound TCP and UDP on any port for Private and Public profiles. No new firewall rule was added. The Docker port is bound to the current Ethernet address. The GUI has no application sign-in/authentication route, so use it only on a trusted network.
- Host-side smoke check at 2026-12-02 16:24 CET: container healthy; `GET /api/health` and `GET /` both returned HTTP 200 through `192.168.1.29:18522`; runner has no host port mapping. A separate Wi-Fi client was not available for a cross-device check.
- This sets up network reachability for an ESP32-family board on the same LAN, but the application currently imports captured CSVs and does not provide a live acquisition/telemetry endpoint or ESP32 firmware. Direct measurement logging requires implementing that recorder protocol and its channel/calibration metadata before the rig is connected.


## Blank-page correction — 2026-12-02

- The first LAN check confirmed HTTP 200 but did not exercise the JavaScript UI. Chrome's console identified the cause: `crypto.randomUUID is not a function` on the plain-HTTP LAN origin. The Ethernet binding was not the cause.
- Frontend commit `8001477cadbc8d03402944769ac3eded15601523` keeps `crypto.randomUUID()` when available and uses a UUID v4 fallback based on `crypto.getRandomValues()` when it is unavailable on an insecure LAN origin.
- `npm run build --prefix frontend` passed (TypeScript and Vite production build). Docker image build passed as `styrkeanalyse-fdm:lanfix-8001477-gui`, image ID `sha256:59149c85e546ca113fe019dd2eb29f10a2171d454df17e0ce0b5c534d09d7979`; image labels identify the clean source commit above.
- The active GUI was recreated from that image and remains bound to `192.168.1.29:18522 -> 8000/tcp`. On Chrome at that URL, the workspace now renders; a fresh reload produced no new console warning/error entries. The old blank-page container remains stopped as `recon-r4fix-ae671eb-gui-lan-blank-backup-20261202`.
- The check used Marcus's connected Chrome session on the host. A separate phone or Wi-Fi client was not available, so cross-device reachability is still not independently confirmed. No full application test suite was run.
