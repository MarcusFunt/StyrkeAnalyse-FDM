## 15. Hardware and memory budget

### 15.1 User-supplied hardware

- CPU: Intel 13th-generation Core i5, **exact model not yet established**.
- RAM: 32 GB system memory (prior conversation identified DDR5; capacity is user-confirmed in this chat).
- GPU: GeForce RTX 3060, 12 GB VRAM.
- Host: Windows 11 with WSL2/Docker development workflow.
- User goal: allow most of the PC's hardware to be used; prefer high-quality simulations over ultra-fast interactive results; per-run target ~5 hours, with multi-day unattended queue completion.

### 15.2 Important memory distinction

The binary mesh and field output may occupy less than the **working set** of the solver. FEM needs DOF maps, stiffness storage or matrix-free stencils, preconditioner/factors, state at quadrature points, nonlinear tangents, ghost vectors, checkpoint buffers, linear-solve work and potentially image/visualization copies.

For a linear 3D problem, DOF ≈ 3×(number of active displacement nodes); phase-field adds damage DOFs and often extensive material history. A sparse direct factorization can use far more memory than the initial sparse matrix. A matrix-free or iterative approach can greatly reduce this cost for suitable problems.

### 15.3 Approximate qualitative memory feasibility

These are **unbenchmarked qualitative planning ranges** for standard elastic 3D problems, not promises:

| Active displacement DOFs | MUMPS direct | Iterative/preconditioned |
|---:|---|---|
| 100k | Usually comfortable | Comfortable |
| 500k | Often feasible | Usually comfortable |
| 1m | May become expensive | Often feasible with adequate method |
| 3m | Often impractical on 32 GB direct | Potentially feasible, matrix/preconditioner dependent |
| 10m | Generally impractical for this direct setup | Challenging; matrix-free and good conditioning often necessary |

Element order, quality, connectivity, time-increment count, preconditioner storage and additional fields matter. Measure peak resident set size, working-set growth and checkpoint cost on each test.

### 15.4 Proposed WSL2 settings

Microsoft documents a conventional WSL2 VM default memory maximum of 50% of host RAM [H01]. A planning example:

```ini
# %UserProfile%\.wslconfig (conventional WSL2 VM)
[wsl2]
memory=24GB
swap=8GB
```

Then from PowerShell `wsl --shutdown`, restart the relevant backend, and verify limits *inside the actual solver container*. **Note:** newer Microsoft WSL 'container settings' modes describe different resource controls that do not necessarily obey `.wslconfig` [H02]. Docker Desktop may impose additional constraints. The 24 GB setting should be treated as a starting experiment, not universal advice to apply blindly to every Windows/Docker mode.

### 15.5 Container allocation starting point

For a 32 GB host, use one expensive container with an initial RAM limit around **20–22 GiB**, leaving room for Windows, Linux VM, Docker, file cache and queue frontend. Give the worker appropriate CPU limits based on measured i5 topology, not guesses about 13th-generation core count. Increase or decrease budgets using peak-RSS measurements. Avoid two simultaneous memory-hungry MUMPS jobs until measured safe.

### 15.6 RTX 3060

The 12 GB VRAM is separate from system RAM. Current production DOLFINx FEM uses PETSc MUMPS on CPU and has no automatic CUDA acceleration. PETSc has CUDA vector/matrix support in appropriate builds [H03]; whether a particular nonlinear FEM path benefits depends on assembly, matrix types, preconditioning, data transfer and precision. A GPU path must be benchmarked and verified independently.

### 15.7 Disk and backup

Multi-day queues need enough persistent SSD space for input bundles, binary solution fields, damage histories and checkpoints. Use automatic disk-low-watermark admission control, compression for suitable data and retention rules. Write checkpoints atomically and checksum artifacts. If this is a school-critical project, maintain an off-machine copy of source code and **critical experiment/simulation results**, especially when leaving the PC unattended.

---

