# Execution environments: scientific stages over dependency universes

The tool survey in `reference-implementations.md` identifies incompatible
candidate Python and DOLFINx versions. Separate pinned containers are the
selected reproducibility and integration strategy; version compatibility must
be checked for each candidate rather than assumed.

This document records the image split, the data contract between stages, what
that means for provenance, and an honest assessment of which orchestrator is
worth the trouble.

## Current implementation status — baseline inspected 30 November 2026

The remote main baseline is `512a9130e66db0d55cd6c12a38194b8b0ed1d972`; see the
[corrected research dossier](sop/Research_Dossier/00_Index.md) and
[execution plan](sop/01_Software_Development_Plan.md). This is source readback,
not a fresh numerical test or physical validation.

Compose currently separates interactive development from formal scientific
execution:

| Service / image | Status and contents |
| --- | --- |
| `analysis` | Implemented development environment: Python 3.12, scientific Python, JupyterLab, and ordinary package tests. |
| `fenicsx` | Implemented development environment: DOLFINx/PETSc/MPI, Gmsh, CalculiX, and JupyterLab. |
| `rve` | Implemented development environment: Python 3.10 and JupyterLab only; VOLCO, fedoo, and fibergen are not installed. |
| `gui` | Implemented control plane: React/ECharts UI, editable studies, local study storage, and proxying of job/Run/artifact APIs. It does not execute mechanics. |
| `runner` | Implemented execution control plane: persistent job status, immutable Runs, content-addressed artifacts, provenance checks, and a server-owned allowlist of stage images/commands/resources. Complete durable requests and restart recovery remain open. |
| `exp-reduction` | Implemented one-shot formal stage for tensile specimen reduction and campaign aggregation. Campaign aggregates immutable upstream tensile-Run results rather than editable row copies. |
| `isotropic-fem` (`fdm-l2-isotropic`) | Implemented formal DOLFINx elastic tensile stage for rectangular and ASTM D638 Type I/IV/V geometry; emits result, mesh, fields and solver provenance. Historical CI verification does not imply physical validation. |

The three Jupyter services are interactive development environments. Their
source mounts do not meet the formal simulation reproducibility rule below.
Formal work is submitted to the runner, which creates a network-disabled,
read-only stage container with code baked into the image. The runner returns a
job ID immediately; clients poll the persistent job record until it points to a
completed immutable Run.

Additional scientific stages beyond reduction and isotropic FEM (including
orthotropy, voxel processing, homogenisation, DIC and legacy FEniCS) remain
deferred until their actual implementations are added. Current isotropic limits
are 600 seconds, 2 CPUs, 4 GiB RAM and 512 MiB maximum output. The current
runner marks interrupted queued/running jobs failed on startup; status storage
is not durable runnable-request storage. Keep the acquisition path independent
of long-run recovery. The proposed SQLite/lease/checkpoint design is documented
in the research dossier and is not implemented.

---

## 1. Why the dependency conflicts are real

These are historical source-survey pins, not a fresh inspection of all upstream
repositories. Confirm actual versions and licences before adopting code:

| Project | Requires | Conflicts with |
| --- | --- | --- |
| PhaseFieldX | `fenics-dolfinx==0.11.0` | everything below in this block |
| comet-fenicsx | DOLFINx 0.8.0 (surveyed examples) | DOLFINx 0.11 |
| fenics-constitutive | DOLFINx 0.9.x (dossier source C01) | Host 0.11 |
| Hageman research example | DOLFINx 0.10 (dossier survey) | Host 0.11 |
| anisotropic_phase-field_fracture | legacy FEniCS (`from dolfin`) | both DOLFINx versions |
| GPFniCS, Maurini `damage-course` | legacy FEniCS | both DOLFINx versions |
| VOLCO | Python 3.8–3.10 (stated in README) | DOLFINx images shipping newer Python |
| fibergen | C++/OpenMP build + Python bindings | its own toolchain |
| fedoo (+ simcoon) | own Python stack | — |
| muDIC | Numba, older Python | newest Python |
| pyxel | VTK | — |
| dolfinx_materials | DOLFINx + TFEL/MFront + MGIS | adds a compiled toolchain |

There are several distinct FEniCS API environments in the survey — legacy
2019.1 and DOLFINx 0.8, 0.9, 0.10 and 0.11. Reproduce the pinned reference
example before attempting a port. The Python-version squeeze is independent and just as hard:
VOLCO caps at 3.10 while the current DOLFINx images ship newer interpreters, and
`pyproject.toml` already declares `>=3.10,<3.13`.

