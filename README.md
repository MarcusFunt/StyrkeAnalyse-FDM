# StyrkeAnalyse-FDM

A research pipeline for testing how much FDM manufacturing information improves
strength and fracture predictions. The project will compare analytical statics,
conventional isotropic FEM, homogenised orthotropic FEM, and eventually local
G-code-informed material fields against measurements from printed specimens.

## SO3A three-point bending

[Run the flexural reduction](docs/sop/Flexure_Workflow.md) or use **Three-point
bending** in the browser with the same native CSV and metadata sidecar. The
[protocol](docs/sop/Flexure_Protocol.md) and [pilot sheet](docs/sop/Flexure_Pilot.md)
describe the experimental profile and the evidence needed for laboratory results.
The [findings ledger](docs/sop/Flexure_Findings_Disposition.md) tracks all 52
readiness findings.

## Current scope and verification status

The active SOP experiment is generic three-point bending (dense flat/upright PLA); the optional sparse elastic holdout is conditional. The next assigned task, when authorized, is A0 baseline verification followed by separately scoped pre-hardware verification using controlled synthetic cases and realistic external published test-only datasets, not physical pilot or new feature development. The [test-data policy](docs/sop/Pre_Hardware_Test_Data_Policy.md) explicitly permits unqualified software exercises with incomplete scientific metadata while keeping all archive-derived outputs out of the SOP. Strict own-experiment qualification remains unchanged. See [current state](docs/sop/Current_Project_State.md), [active plan](docs/sop/01_Software_Development_Plan.md) and [prepared prompt](docs/sop/Codex_Pre_Hardware_Verification_Prompt.md). See the [staged execution contract](docs/sop/Execution_Contract.md) and [progress ledger](docs/sop/Stage_Progress_Ledger.md) for A0–A9, B0–B5 and C0–C5. Revision E v1.6 designates the supplied Dataverse PLA archive as primary external test data and Baker as secondary; see [dataset integration plan](docs/sop/Dataverse_Integration_Plan.md) and [proposed contract](docs/sop/Dataset_Integration_Contract.md). D0–D7 separately assigned, not implemented. No own machine exports or approved installed calibration records are available. The [parallel computational research track](docs/sop/Computational_Research_Track.md) remains active at project level: P1 isotropic/orthotropic bending and G-code-informed representations, P2 voxel/RVE references and P3 advanced fracture/time-dependent research. This is separate from the immediate verification prompt; no new model implementation is claimed.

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

The active flexure GUI route uploads the native CSV and a JSON sidecar to the formal experimental stage, displays the backend trace and metrics, and supports reopening Runs and downloading evidence. The standalone CLI shares the versioned reducer; campaigns package portable evidence and declared orientation contrasts; existing freeze/score commands support optional elastic holdouts. The reducer consumes engineering-valued channels and handles units, signs, tare, origin, compliance and eligibility. Raw sensor fitting/conversion is not exposed by the flexure schema. See the current state and workflow for the distinction.

The legacy tensile GUI workflow imports tensile CSV/TSV files, validates column mappings and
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

Physical rig acquisition and approved instrument-calibration records are
not implemented in the audited repository. Keep the recorder and rig safety
controls independent of the container solver; export compatible measurement
files and traceable calibration metadata for the existing reduction stage.
The SOP acquisition/recording work is specified in [the execution plan](docs/sop/01_Software_Development_Plan.md).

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

## Parallel computational research pipeline (not required for the SOP experiment)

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

Current software baseline: [b550adf](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/commit/b550adfe77f5e68a20c2c5bed5bc9bf620184a9d) (PR #15); [Verify 46439106110](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/46439106110) succeeded at that SHA. Documentation refresh only; no new tests or physical results.

Start with [SOP index](docs/sop/00_README.md), [current state](docs/sop/Current_Project_State.md), [active plan](docs/sop/01_Software_Development_Plan.md), [active timeline](docs/sop/03_Active_Timeline_and_Milestones.md), [living log](docs/sop/04_Development_Log.md), and [AGENTS.md](AGENTS.md). Historical research roadmap and solver references remain valuable but cannot override flexure-first scope. Verify existing software before the rig; identify missing calibration/acquisition functions separately; supervised native exports and own experiments follow physical approval. Keep the active numerical research lane isolated from Prompt A; use separately assigned work and conditional infrastructure. See [computational research track](docs/sop/Computational_Research_Track.md). Friday 4 December readiness conditional, Wed 9 December software freeze, Thu 10 December evidence freeze, Sun 13 December 14:30 official deadline.
