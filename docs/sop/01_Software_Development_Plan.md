# StyrkeAnalyse-FDM — agent-driven software execution plan

**Revision:** 2026-11-30 · v1.1 / D — repository-confirmed planning baseline  
**Time zone:** Europe/Copenhagen  
**Scope:** generic polymer test specimens and civilian material-characterization research; the company case in the SOP is an academic, source-critical discussion, not a component-design or manufacturing optimization project.  
**Companion files:** `02_Updated_Research_Dossier.md`, `03_SOP_Timeline_and_Milestones.pdf`, `04_Development_Log.md`.

The [flexure-only decision](04_Development_Log.md#dec-20261130-flexure-001--flexure-only-sop-critical-path) sets the active order. Run the [flexure workflow](Flexure_Workflow.md) on the synthetic fixture, then verify native flat and upright exports against the [supervised pilot gate](Flexure_Pilot.md). After pilot acceptance, export the dense orientation comparison and hand calculations. Consider the sparse holdout when the pilot supports it. The work packages and PDF below retain the Revision D platform planning baseline.

## 0. Start here — handoff for the first agent

1. Read all four documents; read the existing repository's `AGENTS.md` (if present), README, roadmap, execution-environments documentation, and existing tests before changing code. Read the development log before proposing a change. The latest validated decision and the actual repository evidence outrank an old plan; report conflicts instead of silently choosing a side.
2. Inventory actual local and remote refs, `git status`, working tree changes, current branch, active PRs, CI and exact dependency locks. Do not reset, discard, overwrite or assume the October snapshot is the newest. Record findings with the commit hash in the log. Create a dedicated worktree/branch from the confirmed integration base. Preserve user work.
3. Reproduce the existing tests and isotropic numerical gate on the actual environment; save command, exit code, logs, commit and image digests. Audit the recorder integration and the two reported tensile-reduction defects. Do not claim a fresh pass until it has actually run.
4. Establish the data/provenance contract, regression tests and an integration branch. Start WP01–04 in dependency order while separate agents tackle WP05–07. Deliver a stable measurement path before any experimental solver becomes a release dependency.
5. At every handoff append an entry to `04_Development_Log.md` with what changed, test evidence, open limitations, and next action. Use one integration owner to merge log entries and code; no agent may silently rewrite a prior decision or test record.

**First issue to assign:** WP00 baseline discovery + WP01 regression fixtures. These require no physical rig, unblock all agents, and have a clear pass/fail outcome. In parallel the human owner confirms the actual sensor/firmware interface and plans access to a supervised alternative test machine.

## 1. Goals, deadlines and hard boundaries

The SOP has five official requirements, including own orientation experiments, relevant strength calculations, a comparison with corresponding moulded specimens, a company analysis, an economic analysis, and a final evaluation. It does not require the entire research platform. The official deadline is Sunday 13 December 2026, 14:30. The user intends agent-led coding while personally carrying out the engineering and academic work.

| Gate | Target (local) | Definition |
|---|---|---|
| G0 | Mon 30 Nov | Verified checkout inventory, shared scope, worktree ownership, log and release strategy |
| G1 | Wed 2 Dec | Versioned record/import contract frozen; synthetic end-to-end fixture accepted; core regression evidence |
| G2 | Fri 4 Dec | Target: rig and essential software operational, with independently approved physical calibration/safety checks before real testing; fallback equipment available |
| G3 | Mon 7 Dec | First usable experimental dataset, baseline calculations and measured local solver feasibility; commit the working pipeline |
| G4 | Wed 9 Dec evening | Usable results exported incrementally; first complete draft except final integration; no new critical feature merges |
| G5 | Thu 10 Dec | Freeze evidence and model results; export tables, plots, source identifiers and known limitations |
| G6 | Sat 12 Dec | Final SOP review and PDF checks |
| G7 | Sun 13 Dec 14:30 | Official submission deadline; aim to submit earlier |

Friday is a target, not a guarantee. A logger does not certify a machine. Physical reference measurements, rig readiness, laboratory supervision and hardware delivery are user-owned dependencies; agents cannot invent them. If calibration or the rig fails, switch to approved laboratory equipment and CSV import, not an unsafe workaround. Never depend on any unverified model for the required SOP analysis. The project is not an autonomous machine-control system: actuation, force limits, guards, emergency stop and supervision remain independent of recording and analysis software.

## 2. Baseline and evidence levels

The supplied dossier §4 and project review §5 report audit of `main` at `512a9130e66db0d55cd6c12a38194b8b0ed1d972` (12 Oct): Python 159 passed/1 skipped; frontend 57 passed; production build succeeded. The skipped case requires the solver container. Earlier CI run `37127467518` recorded formal isotropic checks and UI integration. These are inherited records, not new executions. No fresh physical machine or rig-acquisition validation is recorded. Do not count the same audit twice as independent corroboration.

Use these labels for every claim: `PROPOSED`, `IMPLEMENTED`, `UNIT_VERIFIED`, `NUMERICALLY_VERIFIED`, `PHYSICALLY_CALIBRATED`, `PHYSICALLY_VALIDATED`, `BLOCKED`, `DEFERRED`, `FAILED`. Qualify by commit, inputs and domain. A model may be numerically verified for an elastic benchmark and physically unvalidated for PLA rupture. Do not collapse these into one green status.

Current stable path: React GUI → runner allowlisted Docker stages → CSV tensile reduction / campaigns and isotropic D638 FEM → immutable artifacts and provenance. Existing analytical orthotropic, CLT, failure and cohesive helpers are not production progressive-fracture solvers. Existing G-code parser is not as-deposited geometry reconstruction. Preserve this distinction in release notes.

## 3. Work breakdown and ownership

Assign actual agent/session IDs and branches in the log; roles below are proposed, not started. Integration owner alone edits shared stage contracts and resolves conflicts; agents should propose contract changes in PRs rather than editing each other's worktrees. Priorities are for the exam window, not scientific importance.

| WP | Priority | Role / branch suggestion | Depends on | Target / acceptance gate |
|---|---|---|---|---|
| 00 baseline & contracts | P0 | integrator / `sop/baseline` | none | G0/G1; pinned clean baseline, test artifacts, schema version and ownership established |
| 01 tensile reduction regressions | P0 | data agent / `sop/reduction` | 00 | G1; signed peak and loading-window tests pass; original samples retained |
| 02 recorder + import | P0 | acquisition agent / `sop/recorder` | 00 contract | G1 synthetic, G2 physical adapter if interface known; recoverable run bundles |
| 03 calibration registry | P0 | data/calibration agent / `sop/calibration` | 00 contract | G2 software; approved real records only after human evidence |
| 04 reliable execution | P0 for long runs | infrastructure agent / `sop/queue` | 00 | G2 restart/replay gate or use stable short-job fallback |
| 05 reference numerical verification | P0 | verification agent / `sop/verify` | 00 | G1 known elastic cases; G3 actual host timings |
| 06 orthotropic elasticity + bending | P1 | mechanics agent / `sop/orthotropic` | 00, 05 | G2 or G3 prototype; only merge verified cases |
| 07 exports & comparisons | P1 | reporting agent / `sop/exports` | 00, 01 | G3/G5; provenance-linked figure/table packages |
| 08 independent reference examples | P1 | research agent / `sop/references` | 00 | G2+; original environments; matched elastic examples and license inventory |
| 09 failure initiation | P2 | mechanics agent / `sop/failure-screen` | 06, data or clearly labeled synthetic inputs | G4 optional; directional initiation only |
| 10 CZM / creep / phase field | P3 | isolated research agents | 05, distinct calibration data | optional benchmark only; no physical claims without corresponding data |
| 11 VOLCO/RVE/local fields | P3 | geometry research agent | 00, 06, license and geometry checks | optional small reference; no main release dependency |

### WP00 — stabilize first

- Record exact git hashes, current test command and execution environment; inspect active changes before adopting baseline. Use repository conventions rather than creating duplicate frameworks. Snapshot or tag only with owner approval. Establish protected integration branch, small PRs, explicit reviewers and a known-good release candidate. Keep the approved baseline runnable at all times.
- Define schema version, unit conventions (N/mm/MPa/s at import, explicit conversion to solver units), sign convention, identifiers, data origin, hash rules, and immutable run envelope. Make migration additive and test older data. Never modify previous raw artifacts to fit a new schema.
- Document which branch owns shared files (`stage_registry`, study schema, runner service, GUI contracts). No unrelated dependency upgrades, repo-wide reformatting, destructive migrations, new cloud infrastructure or parallel schema without decision entry.
- Verify original source and environment drift; record exact commands actually discovered rather than inventing package commands. Required outputs: baseline evidence report, test results, commit/image identity, contract document, task ownership table and failure list.

### WP01 — correctness of tensile reduction

Known audit findings: absolute force magnitude may choose a negative excursion as peak; global monotonic strain check can invalidate a legitimate early modulus window followed by unloading. Preserve raw series; explicitly choose a loading interval with justified start/end and preload/origin. Validate sign convention. Peak tensile force is maximum signed tension within the selected valid loading interval, not max absolute excursion; distinguish peak force, observed break force, first criterion crossing and final separation. Refuse all-negative/invalid data rather than manufacturing a value. A later unload should not invalidate the relevant chord if valid; reject slip, invalid monotonicity within the selected segment, insufficient points or out-of-range interval; do not silently sort away time order.

Required tests: normal loading/rupture, 0/+400/−900 N trace, opposite tension convention, all compression, invalid/missing dimension, duplicate timestamps, known linear slope, valid 0.0005–0.0025 chord followed by unload, insufficient chord, load-cell saturation, direct gauge vs crosshead correction, NaN and missing samples. Use precise synthetic reference values; tag fixtures `synthetic`. Record code path and exact commit. Verify independent hand calculation on at least one fixture. Outputs: specimen CSV/JSON, warnings and selected interval metadata, group summary with valid N, mean, SD and CV (not a universal acceptance threshold).

### WP02 and WP03 — recorder and calibration

Build local recorder first, hardware adapter second. Support fixture replay and existing instrument CSV import even if sensor protocol is unknown. Use the existing campaign/specimen model, not a second registry. A frozen calibration ID must be referenced at capture start. Store source bytes/native values before conversion. Distinguish device monotonic time, host receipt time and wall clock; detect sequence gaps and saturation. Separate crosshead movement from actual gauge extension, and commanded from measured position. Preserve aborted tests as `partial` or `failed`, never overwrite their bytes.

Proposed bundle (adapt after actual schema review):

```text
runs/<run-id>/manifest.json        # specimen/protocol/fixture IDs, calibration links, origin, hashes, status
runs/<run-id>/raw.csv              # native samples, clocks, sequence and channel validity
runs/<run-id>/engineering.csv      # converted values, units and conversion version
runs/<run-id>/events.jsonl          # tare, disconnect, slip/fracture notes, operator marks
runs/<run-id>/evidence/             # photos or machine exports if available
calibrations/<calibration-id>/record.json
calibrations/<calibration-id>/observations.csv
```

Minimum specimen record: ID, exact material and batch, print job/profile/G-code hash, build/raster relative to load, conditioning, measured gauge length/width/thickness and measurement method. Calibration record: sensor serial/channel/fixture, reference provenance, observations, fit coefficients, residuals, valid range, uncertainty, time, reviewer and status (`draft`, `approved`, `rejected`, `superseded`). Calibration, compliance and material fit are distinct. A tare is only a zero adjustment. Physical calibration approval is never automated solely from a fit. Recording program must not actuate machinery. Use atomic staged finalization and hashed manifest; import by run ID and digest, retry idempotently; conflicting same-ID content fails visibly. Do not fabricate missing times, sensor values or certification. Capture may continue preserving native data when a conversion is invalid; analysis blocks until validity resolved.

Acceptance: replay full trace and compare hashes; replay after interruption; invalid calibration/range, lost samples, saturation, wrong sign, time misalignment, repeated import and conflicting ID. Confirm generated engineering CSV loads into existing application. Actual sensor adapter acceptance requires a documented protocol and human-supervised reference observations; if unavailable, mark hardware adapter blocked and use institutional export. See dossier §14.6 for record design.

### WP04 — reliable long-running jobs, timeboxed

Existing JSON status and single thread pool are not a durable queue: full payload is in memory, startup marks queued/running failed, `/work` is tmpfs. For 5-hour jobs, implement minimal durable execution before adding full scheduler bells and whistles. Prefer local SQLite WAL with one owner/transactional claim; store immutable request object and commit before acknowledging, stage/image hash, job/attempt ID, lease, heartbeat, resource class, retry count, dependency status and terminal reason. Keep blobs/artifacts outside DB in hashed disk storage. Preserve runner allowlist, network isolation, unprivileged user, read-only root and validated resource ceilings.

Minimum G2 acceptance: queued requests survive restart; one active attempt per job with fencing; killed runner/container records explicit `interrupted` (or safely requeues short stateless solve); no duplicate artifact commit; disk-full and OOM are distinguishable; cancel and timeout preserve logs; results only marked complete after validated artifact manifest. Use disk-backed per-attempt workspaces with cleanup/retention. Start one heavy job; leave CPU/RAM for capture and writing. Monitor actual host memory, disk, wall time, container status and logs. A heartbeat is not solver convergence. New stage policies must be explicit, not UI-supplied arbitrary commands.

Checkpoint extension: resume only if same mesh, material, image, history and solver-state version. For linear stateless solves re-run if cheaper. For history-dependent models save converged step, load/time, state tensors, displacement and internal damage/history variables atomically. Check restart equivalence against uninterrupted run before declaring resumable. No checkpoint support claim if only a plot exists. If minimal durable queue misses G2, use the known-good short-run executor with explicit manual batches, disk evidence and restart tracking; do not launch unattended multi-hour jobs on a failing path.

Resource plan from dossier: current stage 2 CPUs, 1 MPI rank, 4 GiB, 1 GiB tmpfs, 600 s timeout, 512 MiB outputs. User workstation 13th-gen i5/32 GB/RTX 3060 12 GB; proposed WSL limit ~24 GB and heavy container ~20–22 GiB are hypotheses to benchmark, not set blindly. CPU MUMPS does not automatically use GPU. Aim at <=5 h per selected run only after pilot measurements; queue jobs by expected cost and scientific value. Reserve enough resource capacity for active capture; if capture and compute interfere, pause heavy queue scheduling. Require one real-host soak test and a controlled recovery drill before trusting overnight batch.

### WP05–06 — numerical verification and elastic extension

Do not change existing baseline physics. Reproduce manufactured-solution convergence, constant-stress patch, analytical rectangular tension and CalculiX cross-check; reproduce Type V production smoke case. Retain force-vs-displacement BC differences and loaded-end integration limitations; record mesh/element choice and residual. For new generic neutral coupons use independent hand calculations and documented WinBeam checks for simple bending, not as a substitute for 3D fracture modelling.

Orthotropic stage: use existing constitutive helper as starting point; specify local material coordinate system and engineering shear convention. Enforce reciprocal Poisson ratios, positive definiteness, rotation invariance, isotropic limit and dimensional units. Verify axis-aligned and rotated cuboids, analytical energy/reaction, matched CalculiX fixtures, convergence. Add small elastic bending fixture with finite support/load patches and declared idealizations. Material inputs may be synthetic or literature reference values with origin; they are not identified own-material properties until data support that claim. Three tensile directions alone do not identify all nine independent constants. Restrict conclusions to observables the data identify.

### WP07–08 — evidence exports and external references

Generate a single neutral-specimen results package containing run IDs, configuration, selected interval, raw hash, calibration ID, dimensions, unit/sign conventions, figure source CSV, software commit/image, verification status, invalid specimen reasons, uncertainty notes and model assumptions. Export PDF/SVG/PNG plus machine-readable CSV/JSON; preserve units, captions, group N and data-origin labels. Export partial results incrementally each evening; no Thursday-only batch. User owns interpretation and final writing.

Reference agents should reproduce the smallest original examples in independent pinned environments, not copy unknown-license code or force all packages into DOLFINx 0.11. COMET orthotropic/laminate example, CalculiX comparison, filaSim matched linear elasticity, VOLCO simple deposition geometry and periodic RVE are potential references. Record source commit/license, dependencies, exact input, output/error, peak RSS and wall time; benchmark equivalent physical equations, not different solver/model workloads. See companion dossier for candidate roles. Treat source-derived benchmarks as developer reports until locally reproduced. No company-specific design, geometry, performance or manufacturing recommendations are part of these tasks.

### WP09–11 — optional research branches

Failure indices are initiation/screening only. Use directional strength values only with suitable independent data or explicitly synthetic examples. Cohesive law, creep and phase-field reference reproductions may run on isolated branches, but calibration and validation require different experiments. Do not merge a nonconvergent or incompatible solver into the release. Preserve negative results and failed builds. RVE/geometry research must separate explicit voids from effective stiffness, check connectivity, volume and coordinate mapping, and record license terms. Defer physical predictive claims and complex integrations until suitable data and validation exist. No experimental feature can block the recorder or baseline SOP release.

## 4. Verification matrix and release policy

| Test ID | Required evidence | Applies to | Release gate |
|---|---|---|---|
| T01 | Existing backend/frontend tests, build, skipped-test reasons | all | G0/G1/G2 |
| T02 | Four existing numerical checks, known D638 smoke case | baseline | G1/G3 |
| T03 | Signed peak and selected loading interval fixtures; hand cross-check | reduction | G1 |
| T04 | Raw bundle hashes, lost samples, interruption, replay/idempotency | recorder | G1/G2 |
| T05 | Calibration schema rejection, range flags, traceable approved reference | calibration | G2 physical readiness |
| T06 | Queue restart, fencing, disk-full, cancel/OOM/timeout labels | queue | G2 long jobs |
| T07 | Host resource benchmark, safe soak/recovery | queue/solver | before long jobs |
| T08 | Orthotropic tensor symmetry/rotation/energy and cross-solver | optional model | before model release |
| T09 | Held-out model comparison with predeclared observables and data split | scientific | G5 only if data exist |
| T10 | Export re-render, data trace to origin, manifest hashes, unit labels | report | G3/G5 |

A passed test means exact named test, exact revision and saved output; skipped/blocked tests are not passes. Integration owner runs affected tests after merge and records result. Independent review checks the science and the code separately. Failures are retained and labeled. No force-push, destructive history rewrite, uncontrolled schema migration or weakening of safety/quality assertions to get a green CI result. If agent work diverges, revert the isolated commit on a branch (with decision ID), not the evidence log. Freeze main scientific release by 9 Dec evening, except explicit critical fixes with regression and reviewer; after G5 treat any changed input as a new run and keep the frozen report package unchanged unless the owner explicitly approves correction.

## 5. Agent workflow and anti-churn protocol

- One shared source of truth: repository root `docs/sop/04_Development_Log.md` (or chosen canonical path recorded once). All agents read the log at task start and before proposing a reversal. Store it in git. Each agent writes a separate handoff entry in its branch or proposes an append-only patch; integrator merges chronological entries, retains all IDs. Avoid concurrent file rewrites.
- Record stable `DEC-xxx`, `ISS-xxx`, `TEST-xxx`, `RUN-xxx` and `EVT-xxx` IDs. Never reuse IDs. Supersede decisions by referencing the old ID and explaining new evidence, tradeoffs, effects and reviewer approval. Corrections append a new record; do not edit prior test evidence or silently change its verdict. A confirmed old test does not imply the same result at a new commit. Recheck only when invalidating changes, environment changes or a documented reason justify it.
- At PR start list files owned, dependencies, exact acceptance tests and current decision IDs. At PR end record commit, diff summary, tests and log artifacts, limitations, reviewer and next action. Agents cannot independently redefine the experiment schema, numerical output meaning, priority or data labels. Shared contract changes require the integrator and affected agents to acknowledge.
- Use small reversible PRs; keep candidate solvers isolated; do not let agent-only claims count as physical observation. The user reviews assumptions and owns scientific reasoning, data acceptance and final manuscript. Follow the school's AI-use rules; disclose assistance where required.

## 6. Recommended human work in parallel

Start the report now: draft manufacturing theory, methods, company source-critical analysis and neutral manufacturing economics while agents work. Use conventional calculations (hand/Maple; WinBeam for ideal beam statics where relevant). Print neutral coupons, record specimen IDs and obtain a supervised measurement path. By Friday target ready rig and verified essentials; by Monday obtain minimum dataset. Keep daily exports. Before Thursday leave only integration/interpretation/conclusion, not blank core chapters. If data are late or sparse, report the actual limitations and contact the supervisors early; no fabricated data, curves, calibration or claims. Physical empirical requirement remains the critical path.

## 7. Source and uncertainty notes

This plan is a new recommendation based on the 30 November indexed research dossier (sections 4, 8, 10–11, 14, 17–23, 26), the supplied project review, official SOP sheet, and the user's revised parallel strategy. No current repository was checked out or modified, no agent was launched, and no new tests were run in creating this archive. The proposed branch names, gates, statuses, resource allocations and dates are not existing implementation facts. The original raw dossier was unavailable during revision B; it was recovered in revision C and corrected in revision D. See the companion dossier and correction register. This plan is not a promise of autonomous future execution; use actual coding-agent sessions/Work and maintain the log with each completed session.


## 8. Revision C addendum — full original dossier recovered

The full source is now included in `Research_Dossier/00_Index.md` and the eight original parts. `Research_Dossier/09_Full_Dossier_Review.md` is the authoritative document-review overlay; `02_Updated_Research_Dossier.md` remains a condensed overview. Read the actual source for candidate-specific requirements before implementing them. Keep the existing work package IDs and gates.

- WP00: documentation corrections DR-12, DR-13, DR-15 and DR-18 are addressed in revision D. Remote main and the two verification modules were read back; local working tree and fresh software tests remain unverified. Preserve commit provenance and use the corrected source register.
- WP01–03: apply DR-01–03 and DR-19; freeze the raw/derived contract; identify real equipment separately from synthetic replay. Capture is independent of the queue.
- WP04: apply DR-04 and DR-16; require interruption, durable manifest, idempotency, fencing and low-disk tests; use bounded stateless fallback if recovery fails.
- WP05–06: apply DR-06, DR-07, DR-17 and DR-20; compare like observables with independent data, test axes and shear conventions, retain an isotropic limit, and document uncertainty.
- WP08–11: use exact reference cases in original §§11.8 and 25, isolate environments and review licenses (DR-08–11, DR-14). No advanced result becomes a prerequisite for the mandatory SOP.

The schedule and PDF remain unchanged: Friday 4 December readiness is a conditional target, Wednesday 9 December software freeze and Thursday 10 December evidence freeze. Integrate results incrementally. This addendum does not claim any agent has started or completed development.

## 9. Revision D — repository reconciliation

Remote main is pinned to `512a9130e66db0d55cd6c12a38194b8b0ed1d972`; the earlier successful Verify run 37127467518 belongs to `ad6e2e5fad6ed812d662f6786a14319777f82bc7`. Both verification modules exist; the generator and gate assessor are separate. The README and roadmap status must distinguish that successful historical run from a fresh current-image check. Known tensile bugs remain visible in source; their regression tests and fixes are still open. The old queue's status persistence is not durable restart recovery. Start WP00 by reading `AGENTS.md` and the canonical log; finish outstanding local baseline, fixture and contract checks before merging any implementation. All planned advanced stages remain optional and unverified until individually gated.