## 16. Runtime, numerical scaling and solver strategy

### 16.1 Distinguish run duration and simulated time

- **Wall time:** real hours required for numerical computation.
- **Physical time:** seconds/hours/weeks of creep or fatigue history being represented.
- **Batch duration:** time for a queue of many independent jobs to complete.

A creep experiment lasting a month does *not* require a month of compute, and a queue running over three days does *not* imply each simulation individually takes three days.

### 16.2 Planning targets, not benchmarks

| Model/run type | Proposed default target | If over target |
|---|---|---|
| Analytical/CLT | Seconds | Investigate obvious implementation regression |
| Baseline isotropic or orthotropic tensile | <15 min for normal research mesh | Inspect direct solver fill-in and mesh |
| Nonlinear bending/yield | ~15–90 min | Adaptive increments, better preconditioner |
| Viscoelastic history | ~15 min–3 h | Better time discretization and state update |
| Small interface CZM | ~30 min–4 h | Reduce domain/number interfaces; validate load-step control |
| Selected phase-field fracture | ~1–5 h | Start 2D/local and refine adaptively |
| Fatigue with crack-growth law | <5 h target | Avoid every-cycle full FEM if scientifically justifiable |
| Full fine-scale 3D bead-resolved fracture | May exceed budget | Restrict to RVE/submodels |

These are **design-budget suggestions** from the conversation, not measured runtimes on the user's actual CPU. Some physically complex cases will exceed them even with 32 GB RAM.

### 16.3 Time-budget policy

Target ~5 hours per attempt; consider a configurable 6–8 hour hard cap for exploratory heavy jobs, not automatically for all stages. When a job exceeds its allowed budget, record **time_budget_exceeded** and preserve a recent *valid* checkpoint/diagnostics. Do not return an unfinished damage state as a succeeded prediction.

A batch should be allowed to continue to the next independent simulation after one failure, subject to dependency rules and resource safety. Paused/failed tasks should be recoverable or explicitly marked irrecoverable.

### 16.4 Numerical strategies

- **First optimize model scope:** 2D proof, coarse 3D, local submodel/RVE. Avoid a 50-million-element global mesh simply to resolve a notch.
- **Then mesh and error control:** validate P1/P2 or HEX8 convergence, traction/energy balance and phase-field length-scale resolution.
- **Then solver choice:** compare MUMPS baseline with iterative PETSc configurations; validate residual and output quantities, not only `KSP converged`.
- **Adaptive loading:** small increments near damage onset, larger when response is smooth. Nonlinear solvers must never silently skip unstable branches.
- **Adaptive physical time:** choose increments based on material relaxation times and loading history; confirm time-step convergence.
- **Checkpointing:** save only converged, internally consistent nonlinear states except for explicitly labeled diagnostic snapshots.
- **Local refinement:** target actual stress gradients and fracture process zone; preserve appropriate element quality and conformity.
- **Parameter sweeps:** run cheap versions first, select a subset for expensive physics based on documented criteria.

### 16.5 GPU optimization is not the first milestone

Profile first. If sparse factorization is the bottleneck, try an appropriate iterative solver. If Python geometry parsing dominates, optimize that stage. If nonlinear material-law integration dominates, vectorized/compiled constitutive update may matter. GPU migration should answer a measured bottleneck, not serve as a decorative 'supports RTX' checkbox.

---

## 17. Existing queue: audit of reliability problems

This part of the conversation materially changed the recommended architecture: the user **does not require instant results**, and specifically expects to enqueue simulations, leave the computer for days, and return to completed runs. The appropriate design goal is therefore **long-duration reliability**, not only low solver latency.

### 17.1 Existing architecture, directly observed

`run_jobs.py` [P08] defines a persistent JSON-backed `JobStore`, immutable-style `RunJob` schema, and statuses `queued`, `running`, `succeeded`, `failed`. The runner [P07] creates a `ThreadPoolExecutor(max_workers=1)` and accepts submissions asynchronously. Source code writes a job status before adding execution to the Python thread pool.

