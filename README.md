# StyrkeAnalyse-FDM

A research pipeline for testing how much FDM manufacturing information improves
strength and fracture predictions. The project will compare analytical statics,
conventional isotropic FEM, homogenised orthotropic FEM, and eventually local
G-code-informed material fields against measurements from printed specimens.

The GUI has no application sign-in. Bind it to loopback by default; expose it
only on a trusted LAN until access controls are reviewed. The development
runner may have Docker socket access. See the [operating and verification limits](docs/sop/R4_PR_Readiness_Notes.md).

[Current R4 baseline and live Windows setup](docs/sop/R4_Current_Baseline_2026-12-02.md)

## SO3A three-point bending

[Run the flexural reduction](docs/sop/Flexure_Workflow.md) or use **Three-point
bending** in the browser with the same native CSV and metadata sidecar. The
[protocol](docs/sop/Flexure_Protocol.md) and [pilot sheet](docs/sop/Flexure_Pilot.md)
describe the experimental profile and the evidence needed for laboratory results.
The [findings ledger](docs/sop/Flexure_Findings_Disposition.md) tracks all 52
readiness findings.

## What is implemented now

The project separates three interactive development environments from the GUI,
runner, and formal scientific stage images:

- `analysis` provides Python 3.12, scientific Python, JupyterLab, and the
  solver-independent test suite.
- `fenicsx` provides DOLFINx/PETSc/MPI, CalculiX, Gmsh, and JupyterLab.
- `rve` provides Python 3.10 and JupyterLab as an extension point for future
  voxel and homogenisation work. It does not currently contain VOLCO or fedoo.
- `gui` serves the browser interface, edits campaign workspaces, and proxies Run
  and artifact requests without doing mechanics calculations.
- `runner` owns a server-side allowlist of scientific stages, queues work
  asynchronously, stores immutable Run records and content-addressed artifacts,
  and invokes stage images through the Docker engine. Browser requests cannot
  choose arbitrary images, commands, or resource limits.
- `exp-reduction` is the first one-shot scientific stage image. It preserves
  the uploaded CSV bytes and emits result and stage-provenance artifacts.
  Campaign reduction consumes the immutable result artifacts of the selected
  specimen Runs rather than recalculating from editable workspace row copies.
  `gui` can be shared privately over Tailscale Serve while bound to host loopback.
- `isotropic-fem` is the formal one-shot `fdm-l2-isotropic` stage image. It
  runs verified linear-elastic rectangular and ASTM D638 Type I/IV/V tensile
  models and returns result, field, mesh and provenance artifacts.
- `fdm_strength.toolpath` parses supported linear G-code moves into an immutable,
  hashed, millimetre-based `ToolpathModel`. It records deposition and travel
  vectors; curved moves and unresolved coordinate transforms fail explicitly.

The GUI workflow imports tensile CSV/TSV files, validates column mappings and
specimen dimensions, and stores a versioned campaign/specimen record with test,
print, sensor, compliance, and input-file hash metadata. It computes a nominal
tensile baseline and a chord modulus per eligible physical specimen, then shows
mean, sample standard deviation, coefficient of variation, and the five-specimen
replicate-readiness check. This is deliberately not called model-validation
readiness: solver verification, calibration/validation separation, and held-out
prediction evidence are separate gates. Desktop saves use revisions to detect
conflicting edits; deleted studies can be restored during the selected retention
period. The specimen geometry panel now includes checked ASTM D638-22 Type I,
Type IV, and Type V presets for nominal gauge width, gauge length, and the
3.2 mm reference-CAD thickness; physical specimen reductions should still use
measured printed width and thickness.

The formal isotropic FEM page supports both the original rectangular
verification coupon and full analytic ASTM D638 Type I/IV/V dog-bone solids.
D638 runs use the checked package dimensions, a measured thickness, and a
uniform end-face traction corresponding to the requested axial force. The Run
records the standard revision and nominal geometry source separately from
solver verification or experimental validation.

