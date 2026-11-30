# StyrkeAnalyse-FDM — complete conversation and research dossier

**Version:** 1.2 · corrected research edition, repository status and parallel SOP execution  
**Prepared:** 2026-11-30  
**Language:** English  
**Subject:** Computational prediction of stiffness, yielding, creep, fatigue and fracture in fused filament fabrication (FFF/FDM) polymer parts, with emphasis on printed PLA, an unattended simulation queue, and the software project `MarcusFunt/StyrkeAnalyse-FDM`.

> **Purpose.** This is a deliberately extensive, stand-alone synthesis of the discussion in this ChatGPT conversation. It preserves the questions, results, design decisions, calculations, alternatives, caveats, and the cited GitHub and literature sources. It is not a verbatim export of every message. It includes additional verification of selected original sources as of the date above. It should be usable as project context for subsequent research, implementation and SOP writing.
>
> **Crucial distinction.** (a) Source-code observations, (b) developer claims and benchmarks, (c) published experimental evidence, (d) previous assistant engineering estimates, and (e) proposed architecture are **not interchangeable**. This document distinguishes them.
>
> **Project status.** This is a pre-experimental dossier. Marcus confirms that he has yet to collect specimen measurements or calibration records. The working software imports files, manages campaigns and provenance, and runs checked elastic calculations. Live recording, instrument calibration, material identification and physical validation have separate readiness criteria. The original research catalogue, model comparisons and scheduler work remain part of the technical project.
>
> **Read first.** See [the checked-in implementation](#4-current-styrkeanalyse-fdm-implementation-source-code-audit), [the ideal prediction system](07_Interface_Validation_and_Roadmap.md#21-recommended-code-architecture-and-integration-contracts), [references to reproduce](04_Shortlist_and_Research_Literature.md#118-reference-implementations-to-reproduce-in-order), and [Marcus’s future acquisition and calibration program](05_Equations_Experiments_and_Acquisition.md#146-marcuss-acquisition-and-calibration-program).

---

## Table of contents

1. [Executive summary and decisions](#1-executive-summary-and-decisions)
2. [How the conversation developed](#2-how-the-conversation-developed)
3. [Scope, goals, terminology and model hierarchy](#3-scope-goals-terminology-and-model-hierarchy)
4. [Current StyrkeAnalyse-FDM implementation: source-code audit](#4-current-styrkeanalyse-fdm-implementation-source-code-audit)
5. [DOLFINx and the current numerical solver](02_DOLFINx_VOLCO_and_filaSim.md#5-dolfinx-and-the-current-numerical-solver)
6. [VOLCO: deposited geometry, voxel FEM and limitations](02_DOLFINx_VOLCO_and_filaSim.md#6-volco-deposited-geometry-voxel-fem-and-limitations)
7. [filaSim: voxel FEA, homogenization, verification and licensing](02_DOLFINx_VOLCO_and_filaSim.md#7-filasim-voxel-fea-homogenization-verification-and-licensing)
8. [Direct comparison of DOLFINx, current code, VOLCO and filaSim](02_DOLFINx_VOLCO_and_filaSim.md#8-direct-comparison-of-dolfinx-current-code-volco-and-filasim)
9. [Full catalog of candidate physics models](03_Physics_Models_and_Software_Catalogue.md#9-full-catalog-of-candidate-physics-models)
10. [GitHub software candidate catalog and pros/cons](03_Physics_Models_and_Software_Catalogue.md#10-github-software-candidate-catalog-and-proscons)
11. [Deep shortlist investigation](04_Shortlist_and_Research_Literature.md#11-deep-shortlist-investigation)
    - [Reference implementations to reproduce](04_Shortlist_and_Research_Literature.md#118-reference-implementations-to-reproduce-in-order)
12. [Relevant experimental and modeling literature](04_Shortlist_and_Research_Literature.md#12-relevant-experimental-and-modeling-literature)
13. [Mathematical formulations and calibration requirements](05_Equations_Experiments_and_Acquisition.md#13-mathematical-formulations-and-calibration-requirements)
14. [Specimen and test campaign strategy](05_Equations_Experiments_and_Acquisition.md#14-specimen-and-test-campaign-strategy)
    - [Marcus’s acquisition and calibration program](05_Equations_Experiments_and_Acquisition.md#146-marcuss-acquisition-and-calibration-program)
15. [Hardware and memory budget](06_Hardware_Runtime_and_Scheduling.md#15-hardware-and-memory-budget)
16. [Runtime, numerical scaling and solver strategy](06_Hardware_Runtime_and_Scheduling.md#16-runtime-numerical-scaling-and-solver-strategy)
17. [Existing queue: audit of reliability problems](06_Hardware_Runtime_and_Scheduling.md#17-existing-queue-audit-of-reliability-problems)
18. [Proposed durable scheduler and checkpoint architecture](06_Hardware_Runtime_and_Scheduling.md#18-proposed-durable-scheduler-and-checkpoint-architecture)
19. [Graphical interface requirements](07_Interface_Validation_and_Roadmap.md#19-graphical-interface-requirements)
20. [Model-comparison and validation methodology](07_Interface_Validation_and_Roadmap.md#20-model-comparison-and-validation-methodology)
21. [Recommended code architecture and integration contracts](07_Interface_Validation_and_Roadmap.md#21-recommended-code-architecture-and-integration-contracts)
22. [Detailed development roadmap and exit gates](07_Interface_Validation_and_Roadmap.md#22-detailed-development-roadmap-and-exit-gates)
23. [Risk register, contradictions and corrections](07_Interface_Validation_and_Roadmap.md#23-risk-register-contradictions-and-corrections)
24. [Decisions, unknowns and evidence still needed](08_Open_Questions_Benchmarks_and_Sources.md#24-decisions-unknowns-and-evidence-still-needed)
25. [Reproducible benchmarks and concrete tests](08_Open_Questions_Benchmarks_and_Sources.md#25-reproducible-benchmarks-and-concrete-tests)
26. [Source register: primary repositories, files and papers](08_Open_Questions_Benchmarks_and_Sources.md#26-source-register-primary-repositories-files-and-papers)
27. [Appendices: equations, glossary and implementation checklist](08_Open_Questions_Benchmarks_and_Sources.md#27-appendices-equations-glossary-and-implementation-checklist)

---

## 1. Executive summary and decisions

### 1.1 Main conclusion

The project should **not** replace DOLFINx with filaSim, VOLCO, or MOOSE merely because those packages contain attractive features. It should develop into a **multi-model research application** in which a consistent experiment, material database, specimen geometry and reproducibility infrastructure can be used to compare increasingly advanced simulations.

The recommended ownership boundaries are:

- **StyrkeAnalyse-FDM:** GUI, campaign organization, data reduction, experiment identities, input validation, run submission, durable scheduling, resource allocation, provenance, comparisons and reports.
- **DOLFINx + PETSc:** primary continuum FEM engine for elastic, orthotropic, nonlinear, viscoelastic, cohesive and phase-field formulations, where appropriately implemented and verified.
- **CalculiX:** independent cross-solver check for compatible elasticity and some nonlinear tests; it should not be assumed independent if imported assumptions/BCs are already wrong.
- **VOLCO:** reconstruct deposited material distribution and voids from G-code; supply local geometry or microstructure RVEs, not necessarily the primary structural solver.
- **filaSim:** fast specialized elastic solver, example homogenization models, numerical verification cases, and potential independent elastic benchmark. Its numerical optimization is not a replacement for experimentally calibrated failure models.
- **Specialist FEniCSx projects:** supply reference formulations and optionally standalone, pinned container stages for creep, nonlinear materials, cohesive interfaces and phase-field fracture.
- **Physical experiments:** determine whether added model fidelity improves *out-of-sample* predictions. This is the ultimate research result.

### 1.2 Priority order

**Current SOP execution overlay (30 November 2026).** The numbered list below is the long-term research roadmap, not a serial dependency for the school submission. The user's updated plan runs three concurrent lanes: agent-led software work; physical neutral-specimen experiments; and personally authored academic analysis. Target essential software and rig readiness Friday 4 December, with supervised fallback equipment if needed. Freeze report-affecting software Wednesday 9 December and evidence Thursday 10 December; submission Sunday 13 December 14:30 Copenhagen time. Capture and reliable reduction must remain independent of advanced solver or queue success. See [the execution plan](../01_Software_Development_Plan.md) and [living log](../04_Development_Log.md). This is a target, not a completion claim.

1. Make multi-hour execution reliable: durable persisted job payload, restart recovery, disk-backed workspaces, checkpoint semantics, resource monitoring and user controls.
2. Keep isotropic FEM as the verified baseline; implement production **orthotropic elasticity**, orient tensors correctly, and add tensile plus **three-point bending** cases.
3. Implement physically interpretable **failure-initiation criteria** such as maximum stress and calibrated directional strength/yield approaches. Keep yield distinct from rupture.
4. Add a **cohesive zone model (CZM)** for predefined interlayer/interfilament fracture interfaces after collecting applicable fracture data.
5. Add **viscoelasticity** (Standard Linear Solid as verification starter, Burgers/generalized Maxwell if measured curves support it) for creep and relaxation. Damage/rupture needs separate identification.
6. Add **phase-field fracture** for cracks whose path is not known in advance. Start with small 2D benchmarks and advance only after convergence/calibration.
7. Add G-code-derived local property fields and VOLCO microstructure RVEs. Compare them with uniform orthotropic and analytical baselines.
8. Treat fatigue crack-growth and fully coupled viscoelastic–plastic–anisotropic fracture as advanced research extensions, not initial features.

### 1.3 Hardware policy

User-provided approximate machine: Intel 13th-generation Core i5, 32 GB RAM, NVIDIA GeForce RTX 3060 with 12 GB VRAM, Windows 11/WSL2/Docker. User is comfortable allowing the simulations to monopolize the PC and has said that ~5 hours **per simulation** is acceptable. A queue may execute numerous **independent** jobs over multiple days. Multi-day *per-specimen* numerical jobs are not desirable.

Start with one heavy job at a time; investigate a 24 GB WSL2 budget and roughly 20–22 GiB per heavy container after confirming actual OS/Docker behavior; measure before tuning. This is a **proposed** allocation, not measured capacity. Distinguish SSD-backed checkpoints from RAM-resident temporary files. Do not assume the RTX 3060 accelerates current DOLFINx/PETSc/MUMPS stages.

### 1.4 Strongest scientific principle

The question is not whether more detailed simulations make better pictures. The research question is:

> **When do raster orientation, material anisotropy, local deposited geometry, interface fracture, and time-dependent PLA constitutive laws improve predictions of stiffness, load at failure and fracture location on held-out specimens, relative to simpler and cheaper alternatives?**

A negative result—complex modeling fails to outperform a calibrated orthotropic continuum—is scientifically useful and should be reported.

### 1.5 Evidence status summary

| Statement | Status |
|---|---|
| Current repo has a registered isotropic 3D FEM stage | Directly observed in source [P05], [P06] |
| D638 I/IV/V specimens supported | Source README and FEM stage [P01], [P05] |
| Project has a GUI and asynchronous job records | Directly observed [P01], [P06], [P07], [P08] |
| Lab data and calibration records | Marcus confirms both are still to come. The current app processes imported data. The proposed recorder and instrument calibration workflow are specified in §14.6. |
| Physical fracture-prediction accuracy | Pending measured calibration inputs and held-out specimen tests [P02]. |
| filaSim solves ~1.05m voxels / 3.26m DOF in 0.88 s | **Developer benchmark**, not local reproduction [F03] |
| VOLCO represents G-code-deposited material as voxels | Directly documented and source-inspected [V01]–[V04] |
| PhaseFieldX current environment specifies DOLFINx 0.11.0 | Directly source-inspected [C04] |
| fenics-constitutive supplied environment targets 0.9.x | Directly source-inspected [C01] |
| Five-hour full fracture runs feasible on user's PC | **Possible for selected models**, not benchmarked |
| Most appropriate PLA interface strength and fracture energy | **Not determined**; must be measured/identified |

---

## 2. How the conversation developed

This section records the progression of the conversation, preserving the user's main intentions and what changed after each examination.

| Sequence | User's focus | Result and lasting decision |
|---|---|---|
| 1 | Compare filaSim with an envisioned G-code FEA architecture and VOLCO | Clarified that filaSim is fast homogenized voxel elasticity, VOLCO reconstructs deposited geometry, and the custom project is a DOLFINx-based research pipeline. |
| 2 | Request a visual figure | Architecture/method comparison became an explicit desire. Mermaid diagrams below document the core distinctions; this dossier does not claim that a previous image was successfully generated. |
| 3 | Ask how far the 'circuit analyzer FDM' code is | Identified intended repo as **StyrkeAnalyse-FDM**. Surveyed working infrastructure, experiment analysis, first 3D FEM stage and missing fracture/creep features. An earlier 40% estimate was a **judgment**, not project-measurement evidence. |
| 4 | Inspect filaSim for reusable technology | Found verification procedures, anisotropic infill/skin formulation, BC checks, voxel occupancy, stress-recovery work, and design for as-sliced G-code mapping. Warned against copying AGPL code uncritically or replacing PETSc prematurely. |
| 5 | Compare DOLFINx, the current project, VOLCO and filaSim | Separated framework, application, geometry simulator, and optimized solver; compared equations, mesh types, performance, memory, and likely scientific roles. |
| 6 | Search GitHub for advanced fracture, creep, flexure and fatigue models | Investigated fenics-constitutive, comet-fenicsx, PhaseFieldX, Hageman cohesive phase-field, Z3ST, 3dcp-fea, MOOSE, and others. Highlighted the importance of the unattended queue. |
| 7 | Clarify hardware and maximum resource allocation | Recorded i5/32 GB/3060 12 GB and willingness to allocate most resources; distinguished CPU RAM from GPU VRAM, solver storage from mesh storage, and per-job from batch duration. |
| 8 | Request comprehensive list with pros/cons and deeper shortlist research | Established shortlist: orthotropic FEM/failure screening, CZM, viscoelastic creep, phase-field fracture, G-code microstructure; fatigue as later track. |
| 9 | Request this massive Markdown archive | This document consolidates the full design, evidence, comparisons, uncertainties and sources into a portable knowledge base. |

The project also has broader SOP experimental context: tensile dog-bones, three-point bending, impact tests, potentially controlled temperature and creep tests, and an intended multi-mode physical testing rig. Some of those details originate in prior project discussions and the repo roadmap rather than the immediate user messages in this chat; they are marked as project context and not as newly verified hardware builds.

---

## 3. Scope, goals, terminology and model hierarchy

### 3.1 Intended use

An open-source software-and-experiment environment for evaluating the mechanical behavior of FFF-printed parts, initially PLA. The aim is to determine **whether, and under what circumstances**, more accurate print-process representations improve mechanical predictions. Suggested measured outputs:

- Elastic stiffness / apparent tensile modulus / flexural stiffness.
- Load–displacement and stress–strain curves.
- Yield or damage initiation, peak load at failure, displacement at failure.
- Failure mode and location (intralayer, interlayer, bulk strand fracture, mixed mode).
- Creep displacement versus physical time, unloading recovery, possibly creep rupture.
- Fatigue crack propagation and number of cycles to failure when measured input data exist.
- Runtime, peak RAM, convergence, numerical robustness, and reproducibility.

### 3.2 Terminology that must not be conflated

**FFF vs FDM:** Fused filament fabrication, also termed fused deposition modeling in common use. Both concern deposited thermoplastic roads/beads forming stacked layers.

**DOLFINx:** General finite-element runtime; not an FFF-specific material model. Uses mesh/function spaces/UFL/PETSc and supports user-defined governing equations [D01].

**StyrkeAnalyse-FDM:** Your own application, not a separate general FEM solver. Currently runs DOLFINx for its production FEM stage [P01], [P05].

**VOLCO:** Geometry/printing-process reconstruction driven by G-code plus a simple Python voxel FEA implementation [V01]–[V04]. Sometimes misspelled 'Valco' or 'volco' in conversation; intended project is VOLCO by FullControlXYZ.

**filaSim:** CNC Kitchen's specialized matrix-free voxel-based FEA/infill solver, formerly Smart Infill Generator [F01].

**Verification:** Are the implemented equations solved correctly (tests against known mathematical solutions, another solver under controlled assumptions, convergence)?

**Validation:** Do those equations and parameters predict physical observations not used to fit them? Verification is not validation.

**Failure initiation:** First occurrence of a criterion or damage; not necessarily maximum tensile force or full separation.

**Peak load:** Maximum of a physical or predicted force–displacement curve. This is not generally equal to the first-damage load.

**Creep:** Time-dependent deformation under sustained stress/load. **Stress relaxation:** decrease in stress at imposed constant deformation. **Fatigue:** damage or fracture associated with cyclic loading. **Creep rupture:** time-dependent damage leading to separation, not automatically represented by a viscoelastic law.

**Mesh vs physics accuracy:** Tens of millions of elements can still produce wrong results if material laws, load paths or boundary conditions are wrong.

**Microscale / mesoscale / macroscale:** Bead and void geometry / representative deposition patterns or small RVEs / continuum-scale whole specimen. Real microstructure and local mechanical interfaces must be modeled at appropriate scales.

### 3.3 Research model ladder

```mermaid
flowchart TD
  A[Measured print settings, material and geometry] --> B[Analytical statics / CLT]
  A --> C[Isotropic 3D FEM]
  A --> D[Orthotropic 3D FEM]
  D --> E[Anisotropic failure initiation]
  D --> F[CZM at selected layer interfaces]
  D --> G[Phase-field for unknown crack paths]
  D --> H[Time-dependent constitutive models]
  H --> I[Recoverable creep / permanent deformation]
  F --> J[Breaking force and delamination]
  G --> J
  A --> K[G-code / VOLCO geometry]
  K --> L[RVE homogenization / spatial fields]
  L --> D
  B --> M[Matched experimental comparison]
  C --> M
  E --> M
  I --> M
  J --> M
```

This is a **proposed architecture**: most branches beyond isotropic FEM are not yet production stages.

### 3.4 Decision principle

A tier should be implemented because it addresses a specific unmet scientific need and can be verified/calibrated—not because its acronym sounds sophisticated. Each model retains a place in the comparison instead of being overwritten when a 'better' model is introduced.

---

## 4. Current StyrkeAnalyse-FDM implementation: source-code audit

### 4.1 Repository and provenance

**Documentation revision D, live repository readback (30 November 2026):** remote `main` was confirmed at `512a9130e66db0d55cd6c12a38194b8b0ed1d972`. GitHub Actions run 37127467518 was confirmed `completed / success` at feature-head `ad6e2e5fad6ed812d662f6786a14319777f82bc7`; this is historical numerical/functional verification, not a new local solver rerun. Both `isotropic_fem_verification.py` (solver-generated numerical evidence) and `verification.py` (gate metrics/assessment) exist. The two reduction concerns remain visible in source. No physical data or new test execution is claimed.

- Source: [`MarcusFunt/StyrkeAnalyse-FDM`](https://github.com/MarcusFunt/StyrkeAnalyse-FDM) [P01].
- Core model and roadmap: [P02], [P03].
- Runner and FEM implementation: [P04]–[P09].
- I checked out public `main` and verified its head at `512a9130e66db0d55cd6c12a38194b8b0ed1d972`, the ASTM D638 merge dated **2026-10-12**. This audit covers that commit and the earlier successful CI evidence cited in §4.7. It excludes unpushed or otherwise unavailable local work.
- In this revision, the locked Python suite returned **159 passed and 1 skipped**. The skipped test requires the containerised isotropic solver image. The frontend returned **57 passed** and its production build succeeded. The build reported two viewer/chart chunks above Vite’s default size warning. Those are build and test results from the audit environment. No fresh physical-machine, browser-to-Docker, or solver-container run was performed here.

### 4.2 Implemented development/runtime environments

| Component | State | Notes |
|---|---|---|
| `analysis` | Implemented | Python 3.12 analysis, JupyterLab, scientific/test modules. |
| `fenicsx` | Implemented | DOLFINx 0.11.x, PETSc, MPI, Gmsh, CalculiX; development environment. |
| `rve` | Skeleton implemented | Python 3.10 extension point; **VOLCO, fedoo, fibergen not yet installed** in inspected version. |
| `gui` | Implemented | Browser UI and proxy for jobs/results; frontend technologies include React and ECharts. |
| `runner` | Implemented | Allowlists stage commands/images/resources, Docker isolation, records run identity and artifacts. |
| `exp-reduction` | Implemented | CSV input, data reduction, campaign summary, output artifacts and provenance. |
| `fdm-l2-isotropic` | Implemented | Gmsh/DOLFINx 3D tensile models; field artifacts and GUI visualization. |

### 4.3 Experiment pipeline

The inspected README and code describe:

- Import of tensile CSV/TSV.
- Explicit validation of column mappings and specimen geometry.
- Separation of measured printed dimensions from nominal standard dimensions.
- Experiment/test/print/sensor/compliance metadata and input hash handling.
- Versioned study/campaign/specimen records.
- Nominal tensile baseline and chord modulus reduction.
- Mean, sample standard deviation, coefficient of variation and a five-specimen replicate readiness check.
- Important: five specimens meeting a campaign rule **does not** by itself establish calibrated FEM model-validation readiness.
- Run-result immutability and content-addressed artifacts.
- Reproducible image/data/software provenance [P01], [P06]–[P09].

**Normal path.** The GUI uploads source bytes and the explicit analysis settings. The runner can execute the registered `tensile` and `campaign` operations in the experimental-reduction stage. The former returns the reduced points and specimen modulus decision, and can be linked as a specimen’s primary run. The latter takes the validated workspace as a campaign index. Its numeric summaries use the immutable linked upstream results and count valid specimen reductions, including the current five-specimen and 15% modulus CV check. The workflow currently accepts imported signals and compliance metadata. It contains neither an operating rig-device adapter nor a complete instrument calibration registry. [Tensile and campaign reduction](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/experimental_reduction.py) · [Replicate statistics](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/replicates.py)

### 4.4 Existing mechanics and analytical helpers

Already present as tested **reference calculations**:

- Uniaxial tension and simple three-point bending calculations.
- Classical laminate theory (CLT) references.
- Orthotropic 3D constitutive matrices, transverse-isotropic specialization.
- Maximum-stress and plane-stress Tsai–Wu-type indices.
- Isotropic LEFM relations between `J` and `K` under relevant assumptions.
- Bilinear cohesive traction envelope equations.

These **are not yet** implemented as validated 3D orthotropic, nonlinear, cohesive or phase-field solver stages [P01], [P02].

### 4.5 Supported FEM specimens and output

The production isotropic FEM stage has:

- Gmsh parametric rectangular verification specimen.
- Parametric ASTM D638-22 Type I, IV and V solids.
- Measured thickness input rather than blindly enforcing nominal 3.2 mm thickness.
- P1/P2 tetrahedral element-order selection.
- Linear small-strain 3D isotropic elasticity.
- For D638, end-face applied traction converted from requested force and end face area; for the earlier rectangular verification fixture, prescribed end displacement.
- Minimal transverse rigid-body pins and axial end constraints; not a fully calibrated friction/contact model of the physical grips.
- Exports `mesh.msh`, `fields.xdmf`, `fields.h5`, `field-preview.json`, `result.json`, `provenance.json`.
- Stress/displacement field preview and interactive GUI support.
- Records mesh counts, solver residuals/iterations, reaction force estimate, volume-average axial stress, axial displacement, maximum von Mises, strain energy.

The relevant source is [P05]. Distinguish output and post-processing interpolation from native integration-point stress accuracy. A display plot is not proof of failure-location accuracy.

### 4.6 Actual numerical configuration

The production linear solver is configured as:

```python
petsc_options = {
    "ksp_type": "preonly",
    "pc_type": "lu",
    "pc_factor_mat_solver_type": "mumps",
}
```

Meaning: PETSc invokes a **direct sparse LU solver (MUMPS)** rather than an iterative Krylov/multigrid algorithm. This is a good verification/medium-size baseline but may be memory-intensive for large 3D meshes.

The stage registry [P06] currently defines:

```text
stage_id             fdm-l2-isotropic
MPI ranks            1
CPU allocation       2
RAM limit            4 GiB
work tmpfs           1 GiB
timeout              600 s (10 min)
max output artifacts 512 MiB
```

These are **application-imposed resource limits**, not the technical limits of DOLFINx or the user's PC. Expanding CPU/RAM/time also requires updating the stage policy, contracts and safeguards rather than silently bypassing provenance validation.

### 4.7 FEM verification evidence and its scope

The README and roadmap show documentation drift from earlier implementation stages. The successful [ASTM feature-head Verify run](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/37127467518) records the container-backed isotropic numerical gate and GUI-to-runner checks, including a Type V smoke case. The numerical gate checks manufactured-solution convergence, a uniform stress patch, agreement with the analytical rectangular tensile result, and agreement with an independently executed CalculiX calculation for the selected fixture. The local suite in §4.1 is separate evidence. A new operating environment should reproduce the formal gate from the pinned merge, and a test on printed coupons is still needed to establish physical accuracy for any reported property.

The rectangular fixture converts a requested force to a prescribed displacement using the analytical model. The D638 stage applies an end traction derived from the force and end-face area. The reported reaction-like force is the axial stress integrated over the loaded end. Treat it as a load-recovery measure under those boundary conditions. For fracture, grip behaviour and notch sensitivity, define the measurement and verification case separately. [Solver source](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/isotropic_fem_stage.py#L303) · [Verification metric tolerances](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/verification.py#L81)

### 4.8 G-code parser implementation

`src/fdm_strength/toolpath.py` [P09] defines a hashed, immutable `ToolpathModel` with:

- Normalized millimeter coordinates, movement start/end and path length.
- Travel versus deposition moves and extrusion amount.
- Feed rate, path direction, 0–180-degree raster angle (when defined), tool/layer identifiers.
- Provenance: original SHA-256, parser identity/version, source line numbers.
- Defensive input limits: up to 64 MiB bytes and up to one million moves in current constants.
- Explicit rejection of unsupported curved moves or unresolved coordinate transforms rather than silent approximations.

**Not implemented**: deposited bead width/height prediction, genuine porosity/contact estimation, registration to the physical specimen, spatial stiffness mapping, bond/interface construction, or a full finite-element model driven from this G-code.

### 4.9 Current maturity summary

| Subsystem | Current state | Main missing work |
|---|---|---|
| Reproducible experiment processing | Working for imported records | Actual measurements, uncertainty propagation and validation data |
| Live rig acquisition and instrument calibration | Design in §14.6 and pre-rig plan | Recorder, calibration registry, hardware adapter, physical reference readings and approval |
| FEM basic mechanics | Working isotropic stage | Orthotropy, bending contacts, advanced nonlinear models |
| Materials | Analytical helpers | Calibration and production solver integration |
| G-code | Normalization working | Geometry/material inference, registration and mesh mapping |
| RVE | Container placeholder | VOLCO, fedoo/fibergen, periodic tests, homogenized `C_eff` |
| Fracture | Equations as helpers | Cohesive/phase-field/LEFM implementations and tests |
| Creep | Not a production stage | Constitutive integration, history/state, validation |
| Queue | Persistent status, one worker | Durable submissions, recovery, checkpointing, long-running policy |
| Visualization | FEM fields and run details | Damage/creep/fatigue plots, live progress, comparative reports |

Earlier 'about 40% complete' estimates depended on what counted as the final product and should not be treated as an objective engineering metric. The scientifically demanding half—validated advanced predictions—remains largely unimplemented.

---