`DockerStageExecutor` creates a container with:

- A pinned/verified image identity and stage contract.
- `network_mode="none"`, read-only root, dropped capabilities, unprivileged user, PID limits and explicit resource budgets.
- In-memory tmpfs for `/work` and `/tmp` (the work directory is 1 GiB for current FEM stage).
- Copies inputs into the container and collects output artifacts.
- A timer that kills execution when the stage timeout is reached (600 seconds for current isotropic FEM).
- On normal completion, content-addressed artifacts and provenance.

This is a defensible isolation/provenance design for short scientific jobs. It is not yet a robust unattended multi-day scheduler.

### 17.2 Specific observed deficiencies

**Problem 1 — persisted job state but not a fully durable execution request.** The worker receives a Python `submission` object in an in-memory executor task. The durable `RunJob` stores status, IDs and error, not the complete runnable payload. A restart can leave no safe way to reconstruct queued work.

**Problem 2 — startup fails outstanding work.** `JobStore.fail_interrupted()` converts both queued and running jobs to failed on service startup with the message 'runner restarted before this job completed'. This explicitly avoids false success claims but does not meet the new resume-after-days goal.

**Problem 3 — hard-coded short resource policy.** Current stage timeout 600 s, 2 CPU, 4 GiB. Heavy fracture stages need a separate policy, and model-specific memory decisions should be controlled by the server, not arbitrary frontend commands.

**Problem 4 — no durable checkpoint.** Temporary container `/work` is RAM-backed. When container exits or is removed, partial state is gone unless explicitly uploaded as successful output. This is especially dangerous in nonlinear damage and viscoelastic history solvers, where recomputing from zero can cost hours.

**Problem 5 — fragile output ingestion at scale.** The execution-environments document [P04] itself lists disk-backed/streamed artifact ingestion as future work before very large fields and voxel outputs. Reading giant tar archives into controller memory can become a memory bottleneck.

**Problem 6 — limited cancellation/priority control.** The current schema has only four states, with no first-class `cancelling`, `cancelled`, `retry_wait`, `checkpointed`, `time_budget_exceeded`, or dependency-blocked state. These states should be defined precisely rather than implied by text errors.

**Problem 7 — one worker by design.** Single worker is actually desirable on 32 GB RAM for heavy nonlinear FEM, but serial execution must not depend on one Python process staying alive. Concurrency should be configurable by stage class, memory budget and total CPU, rather than changed to 'many workers' indiscriminately.

**Problem 8 — PC-level failure.** Even a perfectly durable database cannot resume a running computation without checkpoints after Windows sleep, reboot, a power cut, disk full, WSL shutdown or an OOM kill. The scheduler must manage these states honestly.

### 17.3 What should be preserved

- Immutable stage contracts and strict server allowlist.
- Image/commit/dependency locking and source hashes.
- Isolated networkless solver execution and limited privileges.
- Content-addressed artifact storage and hashed, content-addressed provenance (cryptographic signatures are not established).
- GUI as control plane, not scientific engine.
- Existing one-heavy-job-at-a-time operational assumption until RAM usage is measured.

The redesign should **extend**, not discard, this infrastructure.

---

## 18. Proposed durable scheduler and checkpoint architecture

### 18.1 Design requirements

The user should be able to submit a batch, shut their laptop/phone interface, allow the desktop to run for days, and later inspect each job's result. The host PC must remain powered and awake. Jobs should survive controller restarts; if a solver process is lost, the system should resume from a *scientifically consistent* checkpoint where available, or rerun/reject with an explicit reason.

### 18.2 Overall design