Solver-independent reference modules now cover tensile and three-point-bend
formulas, classical laminate theory, general 3D orthotropic stiffness (with a
transversely isotropic specialization) and failure-index calculations, plus
analytical fracture conversions and a
bilinear cohesive envelope. These are calculation references with unit tests;
they are not validated simulation models.

`uv.lock` pins the ordinary project dependencies. The notebook services mount
the working tree for development; formal simulation runs must use baked images
and record their provenance.

**Acquisition status (10 December 2026).** The [active flexure workflow](docs/sop/Flexure_Workflow.md)
includes a draft [Black Pill sensor-only USB recorder](docs/sop/BlackPill_USB_LoadRig.md).
Preserve and review the original capture bundle before reduction. Force alignment is a trend,
not fracture-peak evidence; shaft-derived travel is not direct specimen deflection.
Installed calibration and hardware acceptance remain pending. A
[separate opt-in bench target](firmware/blackpill_f401cc/BENCH_MOTION.md)
is for unloaded, uncoupled motor commissioning only, not assembled-rig motion.
The recorder and physical safety controls stay independent of the container solver.
The [synthetic 3PB acquisition generator](scripts/synthetic_acquisition_v2_1/README.md) creates protocol-2-shaped scenarios from a bundled model and declared sensor assumptions. Its output is synthetic workflow data only; it is not device capture, calibration, or SOP experimental evidence.