So: separate images, and a way to pass data between them. That decision is
forced.

---

## 2. Split formal stages by scientific role and dependency universe

A container per specimen or parameter value would be wasteful; those are Runs,
not environments. But one giant image per broad dependency family is also too
coarse for formal work because it hides which scientific stage actually produced
an artifact. Formal runtime images therefore follow a stable scientific stage
boundary **and** isolate dependency universes when they conflict. Interactive
Jupyter environments may remain broader because they are development tools.

The older coarse development families are:

| Family | Status | Contains / purpose |
| --- | --- | --- |
| `analysis` (`fdm-analysis`) | Implemented development environment | Python + scientific packages and Jupyter; no solver. |
| `fenicsx` (`fdm-core`) | Implemented development environment | Existing DOLFINx + PETSc/MPI + Gmsh + CalculiX, with Jupyter. |
| `rve` | Implemented development environment | Python 3.10 + Jupyter only; no VOLCO, fedoo, or fibergen. |
| `fdm-voxel` | Deferred | Python 3.10 + VOLCO + ciclope + meshio for G-code → voxels → `.inp`/STL. |
| `fdm-homog` | Deferred | fedoo (+ simcoon), or fibergen for RVE → effective 6×6. |
| `fdm-dic` | Deferred | muDIC + pyxel + VTK for DIC and identification. |
| `fdm-legacy-pf` | Deferred; conditional | FEniCS 2019.1 + anisotropic phase-field, only if pursued. |

Notes on the split:

- **`fdm-analysis` is the one that matters most day to day.** It is small, fast,
  and has no solver, so it can run the `unit` test tier in CI and on any machine.
  Everything that does not need a PDE solved should run here. Keeping this image
  solver-free is a design constraint worth defending.
- **Reference tours:** reproduce the relevant example in its original pinned
  environment before porting it into `fdm-core`. Keep reference environments
  isolated; integrate only after tests and licence review.
- **`fdm-homog` may split in two.** fedoo is pure Python; fibergen is a C++ build.
  If they will not co-install cleanly, make them separate images — running both
  on the same voxel array and comparing is a feature, not a problem.
- **`fdm-legacy-pf` is conditional.** Build it only if the anisotropic phase-field
  arm survives the decision in `reference-implementations.md` §6.

---

## 3. The data contract is the actual design work

Once stages live in different containers they cannot share Python objects. Every
boundary becomes a file, so the file formats *are* the architecture. Get this
right and the orchestrator becomes an implementation detail; get it wrong and no
orchestrator saves you.

**Every stage obeys the same contract:**

```text
/work/in      read-only    inputs (previous stage's outputs, raw data)
/work/out     read-write   outputs, including provenance.json
/work/run.json             the run specification for this stage
```

and is invoked as a single CLI command with no interactive state. The runner
owns the command and image through an allowlisted `StageDefinition`; a browser
request cannot supply arbitrary Docker images or shell commands. For the current
stage the runner materialises `run.json` and verified content-addressed inputs
inside the isolated container, validates the declared outputs, then copies those
outputs into the artifact store.

Conceptually the same contract can still be exercised by hand during stage
development:

```bash
docker run --rm \
  -v "$RUN/in:/work/in:ro" -v "$RUN/out:/work/out" \
  <stage-image>@sha256:<digest> \
  <stage-command>
```

**Formats, fixed now:**

| Data | Format | Why |
| --- | --- | --- |
| Scalars, metadata, specs | JSON (pydantic-validated) | diffable, schema-checked |
| Tabular (test runs, sweeps) | Parquet | typed, compressed, hashable |
| Meshes | `.msh` (Gmsh) / `.inp` (CalculiX) | native to both solvers |
| Fields | XDMF + HDF5, or VTU | ParaView-readable from either solver |
| Voxel arrays | `.npz` or Zarr | VOLCO's native output shape |
| Material constants | JSON, full 6×6 plus derived engineering constants | never store only `E1, E2, …` |

That last row matters: store the **full stiffness matrix**, not just the
engineering constants derived from it. The derivation is lossy if the material
turns out not to fit the transversely-isotropic reduction, and you will want to
check whether it does.

**Consequence for M0:** the pydantic schema is no longer an internal
convenience, it is a published inter-process interface. It therefore needs a
`schema_version` field from the first commit, with old records remaining
readable. The Run and stage-contract models now support v1 and v2 records.

---

## 4. Provenance becomes a DAG, not a single record