```mermaid
flowchart TD
  UI[React GUI] --> API[Runner API]
  API --> VALIDATE[Validate scientific request and allowed stage]
  VALIDATE --> DB[(SQLite WAL durable queue)]
  DB --> SCHED[Scheduler with priority, leases and dependencies]
  SCHED --> RES[Resource budget / admission control]
  RES --> EXEC[Docker stage executor]
  EXEC --> SOLVE[DOLFINx / CZM / creep / phase-field / VOLCO]
  SOLVE --> CKPT[(Persistent checkpoint directory)]
  SOLVE --> LOG[(Progress and diagnostics)]
  SOLVE --> ART[(Immutable content-addressed results)]
  ART --> API
  LOG --> API
  CKPT --> SCHED
  SCHED --> DB
```

### 18.3 Database rationale

SQLite in WAL mode is likely adequate on a single desktop with one/small number of worker processes. It provides transactions and explicit claim/recovery semantics without introducing Redis/PostgreSQL/Kubernetes. Keep the database on a local Linux filesystem rather than relying on fragile multiple-machine network file locking. Use a single scheduler owner or transactional leasing.

Proposed entities:

```text
study
  id, version, name, created_at
job
  id, immutable_request_digest, stage_id, stage_image_digest,
  state, priority, created_at, updated_at, max_wall_s,
  resource_class, retry_count, retry_limit, worker_lease_id,
  lease_expires_at, last_checkpoint_digest, error_code
job_dependency
  parent_job_id, child_job_id, required_parent_status
job_attempt
  attempt_id, job_id, attempt_number, started_at,
  ended_at, worker_id, container_id, exit_code, terminal_reason,
  last_progress, peak_rss_bytes, cpu_seconds
checkpoint
  digest, job_id, attempt_id, created_at,
  physics_step, solver_state_version, mesh_digest,
  material_profile_digest, image_digest, path, verified
artifact
  sha256, media_type, byte_size, storage_path, retention_class
run
  immutable success/failure scientific envelope linked to job/attempt
```

This is a **proposed schema**, not code already in the repository. Add migrations, indexes for scheduling, and constrained state transitions. Avoid duplicating large input binary blobs in SQLite; store hashes and payload objects in durable content-addressed storage.

### 18.4 Durable submission invariant

A submission is acknowledged only after the immutable request and job record are committed. The UI can be closed immediately; the scheduler can rehydrate work from the database later. If two identical submission retries arrive due to a network glitch, an idempotency key should prevent accidental duplicate multi-hour runs.

### 18.5 Worker leases and startup recovery

Use worker leases/heartbeats to distinguish active jobs from orphaned work. On restart:

1. Reopen persisted job DB and inspect the state of every nonterminal job.
2. Compare lease expiry and Docker container identity.
3. For an alive, valid container/attempt, adopt or monitor the running process where architecture allows it.
4. If the process is gone, inspect its most recent verified checkpoint.
5. If compatible checkpoint exists, transition to a deliberate `resume_pending` or requeue attempt.
6. If not resumable, mark `interrupted` (or retry from beginning only under explicit policy), retaining all logs/diagnostics.
7. Pending queued jobs must simply resume scheduling, not automatically fail merely because the controller restarted.

Do **not** make a job appear successful based solely on a partial file's presence. Do not start duplicate attempts for the same leased job without fencing the previous attempt.

### 18.6 Solver checkpoint content

For history-independent linear elasticity, checkpointing the *solved result* may be enough, and rerunning short linear solves is often cheaper than serializing all solver internals.

For **viscoelasticity/plasticity** preserve:

- Mesh identity, element/quadrature layout and mapping.
- Converged displacement and (if needed) velocity or temperature fields.
- Internal branch stresses/strains, plastic/creep strain tensors and hardening variables at the integration points.
- Current physical time/load increment and applied history state.
- Material profile, algorithm version, precision and time-step policy.

For **CZM** also preserve interface damage, maximum opening history, internal contact state and any mixed-mode history variables.

For **phase-field** also preserve damage field `d`, irreversibility/history field, load-step position, previous converged coupled solution and any algorithm-specific trial/state variables.