For this project use Python **3.12** with the committed lockfile (the GUI and runner
images use the Python 3.12 line). Do not use the separate Python 3.14 analysis
workspace for this repository. For a local fallback without the app, see the
[Python 3.12 golden-run rehearsal](docs/sop/Flexure_Workflow.md#python-312-golden-run-rehearsal).

The toolpath model is an initial M7 data layer only. It does not infer bead
width, porosity, or local material properties, and it is not yet registered to
specimens or mapped onto a mesh. When timing-aware printer-motion boundary
conditions become relevant, add `pyGCodeDecode` as a separately pinned Git
dependency and record its commit in the simulation provenance.

## Quick start: Windows + WSL2

1. Install Docker Desktop with the WSL2 backend, then install the VS Code
   **Dev Containers** extension if you want to use the FEniCSx Dev Container.
2. Clone the repository into the WSL filesystem (for example
   `~/projects/StyrkeAnalyse-FDM`), not under `/mnt/c`.
3. In the WSL terminal, configure a Jupyter token and local user IDs:

   ```bash
   cp .env.example .env
   # Replace the example value with a long random token before starting Jupyter.
   export LOCAL_UID="$(id -u)"
   export LOCAL_GID="$(id -g)"
   ```

   Compose fails with an actionable error if `JUPYTER_TOKEN` is unset. The
   host ports are published only on `127.0.0.1`.

Build and start only the environment you need. Each `up` command runs the
server in the foreground; open its local URL and enter the token from `.env`:

```bash
docker compose build analysis
docker compose up analysis       # http://localhost:8888

docker compose build fenicsx
docker compose up fenicsx        # http://localhost:8889

docker compose build rve
docker compose up rve            # http://localhost:8890
```

Run the solver-independent tests in `analysis` and verify the solver stack in
`fenicsx` with:

```bash
docker compose run --rm analysis pytest -q
docker compose run --rm fenicsx scripts/verify-environment.sh
```

The RVE service currently supplies Python 3.10 plus JupyterLab only. VOLCO,
fedoo, fibergen, and other specialised RVE tools have not been installed.
Jupyter notebooks are a development interface, not formal simulation runs.
For a notebook result to be reproducible, restart its kernel and run every cell
from top to bottom.

```bash
docker compose build analysis
docker compose run --rm analysis python -c "import numpy, scipy; print(numpy.__version__)"
docker compose build rve
docker compose run --rm rve python -c "import sys; assert sys.version_info[:2] == (3, 10)"
docker compose build fenicsx
docker compose run --rm fenicsx scripts/verify-environment.sh
```

## Run the GUI on the home desktop

The browser interface and its saved studies can run on an always-on desktop. Open
it from a phone or laptop on your Tailscale network; the app itself is not
published to the public internet. Formal runs are queued as persistent jobs and
executed in a network-disabled stage container. The GUI receives a job ID
immediately and polls for completion,
so future FEM/RVE stages do not need to hold one HTTP request open for minutes or
hours. The internal runner needs access to the Docker engine socket to create the
isolated container; Compose does not publish the runner API to the host.

1. On the desktop, clone or update this repository and configure the existing
   `.env` file as described above. Compose requires `JUPYTER_TOKEN` even when
   starting only the GUI because the other notebook services are part of the
   same Compose project.
2. In the shell where you run Compose, record the checked-out revision on the
   images. These labels are copied into immutable stage provenance:

   ```bash
   export GIT_COMMIT="$(git rev-parse HEAD)"
   if [ -n "$(git status --porcelain)" ]; then export GIT_DIRTY=true; else export GIT_DIRTY=false; fi
   ```

   Build the four images and start the GUI plus runner:

   ```bash
   docker compose build gui runner exp-reduction isotropic-fem
   docker compose up -d gui runner
   docker compose ps gui runner
   docker compose logs -f gui runner
   ```

   The GUI listens on host loopback port 8010. Saved studies, queued job records,
   immutable Runs, and content-addressed artifacts share the persistent
   `gui_data` Docker volume. In the app, use **Save on desktop** to keep the
   complete local references. **Export file** creates a portable workspace and
   deliberately detaches desktop-local Run IDs; a future research-bundle export
   can carry Runs and artifacts together.
3. Install Tailscale on the desktop and sign it in to your tailnet. Install it
   on your phone and laptop and sign those into the same tailnet. On the
   operating system that runs Tailscale on the desktop, run:

   ```bash
   tailscale serve --bg 8010
   tailscale serve status
   ```

   Serve prints the private HTTPS URL to open on the other devices. Tailscale
   Serve requires HTTPS certificates to be enabled for the tailnet. For a
   Windows + WSL2 setup, run Compose in WSL and run the Tailscale commands in
   Windows, where Docker Desktop publishes port 8010.

The Compose port stays bound to `127.0.0.1`; Tailscale Serve proxies it to
approved devices on your tailnet. Do not change this to `0.0.0.0` and do not use
Tailscale Funnel. Access follows your tailnet's access policy. The notebook
ports 8888–8890 remain local-only and are not part of this GUI route.

Set the desktop not to sleep while plugged in and configure Docker Desktop to
start when you sign in. Compose uses `restart: unless-stopped`, so the GUI
container comes back when Docker starts. If the desktop is asleep or powered
off, remote access is unavailable.

This release runs tensile baseline, replicate-reduction, and formal isotropic
FEM workflows through the asynchronous scientific runner and stores saved
workspaces on the desktop. The FEM GUI can submit rectangular verification
coupons and checked ASTM D638 Type I/IV/V tensile geometries. Stage provenance v2 records the
resolved image ID, dependency-lock hash, contract and artifact hashes, source
revision, runtime, and CPU/thread allocation for formal reduction and FEM Runs.
The DOLFINx base image is pinned by digest. The [historical Verify CI run
37127467518](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/37127467518)
completed successfully at feature head `ad6e2e5fad6ed812d662f6786a14319777f82bc7`,
including the numerical verification gate and GUI/runner integration. Reproduce
applicable numerical checks for the exact clean source, images and configuration
used for new results. No physical coupon-model validation is established by
that CI run. The GUI itself does not use the GPU, and the existing Compose
configuration does not pass a GPU through to the FEM container.

The runner uses one local asynchronous worker and a server-controlled stage
registry. Job status is persisted; the complete runnable request is not yet a
durable queue contract. Queued/running jobs fail closed if the runner restarts,
rather than being presented as resumed. The current isotropic stage is limited
to 600 seconds, 2 CPUs and 4 GiB; the proposed long-run queue and checkpoint
recovery are separate, unimplemented work. Formal stage images must record
a clean 40-character Git commit, a dependency-lock hash, and their resolved image
identity; builds with unknown or dirty source revisions are rejected.

## Reproducibility rule

The DOLFINx base image defaults to this immutable release digest. If you override
it in `.env`, keep the release digest form; the Dockerfile rejects a floating
tag. The dependency-lock hash must match the checked-out `uv.lock`:

```dotenv
DOLFINX_IMAGE=ghcr.io/fenics/dolfinx/dolfinx:v0.11.0@sha256:2ae4bfbc0d9077268880faf04c72750528bee986c94ab223a2c159969bd56fa8
FDM_DEPENDENCY_LOCK_SHA256=<sha256-of-uv.lock>
```

Formal stage records bind the resolved image ID, lock hash, input/output
checksums, stage contract, entrypoint, resource counts, git state, and timestamps.
The implemented isotropic stage records solver version, mesh, material and
boundary-condition metadata. These hashes establish traceability, not digital
signatures or physical accuracy. Numerical verification and independent physical
validation remain separate gates for predictive claims.

Inspect a saved Run and verify its referenced stage-manifest artifacts from the
runner data directory with:

```bash
fdm-strength provenance --run <run-uuid> --data-root /path/to/runner-data
```

## Planned pipeline

```text
STL + slicer G-code
        ↓
normalised ToolpathModel (linear-motion parser implemented)
        ↓
mesh/material-field mapping
        ↓
analytical | PyNite | DOLFINx | CalculiX
        ↓
prediction vs experimental force/displacement/failure location
```

## Repository layout

```text
src/fdm_strength/      Python package and command-line interface
tests/                 Fast, solver-independent tests
docker/Dockerfile      Scientific analysis image
.devcontainer/         VS Code Dev Container definition
scripts/               Reproducible verification commands
```

## SOP execution context — 30 November 2026

The current development baseline is main at `512a9130e66db0d55cd6c12a38194b8b0ed1d972`. This documentation
revision preserves the earlier code and CI evidence; no new solver or physical
test has been run. Read the [SOP project index](docs/sop/00_README.md),
[software plan](docs/sop/01_Software_Development_Plan.md),
[full corrected research dossier](docs/sop/Research_Dossier/00_Index.md),
[development log](docs/sop/04_Development_Log.md) and
[timeline PDF](docs/sop/03_SOP_Timeline_and_Milestones.pdf).

The user plans three parallel lanes: agent-driven software development,
physical neutral-specimen testing, and academic work. Friday 4 December is a
conditional target for the rig and essential software, Wednesday 9 December is
the planned software freeze, Thursday 10 December is the evidence freeze and
Sunday 13 December 14:30 Copenhagen time is the official submission deadline.

Immediate priorities:

1. Preserve and reproduce the verified isotropic numerical baseline. Record the
   actual source, images, verification command and artifacts.
2. Correct the known signed-peak and loading-window reduction defects after
   regression tests, then establish acquisition and calibration records and
   the stable CSV import path. Physical instrument checks and measurements are
   still needed; use an appropriate supervised fallback machine if necessary.
3. Independently develop the durable queue and restart-recovery path, with
   bounded stateless jobs as fallback.
4. Work on optional directional elasticity and independent reference examples
   in isolated branches. Cohesive fracture, creep, phase-field and G-code
   microstructure are research extensions, not mandatory prerequisites.
5. Freeze usable evidence, report limitations and use the conventional
   hand/WinBeam calculations where applicable. Do not equate imported data,
   software testing or numerical convergence with physical validation.

The detailed long-term research roadmap is in
[roadmap-first-accurate-results.md](docs/roadmap-first-accurate-results.md),
candidate implementations in [reference-implementations.md](docs/reference-implementations.md),
environment contracts in [execution-environments.md](docs/execution-environments.md),
and terminology in [glossary.md](docs/glossary.md).
Read [AGENTS.md](AGENTS.md) before assigning or starting agent work.