The roadmap's M0 provenance record assumes one container produced the result.
With a stage pipeline that is no longer true, and "the image digest" is
ill-defined. Run v2 records a list of stages. The current experimental-reduction
stage emits the following v2 manifest shape (solver fields are null for this
non-solver stage):

```json
{
  "run_id": "...",
  "schema_version": 2,
  "git_commit": "...", "git_dirty": false,
  "stages": [
    {
      "stage_id": "experimental-reduction",
      "image_reference": "styrkeanalyse-fdm:exp-reduction",
      "image_digest": "sha256:…",
      "base_image_reference": "python:3.12-slim-bookworm",
      "dependency_lock_sha256": "…",
      "contract_sha256": "…",
      "entrypoint": ["python", "-m", "fdm_strength.exp_reduction_stage"],
      "inputs":  [{"name": "source.csv", "sha256": "…", "size_bytes": 123}],
      "outputs": [{"name": "result.json", "sha256": "…", "size_bytes": 456}],
      "solver_name": null,
      "solver_version": null,
      "mesh_sha256": null,
      "mesh_parameters": null,
      "material_profile_id": null,
      "material_profile_sha256": null,
      "boundary_condition_set_id": null,
      "mpi_ranks": 1,
      "omp_threads": 1,
      "cpu_count": 1,
      "memory_limit_bytes": 1073741824,
      "started_at": "…", "completed_at": "…",
      "runtime_versions": {"python": "…", "pydantic": "…"}
    }
  ]
}
```

The manifest is stored as a content-addressed artifact and linked from the
immutable Run record. The runner verifies it against the saved contract, the
resolved local image ID, the exact input/output bytes, and the executor time
window. The example is a reduction-stage manifest. The implemented isotropic solver
populates and validates its own solver, mesh, material and boundary-condition
metadata. These hashes establish integrity and traceability; cryptographic
signatures are not demonstrated.

The runner uses `styrkeanalyse-fdm:exp-reduction` by default. For an isolated
branch or QA stack, an operator may set `FDM_EXPERIMENTAL_REDUCTION_IMAGE` in
the runner's environment to select a separately built image. The browser cannot
supply this setting, and each Run records the selected reference and resolved
image digest.

Three details that are easy to miss and expensive later:

1. **Record `mpi_ranks`.** PETSc iterative solves are not bit-identical across
   different rank counts. A result reproduced on a different number of ranks can
   differ in the last digits, and if you have not recorded the count you cannot
   explain the discrepancy. Record `omp_threads` for the same reason.

2. **A bind-mounted source directory breaks the digest guarantee.** The current
   `compose.yaml` mounts `.` into the container, which is correct for
   development and wrong for producing results: the image digest no longer
   determines the code that ran. Result runs must use an image with the code
   **baked in**, mounting only data. Keep both modes and make them visibly
   different:

   ```yaml
   services:
     analysis:      # bind-mounts source, for editing
     fenicsx:       # bind-mounts source, for editing
     rve:           # bind-mounts source, for editing
     gui:           # control plane, no mechanics execution
     runner:        # launches data-only formal stage containers
     exp-reduction: # baked one-shot reduction image
     isotropic-fem: # baked one-shot isotropic FEM image
   ```

   Formal-stage baked images and the server's provenance/contract checks enforce
   the reproducibility rule; reruns must still record their actual image and
   source identity.

3. **Pin solver base images by digest and record each built stage image ID.**
   DOLFINx now defaults to the official `v0.11.0` digest in Compose and the
   Dockerfile. Formal stages record their resolved local image ID, even when
   their local build reference is a tag.

---

## 5. Kubernetes: probably not yet, and the decision is reversible

Containers: unambiguously right. Kubernetes specifically: worth questioning.

**What Kubernetes gives you here:** multi-node scheduling, a job queue with
retries, resource limits, and parallel fan-out.

**What it costs:** a control plane, manifests, persistent volume claims and
storage classes, an image registry, RBAC, and a failure surface that has nothing
to do with FDM mechanics. When a pod fails, diagnosing it is slower than
diagnosing a failed `docker run`. On a single workstation — which is what the
README's Windows + WSL2 setup describes — that is overhead against no benefit.

**Where it genuinely earns its place**, and you do have candidates:

- A **real multi-node cluster** is available (school or university). If so, the
  calculus changes completely and K8s is the right answer.
- An **embarrassingly parallel sweep** large enough to matter. The mesh
  convergence study in M4 is exactly this: 5 mesh densities × 2 element orders ×
  2 solvers is 20 independent jobs. Phase-field runs are long. A DIC campaign
  over many image pairs is the same shape.