Atomic rename alone is not a guarantee of persistence through power loss: synchronize file contents and directory metadata where supported, keep staging and final destinations on the same filesystem, and verify recovery with interrupted-write tests.

A checkpoint is **valid only if** all related fields were committed together from a converged step or another explicitly restorable state, and hashes/versions match. Store checkpoints atomically using temporary file + fsync/rename or content-addressed directories with a final manifest commit. Distinguish checkpoint from visualization snapshot.

### 18.7 Progress reporting and scientific correctness

For an incremental solve, progress can reasonably display `accepted increment 40 of 120 planned`, current physical time, current force/displacement and convergence metrics. The percentage must be labeled **planned-step progress**, not a trustworthy ETA, because nonlinear step rejection/refinement can add work. Expose:

- Current stage and model.
- Accepted/rejected increments and maximum planned count.
- Iteration count, current residual and residual trend.
- Memory/RSS and disk use.
- Last checkpoint age/size.
- Solver warnings: nonphysical tensor, indefiniteness, excessive element distortion, damage localization and energy imbalance.
- Wall time used and configured limit.

### 18.8 Cancellation, retries and failure types

Stopping a running nonlinear solve should request a safe end at the next converged checkpoint, with an escalation timer for hard termination. A cancelled job remains **cancelled**, not failed or succeeded. A timeout is a different terminal reason than solver nonconvergence, OOM, user cancel or a bad scientific input.

Suggested failure codes: `invalid_input`, `verification_failed`, `nonconverged`, `time_budget_exceeded`, `out_of_memory`, `disk_full`, `interrupted`, `checkpoint_incompatible`, `cancelled`, `internal_error`.

Retries should be selective: a crash may be retried if safe; a physically unstable boundary condition or invalid stiffness tensor should not be automatically repeated indefinitely. Every attempt must remain traceable.

### 18.9 Resource scheduling

For one desktop, a simple weighted scheduling policy is preferable:

- Lightweight analytical/report stages can execute concurrently with a heavy solver if measured safe.
- Only one expensive 3D nonlinear job at a time initially.
- Count real peak RSS and WSL/host overhead, not just requested memory.
- Reserve disk headroom for several checkpoints.
- Allow queue priorities, but prevent starvation of older work.
- Respect dependencies, for example RVE homogenization must finish before the whole-part local-property FEM.
- Add batch-level stop rules if the first several parameter combinations reveal invalid modeling assumptions, instead of consuming days on doomed sweeps.

### 18.10 User-friendly queue controls

Submit/run/pause scheduling, change priority while queued, cancel pending/running jobs, duplicate a run with modified material parameters, replay exact provenance, resume compatible checkpoints, review all warning messages, and export a complete study package. Arbitrary code/commands must **not** come from the browser input.

### 18.11 Preflight tests for unattended operation

- Reboot controller with queued jobs; ensure no jobs lost.
- Kill runner during an active job; ensure recovery labels are correct and no double execution.
- Kill container after a valid checkpoint; resume and compare output to uninterrupted reference.
- Fill disk artificially up to a safety watermark; reject new heavy jobs cleanly.
- Force memory pressure; confirm output distinguishes OOM from numerical failure.
- Cancel during Newton iterations; ensure no corrupt checkpoint is presented as valid.
- Upload/download large field files without exhausting controller RAM.
- Leave at least a day's batch running under the actual Windows power/sleep policy.

### 18.12 Alternatives deliberately not selected

- Kubernetes: unnecessary orchestration complexity for a single PC; revisit only with real multi-node needs [P04].
- External Celery/Redis by default: possible but introduces additional services and recovery surfaces; SQLite worker leasing is enough initially.
- Browser-side heavy computation: bad for unattended long jobs and reproducibility.
- A single unbounded Python thread pool: not a durable queue.
- Deleting all partial outputs on failure: prevents diagnosis, wastes expensive work.

---