Even then, note that **multi-node MPI on Kubernetes needs an MPI operator**, and
DOLFINx is an MPI code. At this problem size you almost certainly want one pod
running `mpirun -n N` on a single node anyway, which K8s handles fine but which
also means you are not using the part of K8s that justified the complexity.

**The recommendation is to make the decision late, and cheap.** Build the images
and the CLI contract in §3 now — they are needed under any orchestrator. Run
them with Compose plus a `Makefile` or `justfile` on your own machine. If a
cluster appears, a K8s `Job` manifest per stage is a thin wrapper over the exact
same `docker run` invocation: `image`, `command`, two volume mounts. That is a
config addition, not a rewrite.

If Kubernetes is partly a **learning goal** for the project, that is a legitimate
reason — but declare it as one. The SOP is assessed on the mechanics and the
validation design, so orchestration complexity that is not carrying weight is a
cost against the part being graded.

---

## 6. Practical warnings

- **Image size.** DOLFINx images are multi-gigabyte. Six variants is tens of
  gigabytes. Share a base layer where the dependency sets allow, build only the
  images an arm actually needs, and run a local registry rather than rebuilding.
- **Build them one at a time, against a real task.** Do not build all six up
  front. `fdm-voxel` first, because running VOLCO on real G-code in week one
  tells you whether the M7 arm is feasible at all.
- **Threading determinism.** `OMP_NUM_THREADS: 1` is already set in
  `compose.yaml` and is correct. Set `OPENBLAS_NUM_THREADS` too — NumPy's BLAS
  will otherwise thread independently and change reduction orders.
- **Containers hide non-determinism, they do not remove it.** Pin digests, fix
  thread and rank counts, seed anything stochastic, and record all of it.
- **The separation has a licensing side benefit.** GPL-3.0 tools (VOLCO, fedoo,
  fibergen, FullControl) end up in their own images, invoked as processes rather
  than linked as libraries. Licensing is not a constraint on this project, but
  the boundary is free and worth keeping tidy.

---

## 7. Remaining repository work

The file-based contract, immutable Run/artifact store, baked experimental stage,
allowlisted stage registry, and asynchronous local job queue now exist. The
remaining work should build on that boundary rather than adding mechanics to the
GUI or runner.

In rough order:

1. Add formal FEM stages that record solver/version, mesh hash and settings,
   material-profile hash, and boundary-condition identity in provenance.
2. Pin and build the solver images, then produce the isotropic convergence,
   patch-test, analytical-agreement, and independent CalculiX verification
   evidence before enabling FEM-versus-experiment comparison.
3. Add the FEM workflow to the GUI after the solver interface is stable.
4. Keep stage resource limits and MPI/OMP/OpenBLAS settings in the server-owned
   registry and contract. Add solver-specific provenance fields as stages need
   them.
5. Replace in-memory output-tar collection with streamed or disk-backed
   ingestion before stages produce large meshes, fields, voxel arrays, or DIC
   data. The registry already controls per-stage output/work limits.
6. Publish formal images to a registry and prefer pullable
   `repository@sha256:<manifest>` references. Local builds record Docker image
   IDs; a registry digest is required for replay after local image pruning or on
   another machine.
7. Generate frontend domain types and runtime validation from authoritative
   versioned schemas instead of maintaining the workspace schema twice.
8. Revisit Kubernetes only when a real cluster or a sufficiently large sweep
   justifies distributed scheduling.

The stage contract, immutable Run and artifact stores, v2 provenance, allowlisted
stage registry, and persistent asynchronous local job queue are implemented.
The queue has one worker; after a runner restart, queued/running jobs fail closed
rather than being silently resumed. Development environments still bind-mount
source; formal solver Runs use baked images and a data-only mount.


### Mixed-version rollout: conditional flexure trends

The updated experimental-reduction image advertises the label
`fdm.stage.flexure-trends=2`. The runner checks it separately for the new
operation both in readiness and before formal execution; the GUI also requires
contract 2 in the runner response, so a newer GUI staged ahead of the runner
does not show a false ready state. A valid older stage
image without this label can still run existing reduction operations; it must
not be presented as ready for conditional trends. Build the reduction image,
runner and GUI from the same tested clean revision. Check the per-operation
`/api/runner-status` response and run an isolated trend smoke test before
switching a live instance. Never relabel an old image to mark it compatible.

The branch's early trend previews predate contract 2. They remain readable as
immutable historical records but should not be used as evidence under the new
rules. Refit the original specimen cohort in the new stage for a new result;
do not overwrite the old one.
