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
> **Read first.** See [the checked-in implementation](#4-current-styrkeanalyse-fdm-implementation-source-code-audit), [the ideal prediction system](#21-recommended-code-architecture-and-integration-contracts), [references to reproduce](#118-reference-implementations-to-reproduce-in-order), and [Marcus’s future acquisition and calibration program](#146-marcuss-acquisition-and-calibration-program).

---

## Table of contents

1. [Executive summary and decisions](#1-executive-summary-and-decisions)
2. [How the conversation developed](#2-how-the-conversation-developed)
3. [Scope, goals, terminology and model hierarchy](#3-scope-goals-terminology-and-model-hierarchy)
4. [Current StyrkeAnalyse-FDM implementation: source-code audit](#4-current-styrkeanalyse-fdm-implementation-source-code-audit)
5. [DOLFINx and the current numerical solver](#5-dolfinx-and-the-current-numerical-solver)
6. [VOLCO: deposited geometry, voxel FEM and limitations](#6-volco-deposited-geometry-voxel-fem-and-limitations)
7. [filaSim: voxel FEA, homogenization, verification and licensing](#7-filasim-voxel-fea-homogenization-verification-and-licensing)
8. [Direct comparison of DOLFINx, current code, VOLCO and filaSim](#8-direct-comparison-of-dolfinx-current-code-volco-and-filasim)
9. [Full catalog of candidate physics models](#9-full-catalog-of-candidate-physics-models)
10. [GitHub software candidate catalog and pros/cons](#10-github-software-candidate-catalog-and-proscons)
11. [Deep shortlist investigation](#11-deep-shortlist-investigation)
    - [Reference implementations to reproduce](#118-reference-implementations-to-reproduce-in-order)
12. [Relevant experimental and modeling literature](#12-relevant-experimental-and-modeling-literature)
13. [Mathematical formulations and calibration requirements](#13-mathematical-formulations-and-calibration-requirements)
14. [Specimen and test campaign strategy](#14-specimen-and-test-campaign-strategy)
    - [Marcus’s acquisition and calibration program](#146-marcuss-acquisition-and-calibration-program)
15. [Hardware and memory budget](#15-hardware-and-memory-budget)
16. [Runtime, numerical scaling and solver strategy](#16-runtime-numerical-scaling-and-solver-strategy)
17. [Existing queue: audit of reliability problems](#17-existing-queue-audit-of-reliability-problems)
18. [Proposed durable scheduler and checkpoint architecture](#18-proposed-durable-scheduler-and-checkpoint-architecture)
19. [Graphical interface requirements](#19-graphical-interface-requirements)
20. [Model-comparison and validation methodology](#20-model-comparison-and-validation-methodology)
21. [Recommended code architecture and integration contracts](#21-recommended-code-architecture-and-integration-contracts)
22. [Detailed development roadmap and exit gates](#22-detailed-development-roadmap-and-exit-gates)
23. [Risk register, contradictions and corrections](#23-risk-register-contradictions-and-corrections)
24. [Decisions, unknowns and evidence still needed](#24-decisions-unknowns-and-evidence-still-needed)
25. [Reproducible benchmarks and concrete tests](#25-reproducible-benchmarks-and-concrete-tests)
26. [Source register: primary repositories, files and papers](#26-source-register-primary-repositories-files-and-papers)
27. [Appendices: equations, glossary and implementation checklist](#27-appendices-equations-glossary-and-implementation-checklist)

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

## 5. DOLFINx and the current numerical solver

### 5.1 What DOLFINx contributes

DOLFINx (FEniCSx) supplies FEM mesh/function-space infrastructure, variational form support, UFL integration, nonlinear residual/Jacobian assembly interfaces and PETSc-based linear/nonlinear solvers [D01], [D02]. It does not know what an FFF layer is or how much strength a PLA bond has without the user specifying those models.

For linear elasticity:

\[
\nabla\cdot\boldsymbol{\sigma}+\mathbf b=0,
\quad \boldsymbol\epsilon(\mathbf u)=\tfrac12(\nabla\mathbf u+\nabla\mathbf u^T)
\]

\[
\boldsymbol\sigma=\mathsf C:\boldsymbol\epsilon
\quad\Rightarrow\quad
\mathbf K\mathbf u=\mathbf f,
\quad
\mathbf K_e=\int_{\Omega_e}\mathbf B^T\mathsf C\mathbf B\,dV.
\]

The material tensor `C` is the primary difference between isotropic and orthotropic linear elastic models. Nonlinear constitutive updates, cohesive tractions and phase-field damage introduce additional equations, internal states and solver choices.

### 5.2 Capabilities, present versus possible

| Capability | DOLFINx *could* support | In current StyrkeAnalyse-FDM production stage |
|---|---|---|
| Isotropic linear elasticity | Yes | Yes |
| Orthotropic elasticity | Yes, program user-defined stiffness tensors | No |
| Spatially rotated raster directions | Yes, assign local axes/tensors | No |
| Nonlinear plasticity | Yes, appropriate material update | No |
| Recoverable viscoelasticity | Yes, history variables | No |
| Viscoplastic creep | Yes, custom constitutive model | No |
| Cohesive interfaces | Yes, interface or DG formulation | No |
| Phase-field fracture | Yes, coupled field formulation | No |
| Fatigue growth | Yes, with model and algorithm | No |
| MPI distributed parallelism | Framework supports | Current formal stage explicitly rejects ranks != 1 |
| GPU-accelerated PETSc components | Optional build/backend | Not configured automatically |

### 5.3 Discretization details

For standard tensile/flexural coupons, smooth **higher-order tetrahedral meshes** are often more practical than high-resolution uniform voxels. P1 tetrahedra can be artificially stiff in bending; P2 is the preferred initial bending implementation in the project's roadmap. Re-entrant stress singularities, support details, mesh orientation and the treatment of curved features remain important.

### 5.4 Solvers and memory

Sparse **direct** methods factorize `K`, potentially generating substantial fill-in and high memory use. Krylov methods with suitable preconditioners can reduce memory cost dramatically, though they may struggle with large stiffness contrasts, poor conditioning, contact, damage and near-incompressibility. This must be benchmarked on actual matrices. Recommended candidates: PETSc CG+GAMG/hypre for symmetric positive-definite elasticity where appropriate; GMRES/flexible methods and more specialized preconditioning for nonsymmetric/indefinite problems; retain MUMPS reference for smaller cases [D03]. **These are benchmark candidates, not guaranteed optimal settings.**

### 5.5 What NOT to infer

- Using DOLFINx does not automatically give validated fracture mechanics.
- Increasing element count does not fix a wrong material model.
- Matching CalculiX on the same input does not establish physical truth.
- A modern GPU does not automatically accelerate FEM assembled in a CPU-only build.
- DOLFINx's *framework* MPI support does not mean your current stage can run with multiple MPI ranks without code/policy changes.

---

## 6. VOLCO: deposited geometry, voxel FEM and limitations

### 6.1 What VOLCO actually is

[V01] is the FullControlXYZ **VOLume COnserving (VOLCO)** additive-manufacturing process model. Its core purpose is to reconstruct the *distribution of deposited material* from extrusion instructions, not to provide a general advanced fracture solver. Its input is G-code, with simulation and printer configuration, and it can produce a 3D voxel occupancy matrix or mesh/STL. Associated publications include VOLCO and VOLCO-X geometry research [L04].

Its process modeling concept approximates deposited volumes through a virtual sphere deposition/overlap mechanism: conservation of commanded volume is enforced numerically, including a bisection-like search for suitable sphere size in the occupancy representation. The geometry can reveal gaps, strand intersections and local material-volume fractions missed by an idealized solid CAD mesh. It does **not** solve polymer melt-flow, thermal welding and molecular diffusion of the polymer interfaces in a fully physical way merely by forming these voxels.

Relevant configurable quantities in the README include voxel size, step size, extrusion/nozzle and filament diameter, printer acceleration assumptions, solver tolerance for volume conservation, and crop/padding offsets [V01]. Defaults in its documentation include 0.1 mm voxel size and 0.2 mm geometric stepping, but these are not accuracy guarantees for a particular nozzle/material.

### 6.2 What the native FEA actually computes

VOLCO has a native Python linear static FEM stage [V02]:

- Occupied voxels become **8-node hexahedral (HEX8)** elements [V03].
- Node positions/connectivity are deduplicated at grid corners.
- The user provides isotropic `young_modulus` and `poisson_ratio` and nodal forces/displacement constraints.
- Element stiffness matrices are assembled into a SciPy sparse global stiffness matrix; direct solution uses `scipy.sparse.linalg.spsolve`.
- Output includes displacements, element stresses/strains and von Mises stress.
- The implementation includes 2x2x2 Gauss integration for standard HEX8 stiffness and periodic boundary-condition support in [V04].

Native VOLCO FEA is therefore not a competitor to DOLFINx for advanced anisotropic cohesive fracture; its distinctive advantage is print-aware **geometry**.

### 6.3 Numerical/physical limitations

**A. Perfect interface continuity assumption.** If occupied voxels share mesh nodes, the FE discretization can treat them as perfectly bonded. Real adjacent PLA strands may have incomplete contact, voids, weak interfaces, temperature-dependent welding and variable cohesion.

**B. 26-neighbor continuity check.** `check_continuity()` in [V03] uses `scipy.ndimage.label` with a 3×3×3 array of ones, i.e. corner/edge/face connectivity. It can classify a body as continuous even when some voxels meet only at a corner or edge. Since the hexahedral mesh also shares corner nodes, this might transmit spurious forces through zero-area contact. This is a **code-based risk requiring an explicit numerical test**, not a proven measured defect in every VOLCO run. For physical load paths, consider face-area connectivity or explicit contact/bond/interface laws.

**C. Large Python sparse assembly.** The current element-by-element Python loops and direct sparse factorization are unlikely to be the most efficient strategy for tens of millions of voxels. This is a structural inference from [V02], not a head-to-head benchmark.

**D. Resolution and memory.** For a 165 mm × 19 mm × 3.2 mm bounding box:

| Voxel pitch | Bounding-box voxels (approx.) | Scale vs 0.2 mm |
|---|---:|---:|
| 0.20 mm | 1,254,000 | 1× |
| 0.10 mm | 10,032,000 | 8× |
| 0.05 mm | 80,256,000 | 64× |

Actual dog-bone solid volume is considerably smaller than the box, and a binary occupancy structure can be stored compactly; nonetheless, the finite-element DOF graph, material state, sparse matrix/factorization and processing overhead make full fine-grid structural simulations expensive. These are geometric voxel-count calculations, **not RAM benchmarks**.

**E. Periodic RVE solver restrictions.** The current periodic scheme assumes a rectangular voxel-grid domain and matching nodes on opposite faces [V04]. It may not automatically handle arbitrary irregular microstructure cell boundaries or rotated strand fields.

### 6.4 Why VOLCO remains valuable

- It can generate a *geometry hypothesis* from the actual print instructions.
- It supports comparisons between ideal CAD, infill-homogenized CAD, and simulated as-deposited geometry.
- It can help calculate local volume fraction, void fraction and connected deposition morphology.
- It can supply small periodic RVEs to an independent homogenization package such as **fedoo** or **fibergen**, or via **ciclope** to a compatible CalculiX mesh [P03], [V01]–[V04].
- It can be used to investigate sensitivity to line width, layer height, spacing and print settings.

### 6.5 Recommended integration contract

```text
G-code + nozzle/filament/line settings + print identity
       |
       v
Standalone pinned VOLCO container (geometry only)
       |
       +--> occupancy / STL / bounding box / volume conservation report
       +--> small representative microstructure volumes
       |
       v
RVE homogenization (six independent macro-strain experiments)
       |
       v
C_eff(6x6), volume fraction, uncertainty, numerical convergence, frame
       |
       v
DOLFINx continuum specimen model
```

This should be contrasted with a fully resolved microstructure solve on a *small selected region* to verify the homogenization assumptions. Never simply insert an extra porosity stiffness penalty into a geometry whose voids are already explicitly removed; doing so counts the same voids twice.

### 6.6 Scholarly caution

A historical 2021 scaffold-focused study reported cases where VOLCO-derived geometry improved finite-element stiffness agreement and other cases where it did worse than a conventional CAD representation. That is evidence that more geometric fidelity does **not** automatically increase prediction accuracy. The specific numbers discussed earlier in the conversation were for porous printed scaffolds under compression, **not PLA tensile dog-bones**, and they concerned the study's FE pipeline, not proof of quality of VOLCO's current Python-native FEA solver. Consult the original VOLCO/VOLCO-X papers and the relevant scaffold paper before citing quantitative comparisons.

---

## 7. filaSim: voxel FEA, homogenization, verification and licensing

### 7.1 Identity and codebase

- Public project: [`CNCKitchen/smartInfillGenerator`](https://github.com/CNCKitchen/smartInfillGenerator) [F01].
- Product name: **filaSim**, formerly **Smart Infill Generator**.
- Numerical core: Rust; browser/WASM interface and JavaScript/TypeScript ecosystem.
- Purpose: fast FEA of voxelized parts, design/infill optimization and print-relevant material visualization.
- Important: do not confuse an efficient **linear elastic solver** with a validated **progressive polymer fracture solver**.

### 7.2 Numerical method

From `crates/filasim-core/src/mg.rs`, `fem.rs`, and benchmarks [F02], [F03]:

- Structured HEX8 cells; 2×2×2 integration and reusable element stiffness operators.
- Matrix-free multiplication by the global stiffness operator.
- Regular-grid multigrid hierarchy used as a preconditioner.
- Preconditioned conjugate gradients.
- Block-Jacobi/Chebyshev smoothing.
- Mixed precision: high-accuracy outer linear solve (f64) and faster preconditioner operations (f32).
- 8-color element processing and CPU SIMD considerations.
- Active-node masking and semicoarsening to avoid wasting work on dead voxels or thin parts.
- Single core path adapted for browser WASM and native execution.

This solver is particularly efficient because its element types and structured-grid geometry are fixed. Implementing highly variable element shapes, arbitrary nonlinear interfaces or general crack propagation is more difficult in such an optimized architecture than writing new variational physics in DOLFINx.

### 7.3 Benchmark numbers—**developer reports only**

The 2026-06-10 Phase 1 benchmark [F03] reports on a Ryzen 7 9800X3D, 16 threads, Windows 11, 62 GB RAM:

| Case | Developer-reported result |
|---|---|
| 128×32×32 (~0.13m cells; ~0.42m DOF) | 0.17 s native, nine multigrid-preconditioned CG iterations |
| 256×64×64 (~1.05m cells; ~3.26m DOF) | **0.88 s native**, eight iterations |
| Same ~1.05m cell solve in one-thread WASM+SIMD | **4.95 s** |
| Cantilever/timoshenko displacement ratios as mesh refined | ~0.984 → 0.991 → 0.993 |

These are not predictions for arbitrary nonlinear fracture, not measured on the user's i5, and not an apples-to-apples benchmark against DOLFINx/MUMPS. Some performance projections in this file are speculative and should not be cited as measured speed.

### 7.4 Skin + infill models

In [F04] and [F05], filaSim distinguishes:

1. Geometric occupancy `o` of a voxel.
2. A solid/perimeter/skin fraction `f_s`.
3. An effective infill stiffness law as a function of density `rho`, generally `c*rho^n`, subject to a stiffness floor.
4. Optionally different constitutive tensors for solid skin and transversely isotropic infill.

Representative stiffness blend:

\[
E_{cell}\approx E_0\,o\,[f_s+(1-f_s)c\rho^n].
\]

With separate tensors:

\[
\mathsf{C}_{cell}\approx o\big[f_s\mathsf{C}_{solid}+(1-f_s)c\rho^n\mathsf{C}_{infill}\big].
\]

This is a **Voigt-type upper-bound mixture assumption**, not a general theorem that every FFF topology behaves exactly like this. Effective-property coefficients require calibration or homogenization. Different build orientations, infill patterns, layer heights and extrusion settings change them.

**Critical symmetry warning:** filaSim's specific `ti.rs` implementation treats the **layer plane** as the isotropic plane and the **build axis** as special for its calibrated cubic-infill model. Your roadmap's initial transverse-isotropic approximation discusses an axis related to the **raster direction**. These are different material symmetry assumptions. Never transfer filaSim's constants into a raster-axis TI model without a coordinate transformation and a physical check of the constitutive assumptions.

`ti.rs` contains code for a normalized cubic infill case with approximate ratios `Ez/Ep=0.8029`, `Gzp/Ep=0.4247`, `nu_p=0.2713`, `nu_pz=0.3651` in its documented calibration convention [F05]. **These are not universal PLA constants**, nor necessarily valid for your specimens. Its calibration section warns about single-grid homogenization bias and the need for refinement extrapolation.

### 7.5 Safety factors and layer weakness

filaSim has a layer-adhesion screening criterion [F06] with contributions from normal tension across layers and interlayer shear:

\[
I_{layer}=\left(\frac{\langle\sigma_{zz}\rangle_+}{S^t_z}\right)^2+
\left(\frac{\tau_z}{S^s_z}\right)^2.
\]

A corresponding safety factor may be computed as `1/sqrt(I_layer)` under the specified criterion. `\langle x\rangle_+` denotes positive part (tensile loading only). This is a **failure-screening model**: it does not automatically advance a crack, produce a post-peak curve or capture damage kinetics. It also makes assumptions about how infill strength scales with density. Compare against maximum stress, Tsai–Wu or calibrated models instead of accepting it unquestioningly.

### 7.6 Boundary conditions and rigid-body checks

`check.rs` [F07] implements:

- Six-neighbor connected-component checks for material islands.
- Detection of unconstrained rigid-body motion through a six-mode constraint Gram matrix.
- Identification of the free translational/rotational mode for diagnostics.

Other source/design sections cover fixed, prescribed displacement, sliding/roller, elastic supports, gravity, pressure, bearing, cylindrical loads and moments. For the user's tensile/bending rig, the transferable ideas are:

- Detect missing constraints before solving.
- Check force balance (applied load equals reaction within tolerance).
- Represent finite-size support/grip patches; avoid singular point loads when possible.
- Test sensitivity to frictionless rollers versus fixed clamps and to grip compliance.
- Do not assume a simple `p=k*u` foundation law can replace full frictional contact/slip physics.

### 7.7 Verification quality

filaSim's [F08] is unusually valuable as a checklist of model and discretization tests:

| Tier | Examples | What they establish |
|---|---|---|
| Element/solver | symmetry, rigid modes, matrix-free vs dense, MGCG vs direct | numerical implementation |
| Analytical patch | uniform stress bar, cantilever, gravity, elastic foundation | physics/discretization for simple cases |
| Voxel geometry | volume convergence, rotated geometry, voxel origin shifts | robustness to grid resolution and phase |
| Stress concentrations | Kirsch plate, holes, fillets, notched shapes | stress recovery and peak bias |
| Print model | sandwich beams, skin thickness including fractional cells | homogenized stiffness consistency |
| Surface display | recovered vs raw stress convergence | whether the plotted values are numerically trustworthy |
| External FEA/physical | cross-code and experiment plans | needed beyond internal unit tests |

The source shows that not all planned external validation tiers are complete; physical test validation was documented as future/offline in the verification manual at the inspected version. The presence of many regression tests is not the same as a fully published independent physical validation campaign.

### 7.8 Cut cells and stress recovery

`cutcell.rs` [F09] explores exact integration over the material-containing region of a partially occupied voxel:

\[
K_e^{cut}=\int_{\Omega_e\cap\Omega_{solid}} B^T C B\,dV.
\]

It proposes storing 27 geometric moments rather than each full 24×24 element matrix. The report states that the exact treatment improved local numerical properties in some cases, but generally did **not** improve the user-visible stiffness or stress enough to justify setup cost and memory. The module remained opt-in/off in the described design. This is an example of a mathematically sophisticated method **losing the value-per-cost comparison**.

Later stress-recovery work was more useful for local refinement in selected stress-concentration tests. However, the direction and magnitude of error changes depended on geometry and mesh resolution. There is **no universal '10 cells per radius' threshold** for every 3D fillet or notch.

### 7.9 G-code as-sliced verification: design, not ready-made code

The project design document [F10] discusses a pipeline to compare nominal wall/infill settings with the *actual slicer-generated* toolpaths, including extra perimeters, gap fill and local solid regions. The suggested approach maps G-code depositions into local density fields at a physically meaningful averaging scale.

It is directly relevant to the roadmap's M7 `G-code -> local material field` work. **But the code inspection did not establish a complete, released G-code-to-material-field module for direct import**. Treat this as a strong design reference and independent implementation target, not already shipping functionality that can simply be switched on.

### 7.10 Licensing

filaSim source is **AGPL-3.0-only**, with commercial exceptions described in [F11]. Its verified material calibration datasets can have **separate licensing**. Consequences:

- Study the mathematical ideas and tests freely.
- Independently implement general mathematical approaches without copying copyrighted source text; still respect patent/other rights as applicable.
- If copying/extending substantial source into a distributed/network-served work, evaluate AGPL conditions properly.
- Never assume filaSim's measured material databases are covered by the same license as its source.
- The filaSim brand and logo are not granted as part of the AGPL source license.

### 7.11 Recommended extraction list

| Reuse target | Priority | Implementation style |
|---|---|---|
| Patch/mesh/stress/beam verification cases | Very high | Adapt test design in Python/DOLFINx |
| Physical admissibility checks for anisotropic stiffness `C` | Very high | Independent Python validation |
| Skin/infill mixture law | High | Implement calibrated `C(x)` stage |
| Layer interaction screening | High | Baseline failure criterion only |
| Island/rigid-body constraint checks | High | Pre-solve diagnostics |
| Sliced-G-code local density plan | Medium–high | Add after orthotropic validation |
| Local stress recovery/refinement | Medium–high | Use where measured beneficial |
| Full Rust matrix-free solver | Low immediately | Only if PETSc benchmarks justify |
| Infill/topology optimizer | Low for current SOP | Separate future feature |

---

## 8. Direct comparison of DOLFINx, current code, VOLCO and filaSim

### 8.1 Orthogonal categories

DOLFINx is a FEM **platform**; StyrkeAnalyse-FDM is a **research application** built partly on it; VOLCO is a **deposition-geometry reconstruction system** with a basic FEA module; filaSim is a **specialized solver and optimization application**. Their correct relationship is compositional rather than winner-takes-all.

### 8.2 Comparison matrix

| Property | DOLFINx framework | Current StyrkeAnalyse-FDM | VOLCO | filaSim |
|---|---|---|---|---|
| Fundamental role | General FEM equations/software | User application and experiment system | G-code deposition geometry, optional FEA | Fast FDM-oriented FEA/optimization |
| Main implementation | C++/Python, UFL/PETSc | Python/React/containers/DOLFINx | Python/NumPy/SciPy | Rust/WASM/browser |
| Mesh | Many elements/meshes | Gmsh tetrahedral P1/P2 | Voxel-derived HEX8 | Regular voxel HEX8 |
| Current structural solver | Depends on chosen PETSc configuration | Direct MUMPS (`preonly` LU) | Sparse Python assembly, SciPy direct solve | Matrix-free MG-preconditioned CG |
| Native FFF geometry | No | G-code move parser only | **Yes**, approximate deposited geometry | Approximate print regions/skin/infill |
| Isotropic elasticity | Yes | Yes | Yes | Yes |
| Orthotropic elasticity | User can implement | Analytical helpers only | Not native in inspected FEA module | Certain transverse-isotropic infill pathway |
| Spatial raster tensor | User can implement | Not yet | Geometric orientation possible, not native mechanics law | Not a general G-code raster tensor pipeline |
| Plasticity | User can implement | Not yet | Not available in native stage | Not available in inspected linear static core |
| Creep | User can implement | Not yet | Not native | Not native |
| Progressive fracture | User can implement | Not yet | Not native | Not native |
| Fast huge voxel elasticity | Depends on method | Current direct solver not optimized for this | Unlikely for native direct solver | **Designed for this** |
| Reproducible experiments | User must build | Strong infrastructure | Not main purpose | Not main purpose |
| Independent physical validation | Application-dependent | Not yet demonstrated for advanced predictions | Separate papers/geometry validation; current native FEA unvalidated for FFF rupture | Verification strong; physical validation limited/ongoing in inspected docs |
| Best use | Primary equations and nonlinear FEM | Host and comparison engine | Microstructure input | Elastic benchmark and modeling ideas |

### 8.3 Solver selection is separate from constitutive-law selection

Even with the same mesh and constitutive tensor, sparse direct and iterative solves have different memory/runtime profiles. However, neither automatically accounts for interlayer weakness. Conversely, an accurate interface traction law can sometimes improve a modest-mesh model more than a multi-million-element isotropic mesh.

### 8.4 What would be a fair head-to-head benchmark?

The benchmark must align: exact geometry, material constants, support/loading conventions, static linear physics, error tolerance, numerical precision, output quantity, hardware and thread counts. Compare both:

1. **Numerical error at a fixed problem** (displacement, reaction force, energy, mesh convergence, principal stress away from singularities); and
2. **Runtime/RAM required to achieve a target error**, not simply seconds for differently resolved models.

Only then compare filaSim's elastic performance with DOLFINx/PETSc. Comparing filaSim's 0.88-s uniform-voxel elastic benchmark against a large DOLFINx nonlinear damage simulation would be meaningless.

### 8.5 Diagram of compatible paths

```mermaid
flowchart LR
  G[CAD specimen] --> M[Gmsh mesh]
  T[Slicer G-code] --> P[Normalized ToolpathModel]
  P --> V[VOLCO geometry]
  V --> R[Small RVE + homogenization]
  R --> C[Local effective material tensor]
  M --> D[DOLFINx / PETSc continuum solver]
  C --> D
  E[Calibrated material tests] --> D
  G --> F[filaSim elastic benchmark]
  D --> X[Prediction/validation comparison]
  F --> X
  Y[Physical experiments] --> X
```

### 8.6 Double-counting and physical interfaces

There are at least two meaningful representation strategies:

- **Homogenized continuum:** CAD geometry remains nominally filled; porosity and bead effects are encoded once through effective stiffness/strength obtained by experiments or RVEs.
- **Explicit bead geometry:** actual voids are removed from the mesh; the solid beads use intrinsic bulk properties; separate interface laws represent imperfect welding/adhesion. Do not separately reduce the modulus for the same explicitly meshed voids.

The second is more geometrically detailed, but only more accurate if geometry, boundary conditions and bond constitutive laws are properly represented and validated.

---

## 9. Full catalog of candidate physics models

This catalogs the distinct physical models discussed. It does not confuse algorithms (Newton, LU, CG, FEM) with constitutive physics (creep, plasticity, phase-field fracture).

### 9.1 Matrix at a glance

| # | Physical model | Main outputs | Main advantages | Main disadvantages | Initial selection |
|---|---|---|---|---|---|
| M01 | Analytical axial/bending statics | nominal stress, strain, deflection | Transparent, fast oracle | Ignores details | Keep |
| M02 | Classical laminate theory | layered in-plane stiffness | Simple directional baseline | Crude for complex 3D/interface effects | Keep |
| M03 | Isotropic linear elasticity | `u`, `sigma`, `epsilon`, energy | Existing verified framework | No print-direction or fracture effects | Keep |
| M04 | Orthotropic/transverse-isotropic elasticity | anisotropic `u`, `sigma` | High value for FFF; moderate compute | Needs calibrated constants and frames | **Implement** |
| M05 | Maximum stress/strain criteria | damage-initiation index | Simple, interpretable | Not post-peak crack growth | **Implement** |
| M06 | Tsai–Wu/Hashin-like criteria | multi-axial strength surface | Can capture interacting stresses | Composite assumptions, unmeasured interaction coefficients | Compare cautiously |
| M07 | Hill48 orthotropic yield | directional yielding | Published FFF PLA relevance | Yield is not rupture | Shortlist auxiliary |
| M08 | J2 elastoplasticity | yielding, permanent strain | Established nonlinear reference | Isotropic yield, not generic FFF failure | Medium |
| M09 | SLS/Zener linear viscoelasticity | relaxation and recoverable creep | Few parameters, easy verification | Limited timescales; no rupture | **Implement starter** |
| M10 | Generalized Maxwell/Prony | broad relaxation spectrum | Multiple timescales | More fitting and internal variables | Implement if warranted |
| M11 | Burgers/modified Burgers | creep including persistent flow terms | PLA-specific literature | Fit may not extrapolate; no damage by default | **Research shortlist** |
| M12 | Norton/viscoplastic flow | rate-dependent irreversible creep | Established constitutive infrastructure | Metal/nuclear parameter laws not automatic for PLA | Conditional |
| M13 | LEFM, `K`, `J` | notch/crack driving force | Efficient, measured toughness interface | Validity conditions and known crack geometry | **Notch baseline** |
| M14 | CZM traction–separation | interface nucleation/separation | Highly relevant to interlayers | Needs strengths, `G_I/G_II`, interface placement | **Priority** |
| M15 | Bulk phase-field fracture (AT1/AT2) | unknown crack paths | Nucleation, propagation, branching | Additional DOFs, length-scale, mesh cost | **Advanced priority** |
| M16 | Cohesive phase-field | strength-sensitive crack nucleation/growth | Explicit or tunable strength surface | Research complexity/identification | Advanced benchmark |
| M17 | XFEM | cracks without remeshing | Appealing theoretical crack treatment | Sparse modern DOLFINx ready implementations, coding cost | Defer |
| M18 | Element erosion/deletion bead-scale | progressive failed elements | Strand-scale literature examples | Mesh dependence, energy artifacts, cost | Local RVE research |
| M19 | Paris-law fatigue / LEFM fatigue | crack-growth cycles | Can avoid cycle-by-cycle FEM | Requires empirical `C,m`, initial crack and geometry | Later |
| M20 | Phase-field fatigue | cycle-dependent damage and crack | Potential complex fatigue | Major cost, empirical calibration | Later |
| M21 | Viscoelastic damage/creep rupture | time-to-failure | Direct lifetime question | Difficult coupled calibration and identifiability | Long-term |
| M22 | Geometric nonlinear buckling | instability critical loads | Useful for shells and slender parts | Not the same as breaking of PLA coupon | Conditional |
| M23 | Finite-strain hyper/viscoelasticity | large deformation, elastomer response | General finite-deformation theory | Many typical PLA tests not elastomeric; harder | Optional |
| M24 | Local G-code homogenization | variable local `C_eff` | Manufacturing-specific hypothesis | Mapping and scale choice | M7 research |

### 9.2 Analytical statics and CLT

**Pros:** Nearly free computationally; validates units and applied loads, establishes the true minimum useful complexity. CLT gives a first approximation to layered stiffness and orientation effects. **Cons:** Does not represent 3D stress near holes, fillets and complicated grip interfaces; laminate assumptions may not hold for irregular sparse infill. **Role:** permanent reference, not a substitute for fracture modeling. [P02], [P03].

### 9.3 Linear orthotropic and transverse-isotropic elasticity

**Pros:** Directly models directional stiffness, a major mechanism in FFF; suited to comparisons across 0/90/+45 raster/build orientations; compatible with existing DOLFINx and CalculiX. **Cons:** Five independent constants for true transverse isotropy; nine independent engineering constants for general orthotropy, along with accurate material frame orientation. Predicts linear response, not progressive damage. **Role:** indispensable next whole-part baseline [P02], [L01].

### 9.4 Failure-initiation criteria

- **Maximum stress/strain:** most interpretable; assigns different directional limits, but does not calculate crack growth.
- **Tsai–Wu:** an interacting quadratic stress polynomial; requires interaction terms (e.g. `F12`) that may be assumed when data are unavailable; assumptions must be disclosed [P02].
- **Hashin-type or composite criteria:** distinguish fiber/matrix-style modes in composites, but printed PLA's individual filaments are **not automatically equivalent** to reinforced composite fibers. Use as tested hypotheses, not accepted universal formulas.
- **Hill48:** directional plastic yield surface with published printed PLA calibration [L01]; yielding is not necessarily catastrophic rupture.
- **filaSim interlayer index:** simple tension/shear screening; should be compared to experiments before relying on predicted strength [F06].

**Pros:** cheap enough for full-part meshes and sweeps. **Cons:** cannot supply complete post-peak force–displacement or evolving crack path without a separate damage law.

### 9.5 Plasticity and viscoplasticity

J2 models track yielding and plastic history; an anisotropic Hill-type law can account for directional yield under suitable calibration. Time/rate-dependent viscoplastic laws can estimate permanent flow under sustained stress. **Pros:** necessary for specimens with measurable nonlinear response before failure and nonrecoverable creep. **Cons:** brittle-looking PLA fracture often occurs before a general isotropic metal-style plastic model is appropriate; orientation, temperature and strain rate can matter substantially. Sources [C01], [C06], [L01].

### 9.6 Viscoelastic creep

**SLS/Zener:** convenient first verified model of stress relaxation/creep and recovery; few parameters, but limited timescale range. **Generalized Maxwell/Prony:** multiple exponential relaxation times; can represent broad spectra and fit DMA or relaxation experiments. **Burgers:** Maxwell + Kelvin branches can represent recoverable delayed response and permanent viscous flow. **Modified Burgers:** additional phenomenological flexibility at cost of identification. **Fractional Maxwell:** can reproduce broad time response compactly but demands careful fractional memory/time discretization and reliable measurements. **Norton:** nonlinear irreversible rate law; choose only if supported by creep data.

**Pros:** can represent long **physical** times with much shorter **compute** times, using adaptive numerical steps. **Cons:** none automatically predicts rupture; extrapolating short experiments can be unreliable near temperature transitions/aging. FFF PLA literature [L02], [L03], [L10] supports comparing alternative creep models, not assuming any one works at all temperatures.

### 9.7 Linear elastic fracture mechanics: `K` and `J`

**Pros:** efficient on precracked/notched samples, useful to establish driving force and independent fracture toughness measurements. **Cons:** classical LEFM assumes sufficiently small-scale nonlinear process zone, suitable crack geometry, and fracture toughness characterization. Anisotropic and bonded-layer materials need careful interpretation. **Role:** intermediate benchmark between failure-index screening and full progressive fracture, especially for SENB specimens. [P02], [L12].

### 9.8 Cohesive Zone Model

A cohesive model places a traction–separation law across explicit or implicit interfaces. It can distinguish opening (Mode I) and shear (Mode II), uses peak strengths and fracture energy, and can represent softening after damage. **Pros:** most direct candidate for known FFF weak interlayer planes; can be limited to selected interfaces for runtime control. **Cons:** interface placement is a strong modeling assumption, bond properties need dedicated calibration, contact/interpenetration and mixed-mode fracture are not trivial, nonlinear step convergence may become difficult. Strong candidate sources [C03], [C07], [L05].

### 9.9 Phase-field fracture

A diffuse scalar damage field `d` permits cracks to develop without a prescribed explicit crack geometry. **Pros:** naturally studies branching, turning and arbitrary crack paths; can include complex material anisotropy via new formulations. **Cons:** mesh must resolve the phase-field length scale; fracture strengths may be strongly tied to regularization and formulation; nonlinear staggered solves require time/load steps and convergence controls. Several FEniCSx examples are isotropic even when 'anisotropic' refers to tension/compression energy split. [C04], [C05], [C08].

### 9.10 Cohesive phase-field

Extends or modifies standard fracture-energy-based phase fields to control strength/nucleation more explicitly. **Pros:** promising when brittle strength and fracture energy need separate control, relevant to FFF onset questions. **Cons:** fewer broadly maintained packages, parameter identification and 3D scalability remain research tasks. Hageman 2026 and Heinzmann et al. 2025 are code/paper references [C05], [C08].

### 9.11 XFEM, discrete cracks, element deletion and explicit beads

**XFEM:** avoids remeshing for certain cracks; appealing theory but less suitable for rapid integration given current FEniCSx sources. **Element deletion/erosion:** has appeared in bead-scale PLA studies [L06]; its failure load and dissipated energy can be sensitive to mesh size and numerical regularization. **Explicit bead geometry:** captures print voids and local strand failure but leads to many elements and needs correct bond/contact physics. Use only a few small benchmarks or RVEs, and compare to homogenized models.

### 9.12 Fatigue

**Paris growth law:** `da/dN=C(Delta K)^m`, appropriate to crack-growth regime with characterized parameters. Does not itself predict crack initiation life. **Phase-field fatigue:** an evolving damage/fracture model with cyclic history, potentially costly. Some proposed hybrid approaches use quasi-static crack mechanics and empirically related cycle counts to avoid direct cycle-by-cycle FEM [C10], [L09]. Only useful if cyclic test data and load histories exist.

### 9.13 Buckling and nonlinear bending

**Three-point/four-point bending** is a test geometry/load case, not a new constitutive law. It can be simulated elastically, plastically, viscoelastically or with fracture. **Geometric buckling** concerns loss of stability under compression/bending and is a distinct mechanism from material rupture. Do not treat an eigenvalue buckling mode as predicted fracture load without adequate nonlinear/postbuckling checks. [C03], [D01].

---

## 10. GitHub software candidate catalog and pros/cons

This is an inventory of open-source implementations brought into the conversation and the comparative research. Package-level capability claims should not be mistaken for verified capability in your integrated application.

### 10.1 Core comparison set

| Project | Source | Benefits | Tradeoffs | Decision |
|---|---|---|---|---|
| **StyrkeAnalyse-FDM** | [P01] | Existing GUI, experiment pipeline, provenance, Docker runner, isotropic FEM | Only isotropic FEM formally registered; queue not fully durable; fracture/creep missing | **Keep host** |
| **DOLFINx/FEniCSx** | [D01] | Flexible general FEM physics, variational methods, PETSc, MPI | Requires implementation, calibration and verification of advanced laws | **Keep primary solver** |
| **VOLCO** | [V01] | Actual G-code deposition/void geometry, RVE input | Simple FEA, 26-neighbor risk, Python scale limits | Geometry adapter |
| **filaSim** | [F01]–[F11] | Very fast voxel elasticity, strong verification tests, print-aware mixture models | Not progressive failure, AGPL, specialized grid | Independent baseline / inspiration |

### 10.2 Nonlinear material and creep software

**[C01] BAMresearch/fenics-constitutive** — MIT license, small-strain constitutive interface and incremental nonlinear solver integration. The README lists linear elasticity, Mises plasticity with nonlinear hardening, and Standard Linear Solid in Maxwell/Kelvin–Voigt representations. Uses Python+Rust bindings (`maturin` / `pyo3`). The inspected `environment.yml` pins `fenics-dolfinx >=0.9.0,<0.10.0` despite the user's 0.11 stage. **Pros:** one of the cleanest reusable constituive-model APIs; published scientific method. **Cons:** version porting and a still-limited model library; no ready creep rupture.

**[C02] bleyerj/dolfinx_materials** — extensible material behavior, JAX and MFront/MGIS route, examples for orthotropy and advanced constitutive laws. **Pros:** useful if many custom plastic/viscoplastic/damage laws are envisioned. **Cons:** extra runtime and code-compatibility dependencies; licensing and source/version inspection before copying. **Decision:** alternative to [C01], not a simultaneous required dependency.

**[C06] giozu/z3st** — DOLFINx-based coupled heat conduction, mechanics, plasticity, creep, phase-field fracture and contact; inspected Norton creep model has state management and consistent tangent via automatic differentiation. It is DOLFINx 0.11-oriented. **Pros:** mixed physics and numerical implementation patterns. **Cons:** domain focus on nuclear fuel, model-specific restrictions (e.g. inspected Norton creep model incompatible with simultaneous damage/plasticity in one run), material laws not automatically valid for PLA. **Decision:** study individual routines.

**[C11] ericstewart36/finite_viscoelasticity** — published large-strain multi-branch viscoelasticity examples for elastomers, built for DOLFINx 0.8. **Pros:** rigorous advanced history laws and experimental examples. **Cons:** older API, elastomer context, disproportionate complexity for initially brittle-looking PLA. **Decision:** later research reference.

**[C12] AmirTahouni/HomiCSx** — homogenization for periodic meshes including generalized-Maxwell finite-strain materials, verified against selected reference problems. Tested with DOLFINx 0.9 and single MPI rank according to README. **Pros:** useful multiscale effective-property framework. **Cons:** not a filament geometry generator; single-rank constraint and version differences. **Decision:** optional RVE alternative.

### 10.3 Fracture and failure software

**[C03] bleyerj/comet-fenicsx** — excellent mechanics numerical tours, including interface cohesive formulations and viscoelasticity; geometry and mathematical derivations are transparent. **Pros:** best compact CZM **reference** for a first implementation. **Cons:** tutorials rather than production library; interface-only tour is not fully parallel and may target older DOLFINx; source/tutorial licensing review necessary. **Decision:** priority mathematical prototype.

**[C04] CastillonMiguel/phasefieldx** — package with phase-field fracture/fatigue examples, convergence monitoring, tests and published project documentation. Inspected **current** `environment.yml` specifies `fenics-dolfinx==0.11.0`, whereas older README language refers to 0.9; environment is better evidence for current installation. The inspected fracture solver imports `Materials.elastic_isotropic`. **Pros:** relatively convenient phase-field starting point and compatible version pin. **Cons:** FFF material anisotropy/directional toughness, calibration and 3D performance still need work. **Decision:** priority advanced benchmark.

**[C05] T-Hageman/Cohesive-PhaseField-FenicsX** — research companion for a 2026 cohesive phase-field paper with explicit strength surface and eigenstrain-based return mapping, quasi-static/dynamic examples, MIT indicated by README. Inspected `environment.yml` pins DOLFINx 0.10.0. **Pros:** high scientific interest for distinct onset strength and fracture energy. **Cons:** research snapshot, version difference, high implementation and identification burden. **Decision:** advanced alternative after PhaseFieldX baseline.

**[C08] jonas-heinzmann/phase_field_cohesive_fracture** — 2025 research code for cohesive phase-field with flexibly tunable strength surface, primarily 1D/2D demonstrations, DOLFINx 0.9. **Pros:** detailed mathematical comparisons, explicit energy/reaction history. **Cons:** not plug-and-play full 3D FFF package. **Decision:** alternative theory/benchmark.

**[C07] Kamhawi/3dcp-fea** — DOLFINx tool for **3D concrete printing**, mixed-mode cohesive delamination, age-dependent constitutive updates, and checkpoint/restart; MPI parallel. **Pros:** exceptional reference for deposited interfaces, state evolution, long-running stage/checkpoint engineering. **Cons:** cementitious rather than PLA physics; license not verified from a root LICENSE in code audit; investigate permission before copying. **Decision:** borrow numerical design patterns rather than material coefficients.

**[C09] idaholab/moose** — industrial-strength multiphysics FEM framework with crack, phase-field, creep, plasticity, contact, adaptivity and broader ecosystem. **Pros:** many existing mature physics modules, strong scalability. **Cons:** separate programming/configuration stack and significant duplication of existing DOLFINx/GUI infrastructure. **Decision:** contingency if a specific required physics feature cannot be achieved economically in DOLFINx.

**[C10] CastillonMiguel/A-Phase-Field-Approach-to-Fatigue-Analysis-Bridging-Theory-and-Simulation** — research concept/code joining LEFM crack-growth descriptions with quasi-static phase-field crack propagation; avoids directly simulating every load cycle in some use cases. **Pros:** time-efficient fatigue research idea. **Cons:** needs empirical crack-growth data and known limitations about crack initiation; no ready general FFF fatigue predictor. **Decision:** later fatigue shortlist.

**[C13] bin-mech/anisotropic_phase-field_fracture** — explicit anisotropic fracture energy modeling, but previous repo audit found legacy FEniCS (`from dolfin`) and no stated license. **Pros:** relevant mathematics. **Cons:** incompatible legacy framework and permission ambiguity. **Decision:** read, do not directly integrate without resolving rights.

**[C14] Manishkumar923/GPFniCS** — generalized phase-field research in legacy FEniCS. **Pros:** alternative formulations and benchmarks. **Cons:** porting cost. **Decision:** research reference.

**[C15] MCM-QMUL/PhaseFieldComp** — combinations of phase-field damage and cohesive fracture in a commercial Abaqus-subroutine setting, from earlier candidate research. **Pros:** useful combined-method concepts. **Cons:** different solver ecosystem and potentially proprietary requirements. **Decision:** defer.

### 10.4 Print-geometry, RVE, material and experimental tools

**[C16] FullControlXYZ/fullcontrol:** programmatic toolpath generation; could produce deliberately controlled raster coupons and remove slicer variation from experimental factors. **Pros:** precise designed deposition paths. **Cons:** different print-control workflow; not a FEM solver.

**[C17] 3MAH/fedoo:** finite-element mechanical homogenization and periodic boundary conditions in Python. **Pros:** derives effective 6×6 stiffness tensor from a representative cell, potentially better suited than VOLCO's native direct FEM. **Cons:** GPL-3.0 compatibility, verification of specific API/version and large voxel costs.

**[C18] fospald/fibergen:** FFT-based voxel homogenization. **Pros:** suited to periodic voxel material grids and efficient computation. **Cons:** periodicity, solver limitations for damaged/free-surface cells, GPL. **Decision:** compare to fedoo on small known examples.

**[C19] ciclope-microFE/ciclope:** voxel-derived FE mesh pathway to CalculiX. **Pros:** useful independent voxel FE arm. **Cons:** requires mesh/contact/topology verification; conversion alone does not ensure accurate material interfaces.

**[C20] joaopbernhardt/lamipy:** CLT and failure criteria. **Pros:** quick independent checks and research baselines. **Cons:** simple/composite-oriented, not general nonlinear FEM.

**[C21] rafaelpsilva07/composipy:** laminate calculations, buckling; source in project reference list. **Pros:** CLT cross-check. **Cons:** laminate approximations not general FFF rupture.

**[C22] jcpassieux/pyxel** and **[C23] PolymerGuy/muDIC:** digital image correlation and measurement-based displacement/strain validation tools. **Pros:** direct physical-field validation, not just load matching. **Cons:** imaging and calibration requirements; more experimental work.

**[C24] tomohiron907/Strecs3D:** CalculiX workflow and orthotropic material-card reference. **Pros:** cross-solver input card details. **Cons:** source is implementation reference rather than a replacement FEM engine.

**[C25] micahtstoll-ai/STORMFEA:** independent FDM-aware transversely-isotropic numerical reference listed by the project's documentation. **Pros:** potentially valuable independent comparison. **Cons:** verify scope/tests/current maturity before trusting results.

**[C26] yvanblanchard/StructuralSimulationOfPrintedParts:** a repository discussing mesh generation from per-layer slicing information and key-layer strategies. **Pros:** potentially useful method design. **Cons:** inspected README is largely a conceptual description; do not assume there is a tested solver.

### 10.5 Candidate selection matrix

| Candidate | Physics relevance to printed PLA | Integration friction | Validation maturity from inspected evidence | Best role |
|---|---|---|---|---|
| Existing DOLFINx code | High if models added | Lowest | Strongest for own isotropic verification, no fracture validation | Primary |
| fenics-constitutive | High for viscoelasticity | Medium (0.9 → 0.11) | Published numerical research, not PLA validated | Material interface |
| comet-fenicsx CZM | Very high for interlayer | Medium–high | Educational/reference examples | Interface formulation |
| PhaseFieldX | High for general fracture | Medium | Package tests, examples, no FFF-specific validation | Phase-field benchmark |
| Hageman model | High for onset/propagation | High | Peer-reviewed research benchmarks | Advanced fracture reference |
| 3dcp-fea | High numerical relevance, low direct polymer calibration | High | Application-specific concrete examples | Checkpoints/DG/CZM reference |
| Z3ST | Medium/high numerical relevance | Medium–high | Published benchmark-oriented software | Thermomechanics/creep ideas |
| VOLCO | High geometric relevance | Medium | Deposition studies; native fracture modeling absent | Geometry/RVE |
| filaSim | Moderate elasticity relevance | High if copying, low if benchmark only | Strong internal verification | Elastic benchmark |
| MOOSE | Broad | Very high | Mature ecosystem | Fallback |

---

## 11. Deep shortlist investigation

The shortlist is intentionally a **set of complementary modeling capabilities**, not five mutually exclusive winners. A research application should support the simplest law that explains each experiment and add complexity only when needed.

### 11.1 Rank 1 — Orthotropic 3D FEM + honest failure initiation

**Problem solved:** Is the part's stiffness and first-failure load controlled by the direction of printed rasters/layers rather than only its overall geometry?

**Best implementation base:** the project's own Gmsh/DOLFINx stage, with independent checks against CalculiX engineering-constants cards [P02], [P03], [P05], [C24].

**Minimum useful technical change:** replace the scalar isotropic elastic law with a material tensor `C(x)`. In each region or element, build a local orthotropic tensor and rotate it into global coordinates using a material frame. An implementation must get the ordering of Voigt components and engineering versus tensor shear right. The original source includes analytical reference matrix calculations but not a production orthotropic stage.

**Why not skip this stage?** A progressive crack model can be poorly conditioned, expensive and difficult to calibrate. Without an orthotropic elastic reference it is hard to tell whether failure prediction improved because of the fracture law or because directional stiffness was finally accounted for.

**Transverse isotropy versus orthotropy:**

- A truly **transversely isotropic** medium has one symmetry axis and an isotropic plane, with five independent stiffness constants. But the symmetry axis must be chosen by actual material physics—not merely convenience.
- A **general orthotropic** medium has three orthogonal principal axes and nine independent engineering constants (`E1,E2,E3, G12,G13,G23, nu12,nu13,nu23` plus reciprocity for the opposite Poisson ratios).
- A printed coupon with unidirectional roads, interlayer bonds and void structure may not be adequately described by the same transverse isotropy as a cubic-infill effective medium.
- G-code-derived varying raster directions will require smoothly or piecewise varying local axes and perhaps more than one type of material region.

**Failure-screening first:** maximum normal/shear stress along local axes; optionally Tsai–Wu for comparisons; Hill48 when measuring yielding (not equating yield with complete rupture). For simple monotonic tensile coupons this is an interpretable and useful first breaking-force estimate if a calibration establishes how first failure relates to peak force.

**Benefits:** cheapest path to a genuinely new numerical result; reuses existing mesh, GUI and provenance; allows dozens of controlled comparisons and printed orientation sweeps. **Risks:** not enough independent constants, inappropriate tensor symmetry, incorrectly transformed shear components, calibration leakage, stress peaks at clamps, lack of post-peak behavior.

**Verification gates:** tensor symmetry; positive-definiteness of `C`; energy equivalence under rotation; patch tests at 0/45/90 degrees; agreement of a uniform coupon with analytical anisotropic modulus; comparison with CalculiX and mesh convergence. **Validation gate:** predict a held-back bend or notched specimen's stiffness and at least a stated failure indicator *without refitting*.

**Decision:** first production physics extension.

### 11.2 Rank 2 — Cohesive Zone Model for FFF interfaces

**Problem solved:** Can layer separation and loss of load-carrying capacity be predicted in tensile/bending specimens with known likely fracture interfaces?

**Implementation candidates:** [C03] comet-fenicsx interface CZM numerical tour, [C07] 3dcp-fea's more complex mixed-mode DG cohesive facets, and the project's existing bilinear cohesive analytical helper [P02].

**Why CZM is strong for FFF:** Print roads are joined by finite-strength interfaces. At sufficiently strong bonding, a strand can fracture through its bulk instead; at weak bonding, interfaces open or shear. A continuum with a single threshold cannot describe load redistribution or progressive debonding as naturally as a traction–separation interface law.

**Minimum model:** two elastic blocks/roads with one planar interface, displacement-controlled mode-I opening, bilinear cohesive traction with initial stiffness `K0`, peak traction `Tmax`, and critical separation `delta_f`; ensure work under curve equals specified `Gc`. Then add shear and mixed-mode interaction, and only later multiple layers.

**Useful distinction:** CZM has at least two separate calibration classes: strength `Tmax`, controlling onset, and fracture energy `Gc`, controlling separation work. These are not determined from a Young's modulus. Changing `K0` also affects apparent specimen stiffness if chosen too small.

**Implementation alternatives:**

1. Interface facets on a conforming mesh: efficient when location of failure is known, but may need duplicate interface DOFs, Nitsche/mortar or discontinuous formulations.
2. DG with facet cohesive interfaces: natural many-layer representation, but more DOFs/penalty and interface bookkeeping.
3. Thin cohesive elements: perhaps convenient in certain solver exports, but must be checked for artificial compliance and mesh sensitivity.

**Physical calibration:** a mode-I opening/double-cantilever or suitably adapted delamination test, interfacial shear/mixed-mode data where possible, microscopy/photos of actual failure paths, and load–displacement curves. Avoid declaring composite-specimen standards automatically valid for unmodified printed PLA geometry; document any deviations from test standards.

**Benefits:** physically interpretable layer failure, known interface costs far less than arbitrary whole-volume cracking, can produce post-peak curves. **Risks:** numerical snapback and unstable softening, interface topology uncertain, unknown mixed-mode parameters, traction-law mesh effects, contact/interpenetration after crack opening.

**Validation:** initiate with analytically checkable single cohesive element; reproduce full traction–separation energy; check patch/test interface strength, two-mesh convergence, correct reaction/work balance, and predict peak load/peeling path for withheld print orientation.

**Decision:** first *progressive fracture* stage; implement only after elastic properties and experimental fracture properties exist.

### 11.3 Rank 3 — Viscoelastic deformation / creep

**Problem solved:** How does a print deflect or strain under a sustained load, perhaps with heating or after load removal?

**Best software:** [C01] fenics-constitutive for incremental small-strain viscoelastic model design; [C03] comet-fenicsx JAX viscoelastic tour; [C06] Z3ST for implicit state/tangent patterns; [C11] advanced large-strain viscoelasticity if eventually necessary.

**Key research finding:** A published PLA-creep study investigated building direction and raster orientation, and compared Zener, Burgers and modified Burgers models [L02]. Later work examined heat treatment and temperature-dependent creep with modified Burgers approximations [L03]. This suggests *model selection by fitting and validation* instead of automatically assuming a single Maxwell branch describes all time scales.

**Tier 1: Standard Linear Solid.** Confirm a step-strain relaxation `sigma(t)` and a constant-stress creep response against analytical solutions. Confirm unloading behavior and state checkpoint/restart.

**Tier 2: generalized Maxwell or Burgers.** Select based on whether experiments reveal several relaxation times or persistent viscous flow. Use bounded positive fitting parameters, record parameter uncertainty, and validate on a load history not used to fit them.

**Tier 3: temperature-dependent viscoelasticity.** Add only after recording accurate specimen/chamber temperature, thermal history and strain-rate conditions. Time-temperature superposition requires evidence that the shift factors and relevant viscoelastic regime are appropriate; avoid assuming a universal master curve near changes in the polymer's state.

**Tier 4: creep rupture.** Requires a separately calibrated damage/fracture law and creep-to-failure data. A perfect fit to creep displacement does *not* guarantee rupture prediction.

**Compatibility:** [C01] environment inspected at DOLFINx `>=0.9,<0.10`, current host at 0.11. The recommended migration is a small standalone 0.9 container benchmark, then a constrained port to 0.11; not an uncontrolled dependency change to the main solver image.

**Benefits:** direct relevance to proposed temperature chamber and long-term PLA behavior; models can simulate weeks of physical time using minutes/hours of computation. **Risks:** history-state checkpoint complexity, calibration nonuniqueness, material aging/humidity/thermal history, unrealistic extrapolation.

**Validation:** multiple stress levels; load/hold/unload/recovery curves; at least two print orientations; controlled measured temperature; time-step refinement; first/second held-out history. Report recovery and permanent strain separately.

**Decision:** high-priority independent stage; do not couple viscoelasticity and cohesive fracture until both independently work.

### 11.4 Rank 4 — PhaseFieldX-based phase-field fracture

**Problem solved:** Where will a crack start and propagate when the path is not a predefined weak layer plane?

**Software evidence:** [C04] PhaseFieldX has a current `environment.yml` specifying `fenics-dolfinx==0.11.0`, matching host DOLFINx 0.11. Its GitHub Actions example runs pytest and the source has explicit staggered convergence monitors. Inspected fracture solver code imports an isotropic elastic material module and uses an AT2-style path. Its README still contains older 0.9 setup text, so **source/configuration must take precedence over a stale prose claim**.

**Mathematical formulation:** displacement `u` and damage `d`; alternate solve mechanical equilibrium and phase-field update until staggered convergence, maintaining irreversibility. A length scale `ell` regularizes the crack; require several elements across the damage band to achieve convergence.

**Critical FFF-specific gap:** a tension/compression energy split is often called 'anisotropic' in phase-field literature, but it does not automatically implement orthotropic stiffness or direction-dependent toughness due to print layers. Need explicit `C(x)` and potentially orientation-dependent `Gc(n,x)` or a compatible anisotropic crack-surface energy. This is a separate research program.

**AT1 vs AT2:** different crack initiation/nucleation properties, energy densities and behavior near pristine undamaged material. Do not select solely on visual crack quality. Compare onset, peak force and mesh/length-scale sensitivity with a calibrated notched specimen.

**Alternative:** [C05] Hageman's cohesive phase-field has an explicit strength surface and might represent separate nucleation strength more naturally; its pinned environment is DOLFINx 0.10. [C08] Heinzmann et al. offers tunable strength surface but 0.9 and 1D/2D-focused examples. These may be useful for a second benchmark, not necessarily production integration immediately.

**Benefits:** captures arbitrary paths and branching, good for parts with holes and unknown fracture routes. **Risks:** 3D DOF count and repeated nonlinear solves, data-demanding `Gc` and strength identification, artificial initiation at mesh/BC artifacts, irreversible damage field checkpointing, false confidence from nice crack plots.

**Practical scope:** start with a 2D notched plate/SENB cross section; reproduce a known reference load–displacement curve; then a plane-stress/plane-strain convergence comparison; later only a handful of 3D specimens. The user’s five-hour run budget is plausible for selected 2D/medium 3D cases but not a guarantee.

**Decision:** advanced but worth including; postpone its anisotropic full-3D FFF implementation until there is a clear benefit over CZM and calibrated simpler models.

### 11.5 Rank 5 — G-code → local material fields and RVEs

**Problem solved:** Does knowing how the slicer actually arranged the roads improve prediction over a standard CAD-plus-orthotropic continuum model?

**Sources:** user's parser [P09]; VOLCO [V01]; filaSim's as-sliced design [F10]; effective-property tools fedoo/fibergen/ciclope in [P03], [C17]–[C19].

**Two possible models to compare:**

- **Low/medium-detail field:** parse deposition paths; calculate local shell fraction, fill density, raster orientation and a calibrated local stiffness tensor; map into CAD-based mesh. Fast enough for whole parts.
- **Resolved RVE:** use VOLCO to model actual bead cross sections and voids in a small cell; apply six independent macro-strain states under periodic BCs (where justified), recover full `6×6` effective stiffness. Refine voxel size and cell size until `C_eff` stabilizes. Use the resulting effective material in a whole-part FEM mesh.

**Scale-selection rule:** if the RVE is not much smaller than the structural stress-gradient length scale, first-order homogenization may be inappropriate. Infill geometry may be nonperiodic near walls, gaps and terminations; periodic RVE assumptions must be checked. Multiple RVE classes (skin, sparse core, corners, intersections) may be required.

**Avoid double counting:** explicit porosity in geometric mesh should not be re-applied as empirical porosity loss inside the solid beads. Interlayer bond weakness remains a separate effect either way.

**Benefits:** tests the distinctive SOP claim, directly exploits the user's G-code parser, may improve location-dependent predictions. **Risks:** expensive geometry reconstruction, incorrect registration, assumption that as-commanded equals as-printed, insufficient contact/bond calibration, RVE boundary artifact bias.

**Decision:** implement after the whole-part orthotropic model validates; first benchmark two or three controlled print patterns. A complex whole-part solver should not precede proof that local G-code information improves anything.

### 11.6 Supporting candidate — fatigue

**Why it was shortlisted as future research:** repeated loading is a distinct physical failure mode. PhaseFieldX has fatigue/degradation code [C04]; [C10] studies quasi-static phase-field plus crack-growth-law approaches that may avoid full cycle-by-cycle FEM. But fatigue parameters and crack-initiation data cannot be manufactured from static tensile strength alone.

**Practical implementation:** define a limited set of controlled stress ratios and initial notch states, measure cycles-to-crack and crack growth, characterize `C,m` where Paris law applies, and preserve model uncertainty. Until these data exist, a fatigue GUI switch could produce misleading numbers. **Decision:** later stage.

### 11.7 Compact shortlist decision table

| Work package | Preferred candidate | Prerequisite | Definition of success | Stop/defer condition |
|---|---|---|---|---|
| Orthotropic FEM | Current DOLFINx + CalculiX cross-check | 5/9 meaningful engineering constants and directions | Held-out stiffness/load predictions beat isotropic | No reliable directional calibration |
| CZM | comet-fenicsx concepts, 3dcp-fea engineering ideas | Mode-I interface strength/energy | Correct load–opening and withheld delamination | Cannot identify interface properties |
| Creep | fenics-constitutive concepts | Hold/recovery measurements | Predict held-out creep time history | Fit fails across stress/temp levels |
| Phase-field | PhaseFieldX, Hageman comparison | `Gc`, strength, notch tests | Converged load/crack evolution that adds value | Exceeds budget or is more inaccurate than CZM |
| G-code local fields/RVE | Own parser + VOLCO + fedoo/fibergen | Registered G-code and credible bead geometry | Better held-out accuracy than uniform `C` | Detail does not improve prediction |
| Fatigue | PhaseFieldX + crack-growth law | Cyclic experiments and crack-growth data | Predict held-out cycles-to-failure with uncertainty | Missing calibration data |

### 11.8 Reference implementations to reproduce in order

The catalogue above covers more than the first campaign can establish. This comparison identifies the smallest useful reproduction from a source and the evidence Marcus should retain for each. Repository locations for the three codebases re-inspected in this revision are pinned below. External experiments in papers remain evidence from those papers.

| Reference | What can be exercised | Comparison and acceptance evidence |
|---|---|---|
| **COMET-FEniCSx orthotropic elasticity, lamipy/composipy, and CalculiX** | COMET supplies a plane-stress constitutive example. Your orthotropic helpers supply the 3D compliance basis. Laminate packages offer independent ABD references for ply stacks. CalculiX serves as a second volume solver. | Compare a symmetric laminate with an independent ABD calculation, then a 3D homogeneous cuboid in axis-aligned and off-axis cases. Check isotropic limit, positive strain energy, stiffness rotation and engineering-shear convention. Use identical traction/restraints and compare axial and transverse strain, reaction and energy. Passing the planar example only verifies the planar example. [COMET](https://bleyerj.github.io/comet-fenicsx/) · [lamipy](https://github.com/joaopbernhardt/lamipy) · [CalculiX](https://github.com/Dhondtguido/CalculiX) |
| **filaSim** | A fast voxel elastic comparison, with effective infill stiffness and selected transversely isotropic cases in the code. It exports field quantities and has load/support checks and separate strength screening. | Compare a solid unnotched coupon with the same modulus, Poisson ratio and constraints, then compare equivalent homogenized coupons where the material laws can be matched. Report element type, occupancy, mesh convergence, stress extraction method and measured runtime on the same hardware. Compare force–displacement or energy before local peaks. Measure runtime yourself before claiming a speedup. [Pinned code](https://github.com/CNCKitchen/smartInfillGenerator/tree/9f8a4e019e2b27b814b6b38443cd2ae3e0045f08) · [Verification manual](https://github.com/CNCKitchen/smartInfillGenerator/blob/9f8a4e019e2b27b814b6b38443cd2ae3e0045f08/docs/verification-manual.md) |
| **VOLCO, fedoo, fibergen and ciclope** | VOLCO examples turn G-code and settings into deposited geometry and include a voxel FEM example. fedoo has a periodic effective-stiffness example. fibergen is an alternative FFT solver for voxel microstructure. ciclope offers a route from voxels to a CalculiX model. | Start with known geometry, then one simple printed raster coupon. Check coordinate registration, geometric convergence, deposited volume and load-carrying connectivity. For homogenization, verify the fully solid limit and compare effective stiffness under independent load cases before applying it to a specimen model. Count voids in one representation per scale. [Pinned VOLCO examples](https://github.com/FullControlXYZ/volco/tree/0ea1398a824a5b67df91a4af3bf8775de10fcfbd/examples) · [fedoo periodic example](https://3mah.github.io/fedoo-docs/stable/examples/homogenization/periodic_homogenization.html) · [fibergen](https://github.com/fospald/fibergen) · [ciclope](https://github.com/ciclope-microFE/ciclope) |
| **COMET cohesive interface and PhaseFieldX** | COMET has runnable examples with failure restricted to chosen interfaces. PhaseFieldX has documented open implementations for crack evolution with its own environment. | First reproduce the traction–separation response and energy in a small interface model. Then compare a known-interface coupon with the measured curve and fracture location. For phase-field, reproduce a simple benchmark and test convergence relative to the model length scale first. Printed-PLA interface toughness and direction-dependent properties require their own identification. [COMET interface tutorial](https://bleyerj.github.io/comet-fenicsx/tours/interfaces/czm_interface_only/czm_interface_only.html) · [PhaseFieldX documentation](https://phasefieldx.readthedocs.io/) |
| **Rivet and Ochoa** | Primary papers for G-code-based geometry and local material modelling. Use their methods as design precedents. | Record CAD and G-code hashes and compare the same unmodified baseline, uniform directional model and mapped model against the same withheld data. Repository access or execution of the exact paper implementations was not established by this check. [Rivet et al.](https://doi.org/10.1016/j.addma.2022.103348) · [Ochoa et al.](https://doi.org/10.1089/3dp.2023.0325) |
| **Sabik, Bragaglia, Lampron, and Seibel & Kiendl** | Published FFF precedents for directional damage, laminate XFEM/cohesive models, anisotropic phase-field, and strand-resolved fracture. | Extract each paper’s material coefficients, calibration data, geometry and reported outcomes before attempting a reproduction. Verify matching coupon orientation, loading and fracture observables. The evidence inspected here was the published work. Open-source code for each exact solver deck or implementation remains to be verified. [Sabik et al.](https://www.sciencedirect.com/science/article/pii/S0167663622002708) · [Bragaglia et al.](https://doi.org/10.1016/j.compstruct.2023.117379) · [Lampron et al.](https://www.sciencedirect.com/science/article/pii/S0013794423006252) · [Seibel & Kiendl](https://doi.org/10.1007/s40964-025-01021-8) |

For the long-term comparison, keep geometry and loading fixed when adding directional elasticity, then keep the calibrated material inputs fixed where possible when switching from uniform material to spatial fields. Measure at least force–displacement error and stiffness error on held-out cases. Score peak load and failure location only for models with a suitable failure observable. Put computational cost, numerical verification and physical error in the same results table so an expensive model is adopted only for a measurable gain.

---

## 12. Relevant experimental and modeling literature

This section includes literature discussed in earlier responses **plus externally rechecked sources**. The project is particularly sensitive to scientific studies of **printed PLA**, rather than generic metallic or concrete constitutive models.

### 12.1 Orthotropic printed PLA: 2024 study

**Title:** *Orthotropic mechanical properties of PLA materials fabricated by fused deposition modeling* [L01]. Journal source [L01], DOI `10.1016/j.tws.2024.111800`.

The authors measured mechanical behavior and calibrated orthotropic elasticity and an orthotropic **Hill48 yield criterion**. Implications:

- Directional elastic and yield properties are experimentally important.
- A Hill48 material yield law is a plausible comparison candidate, not an automatic breaking-force law.
- Printer settings and actual material are essential to reproducing results.

**Project action:** build a material-data schema that can hold independently measured `E`, `G`, Poisson ratios, directional strengths/yield limits and provenance. Do not copy article numbers as universally valid PLA material constants.

### 12.2 Orientation and creep: 2023 study

**Title:** *Numerical and experimental investigation on creep response of 3D printed Polylactic acid (PLA) samples. Part I: The effect of building direction and unidirectional raster orientation* [L02]. It tested creep behavior and compared **Zener, Burgers and modified Burgers** rheological models. The existence of several candidate fits is an argument for model selection and validation by time history, not automatic choice.

**Project action:** plan creep data with more than one stress level and orientation. Preserve raw load/extension and temperature, not only fitted parameters.

### 12.3 Heat treatment / temperature-dependent creep: 2025 study

**Title:** *Enhancing the creep resistance of 3D-printed polylactic acid at varied operating temperatures by heat treatment: An experimental and numerical analysis* [L03]. It examined heat treatment and various temperatures/load levels and included modified-Burgers numerical modeling. This reinforces the need to record conditioning, thermal history and measured temperature.

### 12.4 VOLCO / VOLCO-X geometry publications

VOLCO's README [V01] links original research on predictive 3D-printed microarchitecture and *VOLCO-X: Numerical simulation of material distribution and voids in extrusion additive manufacturing* [L04]. The first task of any integration is to reproduce published/supplied geometry examples and volume conservation, **not** to claim verified fracture accuracy from the existence of geometry research.

### 12.5 Interlayer/interfilament fracture and DIC

An experimental 2022 PLA work on interlayer/interfilament mode-I failure was discussed in the previous research response [L05]. The central finding relevant to modeling is that the two interface categories can behave differently and a single universal layer strength is not necessarily sufficient. Before citing exact quantitative values, retrieve that exact article and verify specimen construction and fracture method; this dossier preserves the *research direction* without inventing parameter values.

### 12.6 Strand-resolved FFF fracture: 2025 study

**Title:** *A finite element approach for modelling the fracture behaviour of unidirectional FFF-printed parts* [L06]. Open-access journal paper and PMC version. Represents printed strand cross sections approximately with octagons, discusses element erosion/deletion and compares simulation failure with printed specimens. It supports exploring mesostructural geometry and fracture, but neither proves that full-part explicit bead FEA is practical on a 32 GB PC nor that element deletion is universally mesh-objective.

### 12.7 Fracture orientation/infill strategy: 2025–2026 studies

Selected related works include *Evaluating the role of printing orientation and infill strategy on 3D-printed PLA failure mechanisms* [L07], 2025 notched fracture work [L12], and *Effects of Printing Patterns on Fracture Behavior in 3D-Printed Polymer Structures* [L08], published online in October 2026. Collectively they motivate measurements on multiple orientations, notches and perimeter/infill configurations. Quantitative laws should be taken from individual experiments, not generalized between papers without consistent print settings.

### 12.8 Fatigue of notched PLA: 2025 paper

*Fatigue Life Assessment of Notched PLA Manufactured Using FDM 3D-Printing Technique* [L11] investigates cracks in notched/holed FFF-PLA and fatigue life, with microscopy/DIC-related observations. Such studies are relevant to choosing fatigue test geometries and defining initiation versus propagation, but static tensile data cannot replace a fatigue calibration program.

### 12.9 Phase-field theory and implementation papers

- PhaseFieldX is described in the project's package/research pages [C04], and its theory/references include the classic Miehe formulation and energy splits.
- Hageman, *Cohesive phase-field fracture with an explicit strength surface: an eigenstrain-based return-mapping formulation*, *Engineering Fracture Mechanics* 343 (2026) 112292, DOI `10.1016/j.engfracmech.2026.112292` [L13].
- Vicentini, Heinzmann, Carrara and De Lorenzis, *Variational phase-field modeling of cohesive fracture with flexibly tunable strength surface*, *Journal of the Mechanics and Physics of Solids* (2025), DOI `10.1016/j.jmps.2025.106424` [L14].

These supply candidate mathematical formulations, **not ready-made FFF-specific calibration parameters**.

### 12.10 Phase-field fatigue implementation

The GitHub project [C10] describes a hybrid LEFM/phase-field strategy for fatigue propagation without simulating every load cycle. This is potentially aligned with a five-hour budget, but a full fatigue-life model must account for crack initiation assumptions and calibrate material-specific crack-growth data. Do not assume a single fatigue law works across Z-oriented and XY-oriented PLA specimens.

### 12.11 Full papers remain more authoritative than search snippets

Most source URLs are publisher abstracts, PMC papers, project READMEs or technical documentation. When writing formal SOP results, obtain the full relevant paper where permitted and verify methods, sample sizes, temperature, actual extrusion conditions, exact assumptions and confidence intervals. Bibliographic metadata and excerpts were checked, but not every article was fully reproduced or statistically reanalyzed here.

---

## 13. Mathematical formulations and calibration requirements

### 13.1 Baseline axial tension

Nominal axial stress and strain:

\[
\sigma_{nom}=\frac{F}{A},\qquad
\epsilon_{nom}=\frac{\Delta L}{L_0},\qquad
E\approx\frac{\Delta \sigma}{\Delta\epsilon}
\]

where `A` should use actual measured specimen dimensions for physical tests. Grip/frame compliance matters: machine crosshead displacement is not automatically specimen gauge strain.

### 13.2 Linear isotropic elasticity

\[
\boldsymbol\sigma=\lambda\,\mathrm{tr}(\boldsymbol\epsilon)\mathbf I+2\mu\boldsymbol\epsilon,
\quad \mu=\frac{E}{2(1+\nu)},\quad\lambda=\frac{E\nu}{(1+\nu)(1-2\nu)}.
\]

`E` and `nu` cannot represent directional bonding differences. The current production stage implements this form [P05].

### 13.3 Linear orthotropic elasticity

In engineering notation:

\[
\begin{bmatrix}\epsilon_1\\\epsilon_2\\\epsilon_3\\\gamma_{23}\\\gamma_{13}\\\gamma_{12}\end{bmatrix}
=\mathsf S\,
\begin{bmatrix}\sigma_1\\\sigma_2\\\sigma_3\\\tau_{23}\\\tau_{13}\\\tau_{12}\end{bmatrix},
\quad\mathsf C=\mathsf S^{-1}.
\]

The usual compliance `S` uses diagonal normal terms `1/E_i`, diagonal shear terms `1/G_ij`, and off-diagonal Poisson couplings obeying reciprocal symmetry `nu_ij/E_i = nu_ji/E_j` under a consistent index convention. Transform the fourth-order tensor with the chosen local material axes. Carelessly rotating a 6×6 Voigt matrix as if it were an ordinary 2D tensor is wrong because engineering shear components require conventions.

Material admissibility: elastic strain energy `0.5*epsilon:C:epsilon` should be positive for every nonzero admissible strain; check positive definiteness of the associated symmetric stiffness matrix and reciprocal Poisson consistency.

### 13.4 CLT and effective properties

A laminate's extensional/bending response can be assembled from ply stiffnesses and layer positions. It is an excellent quick baseline for in-plane layer effects, but its assumptions may fail for sparse nonuniform infill or 3D notch fields. An RVE effective tensor `C_eff` is derived by applying independent macroscopic strains and volume-averaging stress with appropriate boundary conditions.

### 13.5 Tensile and flexural response

For a simple rectangular, small-deflection, slender Euler–Bernoulli beam (idealized 3-point bending, center point load `F`, simply supported span `L`):

\[
\delta_{mid}=\frac{FL^3}{48EI},\qquad I=\frac{bh^3}{12}.
\]

This is a **verification reference**, not a realistic roller-contact or thick-anisotropic-beam result. Timoshenko shear correction may matter for short/thick beams; exact physical supports and specimen geometry matter.

### 13.6 Maximum stress and Tsai–Wu

Maximum-stress index can be expressed schematically as the maximum of ratios of stress components to measured directional allowables. The Tsai–Wu scalar polynomial includes linear and quadratic stress terms:

\[
I_{TW}=\sum_i F_i\sigma_i+\sum_{i,j}F_{ij}\sigma_i\sigma_j.
\]

An index reaching one is a **calibrated failure-onset prediction under the criterion**, not a complete crack propagation solution. Interaction `F_12` and signs of strength limits require explicit identification/assumptions [P02].

### 13.7 Viscoelasticity

A Prony/generalized-Maxwell stress-relaxation modulus may be represented:

\[
E(t)=E_\infty+\sum_{i=1}^{N} E_i e^{-t/\tau_i}.
\]

These are relaxation moduli, not direct creep-compliance curves. Recover creep from the complete constitutive equations and history, or fit a compliance representation separately. For a linear viscoelastic solid the stress history is a convolution of relaxation modulus and strain rate; model time steps must capture loading/relaxation scales.

A classical four-element Burgers creep compliance under step stress `sigma_0` may be written:

\[
\epsilon(t)=\sigma_0\left[\frac1{E_M}+\frac{t}{\eta_M}+
\frac1{E_K}\left(1-e^{-tE_K/\eta_K}\right)\right],
\]

under its ideal 1D assumptions. Real FFF creep may be nonlinear, anisotropic and temperature dependent; fitting this form does not establish an accurate 3D creep law.

### 13.8 LEFM and J-integral

In a linear elastic isotropic body, appropriate mode-I settings relate energy release and stress intensity by `G=K_I^2/E'`, with `E'=E` in plane stress and `E'=E/(1-nu^2)` in plane strain. Do not apply this scalar relation unmodified to general orthotropic solids or mixed-mode conditions. `J` is a path-independent energy integral only under its assumptions. If a fracture process zone is large relative to the crack and specimen, LEFM may fail.

### 13.9 Cohesive laws

For mode-I traction `T(delta)`:

\[
G_{Ic}=\int_0^{\delta_f}T(\delta)\,d\delta.
\]

For an ideal bilinear triangular envelope with peak traction `Tmax`, zero at opening `delta_f`, its area is `G_Ic=0.5*Tmax*delta_f` if no other branches complicate the geometry. The initial slope `K0` should be high enough not to dominate bulk elastic compliance but not so high as to make the numerical problem impractically ill-conditioned. Mixed mode needs a separate fracture-energy rule and calibrated shear strength/energy. Fracture energy in a coherent `N,mm,MPa` system can be represented as `N/mm = MPa*mm`.

### 13.10 Phase-field fracture

A common AT2-like regularization of crack surface energy is schematically:

\[
\mathcal E(u,d)=\int_\Omega g(d)\psi_e(\epsilon(u))\,dV+
G_c\int_\Omega\left(\frac{d^2}{2\ell}+\frac\ell2|\nabla d|^2\right)dV.
\]

`d` in `[0,1]` is damage, `g(d)` degrades selected elastic energy, and `ell` is a numerical/regularization length scale. The full model must specify tension/compression split, irreversibility, residual stiffness, and a consistent incremental solve. The exact coefficients and strength-onset relation vary among AT1, AT2 and cohesive phase-field formulations.

### 13.11 Paris law and fatigue

\[
\frac{da}{dN}=C(\Delta K)^m.
\]

Requires a valid crack-growth regime and fitted `C,m`; stress ratio, temperature, build orientation and crack geometry can change measured behavior. It does **not** automatically predict the number of cycles before a crack becomes established.

### 13.12 Failure and dimensional consistency

A trustworthy material model must document:

- Stress unit (`MPa = N/mm²` vs `Pa`).
- `Gc` and fracture energy unit (`N/mm` or `J/m²`, with conversion).
- Force (`N`), length (`mm`) and time (`s` or physical creep-time unit).
- Poisson ratios and shear convention (`gamma = 2*epsilon_xy`).
- Engineering versus true stress/strain, especially at larger deformation.
- Reference temperature and moisture/annealing state.
- Time/load increment, true applied history, and strain-rate definition.

Mixed-unit mistakes can lead to beautiful but nonsense contour plots. Code-level unit gates should be as strong as provenance checks.

---

## 14. Specimen and test campaign strategy

### 14.1 Purpose of an experimental campaign

A simulation can be calibrated to many existing measurements with sufficient parameters. The more demanding question is whether it predicts **new** measurements. Therefore define separate datasets before fitting:

1. **Numerical verification set:** no physical fitting, known analytical answers.
2. **Calibration set:** chosen orientation/rate/temperature specimens used to identify `C`, strengths, `Gc`, relaxation times, etc.
3. **Validation set:** withheld specimens/configurations; predictions written/stored before reviewing outcomes.
4. **Robustness set:** optional new machines/material batches or print settings.

### 14.2 Proposed main matrix

The project's roadmap [P02] discusses coupon families A–G; the following is a restatement of the general design logic rather than a guarantee the physical campaign has been run.

| Family | Proposed experiment | Main measurable quantities | Primary model |
|---|---|---|---|
| A | In-plane 0° tensile coupons | `E1`, tensile response | Orthotropic baseline |
| B | Orthogonal 90° tensile coupons | `E2` and strength | Orthotropic baseline |
| C | Build-Z/weak-layer tensile or modified test | `E3`, cross-layer strength | Interface/orthotropy |
| D | ±45°/off-axis tensile, optionally DIC | shear-related data, Poisson/rotation checks | Orthotropy/Tsai–Wu |
| E | Held-out three-point bend bars | flexural stiffness/peak load/failure position | **Validation** for elastic+strength models |
| F | Notched/SENB or CT specimens | fracture driving force and failure path | LEFM/phase-field |
| G | Interlayer DCB/opening or validated alternative | Mode-I interface energy/strength | CZM |
| Creep | load/hold/unload for selected axes | creep strain and recovery curves | Viscoelasticity |
| Fatigue | cyclic stress at controlled ratio | cycles-to-crack/growth/failure | Fatigue after data exist |

**Caution:** printed PLA is not a conventional laminated fiber composite. Test standards for plastics, composites and adhesive interfaces may not map one-to-one to nonstandard specimens; document deviations and justify geometric interpretation.

### 14.3 Standards discussed in the project

Earlier project research referenced:

- ASTM D638-22 for standard tensile dog-bone specimen shapes; Types I/IV/V are in code.
- ISO 527-1 and ISO 527-2 for plastics tension.
- ISO 178 for flexural properties of plastics.
- Impact: ISO 179 (Charpy) or ISO 180 (Izod) depending on the fixture/test plan.
- ASTM D5045 for suitable plane-strain fracture toughness tests of plastics, with validity requirements.
- ASTM D5528 for Mode-I DCB of unidirectional fiber-reinforced polymer matrix composites: **not automatically valid as a direct standard for pure-PLA interlayer bonds**.
- Prior project exploration included Japanese JIS tensile/flexural/impact documents; no proprietary copyrighted standard text is reproduced here.

Check current applicable revisions and actual authorized standards access before a final SOP method section. Listing a standard does not imply the rig meets its calibration or geometry requirements.

### 14.4 Physical test rig considerations

Prior project planning included a modular aluminum-extrusion test rig with dual lead screws and shared electronics for tensile/bending/impact modes, automated capture, and a possible enclosed temperature chamber. These are **design ideas from project context**, not verified completed hardware.

The most important practical measurements are:

- Force transducer calibration and zero/tare.
- Independent displacement/gauge strain rather than assuming crosshead travel equals coupon elongation.
- Machine/grip compliance correction, grip slip detection and alignment.
- Measured printed gauge width/thickness and cross-section variation.
- Print temperatures, nozzle/line width, layer height, speeds, build orientation, filament batch, relative humidity and post-processing.
- Specimen count and handling of outliers/failures.
- Fracture photograph/DIC path and definition of first damage versus complete separation.
- Chamber thermal gradients, dwell time and thermal stability before loading.
- Safety enclosure; no unattended physical test with hazardous moving parts/heaters without an adequate safety system. Computational simulations can be unattended under more permissive conditions.

### 14.5 Critical physical controls

Creep and strength vary with temperature, load rate, moisture, print bonding and specimen conditioning. Comparing simulated parameter settings with unmatched physical print batches can produce a false conclusion about whether G-code helps. A design of experiments should change **one factor at a time** when possible, or use a structured factorial design and record all factors.

### 14.6 Marcus’s acquisition and calibration program

**Status on 30 November 2026.** Marcus confirms that his own specimen measurements and calibration records are still to come. His existing application can import and reduce tensile datasets and store their provenance. The checked-in workspace has a compliance value and a text field for the calibration source. The September pre-rig plan specifies immutable calibration records and linked measurements. That recorder, its device adapter, its calibration workflow and its real measurements are future work. [Pinned workspace model](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/study_models.py) · [Pre-rig plan](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/docs/superpowers/plans/2026-09-30-pre-rig-software-completion-plan.md#priority-6--freeze-the-rig-data-contract-before-firmware-is-finished)

#### Program ownership and sequence

Start with a local recording program that can replay a fixture and import a completed test into the existing browser application. A device adapter can later read the load cell, crosshead position and optional extensometer or camera output. The recorder creates a run ID and freezes the specimen, protocol, fixture and approved calibration IDs at the start. It preserves the incoming samples, attaches events and photos, performs quality checks, and makes the completed run available to StyrkeAnalyse-FDM. This lets the same import workflow exercise simulated, replayed and physical streams. The first hardware integration is a recording path. The physical machine’s controller and laboratory safeguards govern actuation independently of the GUI and data logger.

```mermaid
flowchart TD
    Sensors["Rig sensors or fixture replay"] --> Capture["Recorder preserves raw samples"]
    References["Reference observations"] --> Record["Approved calibration record"]
    Record --> Derived["Convert to physical units"]
    Capture --> Derived
    Derived --> Reduce["Existing tensile reduction"]
    Reduce --> Compare["Campaign and model comparison"]
```

Use separate records for three different activities.

| Activity | What is calibrated or checked | Evidence stored and how it is used |
|---|---|---|
| **Force and displacement calibration** | The relation between raw channel readings and physical units, independently for the force channel and each displacement or strain channel. | Reference instrument ID and certificate or other provenance, overlapping usable interval, raw observations, unit and sign, fitted coefficients, residuals, loading/unloading differences where available, stated uncertainty, fixture, operator, date and review status. The measurement attaches to exact approved versions. |
| **Machine compliance characterization** | Elastic motion of the load train under load for the relevant grip and fixture setup. It is distinct from force calibration and coupon stiffness. | A reference measurement with known or independently measured deformation, retained fit and residuals, valid load interval and fixture ID. Use an explicit compliance correction only where the setup and interval support it. Report crosshead-based output separately from direct gauge-based strain. |
| **Material-parameter identification** | Elastic constants, strength thresholds or fracture properties of printed specimens. | Input run IDs, specimen/batch split, fit objective, model revision, parameter uncertainty and applicability. It uses reduced observations and produces a material profile for modelling. Holding out validation runs protects the assessment of prediction. |

A session tare records the zero offset under defined conditions. Force sensitivity, hysteresis, drift and displacement scale need independent reference observations. The recorder can automate capture, fitting, record creation, residual plots and reminders to review a calibration. The operator supplies the physical reference and review. Store a certified calibration or an in-house check according to the evidence available. For institutional testing, the applicable laboratory procedure determines the range, acceptance criteria and supervision. The public standards descriptions establish the roles of the methods and do not establish compliance for this rig. [ASTM E4-24, force calibration and verification](https://store.astm.org/e0004-24.html) · [ISO 9513:2012, extensometer-system calibration in its stated scope](https://www.iso.org/standard/41619.html) · [ISO 527-1:2019, plastics tensile testing](https://www.iso.org/standard/527-1)

#### Proposed records and files

The following is the implementation contract for the future recorder. The filenames are proposed and the numeric fields have no specimen values yet.

| Record | Minimum fields |
|---|---|
| **Specimen** | Stable specimen ID, material and batch, print batch and job ID, slicer profile and G-code hash where available, build direction and raster relative to the loading axis, conditioning, gauge length, actual gauge dimensions and their measurement method. Width and thickness are individually recorded. Preserve repeated measurements and how the effective dimension was chosen. |
| **Calibration** | Unique immutable ID, revision or superseded ID, sensor serial and signal chain, fixture/version, reference identity, expected and observed readings, units, method/fit version, coefficients, valid range, checks/residuals, uncertainty, review timestamp and hash of evidence. A failed or draft calibration stays identifiable. |
| **Measurement run** | Run and specimen IDs, protocol/revision, fixture/rig identity, recorder/firmware versions, timestamp, linked calibration IDs, data origin, status and quality flags, file sizes and hashes. Include commanded motion as a separately tagged field if available. |
| **Raw samples** | Sequence counter, monotonic device time where available, host receipt time, native force-channel reading and native position-channel reading, channel validity and overflow flags. Crosshead position and specimen gauge extension use separate columns. Preserve the wire stream as an optional evidence artifact when the adapter can capture it. |
| **Derived samples and events** | Converted force in N, crosshead and gauge displacement in mm, any temperature in °C, synchronization metadata, unit/sign convention, conversion-version and source/target calibration link. Tare, start, stop, disconnect, saturation, suspected slip/fracture and operator annotation are timestamped events. |
| **Reduction and prediction** | Immutable input run hash, selected loading/modulus interval, analysis settings and code version, force/stress measures, data warnings or exclusions, material-profile ID and any model/run links. Record why an interval or specimen was rejected. |

Suggested bundle per capture:

```text
runs/<run-id>/
  manifest.json          identities, capture status, calibration links and hashes
  raw.csv                time, sequence and native values
  engineering.csv        converted channels for the existing CSV import
  events.jsonl           tare, operator marks, detected gaps and diagnostics
  evidence/              optional photographs, instrument export or camera index
calibrations/<calibration-id>/
  record.json            sensor, reference, fit, range and approval
  observations.csv       readings used for the fit and independent checks
```

A versioned manifest can be the bridge between the recorder and the existing campaign. For the first iteration, export a finite numeric force and displacement pair with the units, column names and geometry supplied explicitly to the current import. Store the recorder’s original bundle alongside the imported study. The eventual adapter imports the manifest, freezes calibration and raw data as upstream artifacts, and records their links on the formal tensile Run. This extends the existing specimen/campaign schema without requiring a second specimen database. Write into a staging area during capture, finalize by atomic rename after hash verification, and preserve interrupted data with a partial status. Retry the same import by immutable run ID and content hash. Conflicting payloads for the same ID require review. Record missing samples and clock drift explicitly. A wall-clock timestamp alone is insufficient for calculating time differences or synchronizing camera frames.

#### Experimental data reduction and acceptance

1. Confirm a compatible calibration for each channel used by the analysis and whether readings stayed within its stated range. Record device gaps, clipping, disconnection and any zero shift.
2. Preserve the raw trace. Record the chosen tensile loading interval, preload/origin rule, force sign, specimen dimensions and the reason for manual annotations. A force decline is an event to inspect. Confirm rupture and its location with the recorded observations or photo.
3. In a valid tensile loading interval, compute signed force and engineering stress with the measured initial gauge area. Separately report peak force, force at observed rupture where detectable, and the associated strains if the strain measurement supports them.
4. For modulus, use gauge displacement when available and retain the documented measurement interval. The current implementation uses a 0.0005–0.0025 strain chord and requires the full interval. If using crosshead displacement, establish a fixture-specific compliance correction first. A grip slip or a large seating adjustment needs separate investigation. Report which strain source was used.
5. Preserve failed, interrupted and suspect runs. Withhold unusable measurements from the relevant statistic with an explicit reason. For an orientation comparison, report every specimen’s disposition and the actual valid count. Attach the archived raw files, fit evidence and result metadata to the figures to preserve traceability.

**Integration traps already reproduced.** The current peak implementation takes the largest absolute force even after normalizing direction. A trace of 0, +400 and −900 N gives 900 N as the reported peak although the selected tensile direction is positive. The current modulus code checks monotonicity across all corrected samples. An unloading tail after a valid early strain window can make the test ineligible. The recorder should store the full trace and a defined loading interval. The reduction stage should apply sign-aware peak detection and evaluate monotonicity over a scientifically justified interval. These remain open code changes. [Peak extraction](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/gui_analysis.py#L120) · [Modulus reduction](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/replicates.py#L81)

**Acceptance before real measurements.** A synthetic replay should exercise normal loading and rupture, sign reversal or misconfiguration, lost samples, unsynchronized timestamps, sensor saturation, an invalid calibration, and power-loss recovery. Check exact preservation of sample order and data hashes, rejection of invalid conversion, and matching outputs after repeat import. Include a replay with a valid modulus window followed by unloading, one with a wrong-sign excursion, and separate direct-gauge and crosshead fixtures. Label all such records `synthetic` or `replayed` with an upstream source identity. Physical acceptance starts when reference observations are captured and equipment is checked under the chosen laboratory method. Simulated fixture recovery demonstrates the software path.

**Verified external analogue.** CNC Kitchen’s Open-Pull contains Arduino firmware and serial output, a spreadsheet-based analysis approach and references to optical extensometry. The inspected firmware’s normal transmitted measurement is a scalar `loadValue`, alongside textual state messages. It is a useful serial-stream precedent for writing and testing an adapter. Synchronized force and gauge channels, durable calibration records, immutable run packages and linkage into a versioned campaign are the added design responsibilities in Marcus’s program. [Open-Pull source at 5501741](https://github.com/CNCKitchen/Open-Pull/tree/55017419fae89409b1098540212e1620b1e46d0b) · [Firmware](https://github.com/CNCKitchen/Open-Pull/blob/55017419fae89409b1098540212e1620b1e46d0b/Arduino/OpenPull/OpenPull.ino#L255)

---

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

## 19. Graphical interface requirements

The existing GUI is *not wasted effort*. It is a key enabling feature for unattended scientific workflow. The objective is a **study manager**, not merely a mesh viewer.

### 19.1 Primary application areas

**Dashboard:** number of queued/running/complete/failed jobs; last successful result; warnings such as low disk; current worker status; recent scientific quality checks.

**Study builder:** specimen family and measured dimensions; G-code/print metadata, test campaign link; material model, boundary conditions, mesh settings, requested solver precision; time/resource budget; expected quantities of interest.

**Queue:** grouped batch submissions, priority, dependencies, attempt history, cancel/resume actions; a clear distinction between pending and running jobs.

**Live progress:** accepted steps, residuals, iteration history, applied force, simulated physical time, last checkpoint, RAM and elapsed wall time. Hide unsupported metrics rather than fake them.

**Results:** synchronized 3D displacement/stress/damage fields with consistent color scale; force–displacement and stress–strain; creep displacement versus **physical** time; stiffness/modulus and failure index; fracture energy/damage snapshots and curve comparisons.

**Validation:** measured-versus-predicted curve overlay, residual and uncertainty, held-out dataset split, calibration source IDs, numerical convergence summary, and a concise supported claim about validity.

**Reproducibility:** exact source commit, container image, material, mesh hash, solver version, units, boundary conditions, scientific assumptions, runtime/peak RAM and checkpoint provenance.

### 19.2 Suggested model-selection controls

```text
Model family
  ( ) Elastic baseline
  ( ) Orthotropic elastic + failure screening
  ( ) Incremental plastic / nonlinear bending
  ( ) Viscoelastic creep
  ( ) Cohesive interface failure
  ( ) Phase-field fracture
  ( ) G-code informed field / RVE study

Specimen / geometry
  ASTM D638 Type I / IV / V / rectangular / bend bar / custom validated mesh

Material definition
  bulk printed PLA profile / fitted orthotropy / interface profile /
  creep-history profile / fracture profile

Execution
  fast reference / normal / extensive, wall limit, mesh policy,
  checkpoint interval, priority, optional prerequisite jobs
```

The GUI should prevent inconsistent combinations; for example, do not allow 'predict creep rupture' from a purely recoverable Standard Linear Solid without an additional rupture law.

### 19.3 Model-result labels

Use explicit result types:

- `numerically_verified` ≠ `experimentally_validated`.
- `first_damage_force` ≠ `peak_force` ≠ `complete_separation_force`.
- `von_mises_stress` ≠ `interlayer_failure_index`.
- `simulated_physical_time` ≠ `wall_time_seconds`.
- `mesh_coarse`/`mesh_refined` controls do not imply convergence without evidence.
- `developer_benchmark` ≠ `measured_on_this_PC`.

### 19.4 Export capabilities

A good run should generate:

- Human-readable Markdown/HTML summary.
- Machine-readable JSON/Parquet/CSV tables.
- VTK/XDMF/HDF5/ADIOS2 field outputs where supported.
- Static figures: force–displacement, residuals, damage maps, convergence error.
- Provenance manifest and calibration source pointers.
- Reproducible input bundle and selected logs/checkpoints.

If a paper or SOP uses a result, keep an immutable snapshot of the exact figure data and analysis code.

---

## 20. Model-comparison and validation methodology

### 20.1 Controlled comparison arms

An eventual experiment can compare the following **without treating one as automatically superior**:

| Arm | Geometry representation | Mechanics | Additional information |
|---|---|---|---|
| A | Standard CAD | Isotropic linear elasticity | `E,nu` |
| B | Standard CAD | Uniform orthotropic elasticity | Mean measured `C` |
| C | Standard CAD | Orthotropic + failure initiation | Directional strengths/yield |
| D | Standard CAD | Orthotropic + selected CZM interfaces | `Gc`, interface strength |
| E | Standard CAD | Orthotropic + phase-field | `Gc`, phase-field/strength calibration |
| F | CAD with local material fields | Orthotropic + local G-code density/orientation | Actual slicer paths |
| G | Small VOLCO geometry | Explicit linear elasticity and, if justified, interface law | Reconstructed bead voids |
| H | Whole-part CAD with VOLCO-derived RVE tensors | Homogenized FEM | Microstructure effective `C_eff` |
| I | filaSim part | Its print-aware elastic model | Its own homogenized settings/material calibration |

Not every arm should be compared on the same first task. Start A/B/C for stiffness and strength screening; D/E for fracture; F/H/G for G-code fidelity; viscoelastic creep is a separate temporal experiment.

### 20.2 Fair comparisons

- Fix printer/material batch for a direct modeling experiment.
- Use the **same calibration data** where models require comparable parameters.
- Predeclare the validation specimens and outputs before viewing them.
- Use actual measured dimensions for physical specimens.
- Compare forces/strains at matched reference points with justified boundary conditions.
- Keep mesh-convergence tolerance documented and comparable, not necessarily identical cell counts.
- Record peak RAM and wall time for each run.
- Report negative results and failed models, not only the most favorable cases.

### 20.3 Recommended quantities of interest

1. Elastic chord/tangent modulus in an explicitly defined low-strain range.
2. Reaction force versus measured/gauge extension curve.
3. Peak force at failure and displacement at peak.
4. Energy to failure (area under curve) when measurement supports it.
5. Failure location distance from predicted damage hot spot or categorical failure mode.
6. Creep strain at specified physical times and recovery after unloading.
7. Fatigue crack-growth rate / life when cycling data available.
8. Compute cost (peak RSS, CPU time, wall time and failed attempts).

### 20.4 Error definitions

For scalar quantities with nonzero observed values:

\[
\mathrm{Relative\ error}=\frac{|\hat y-y|}{|y|},
\quad
\mathrm{bias}=\mathrm{mean}(\hat y-y),
\quad
\mathrm{RMSE}=\sqrt{\mathrm{mean}[(\hat y-y)^2]}.
\]

For full curves, align physical coordinates consistently and compare over a shared valid range; report load/extension and energy errors separately. Beware that shifting the extensometer zero or mixing machine displacement with gauge strain can dominate curve RMSE. The experimental specimen-to-specimen scatter may be larger than claimed model improvements.

### 20.5 Uncertainty and identification

Sources of uncertainty:

- Geometry: as-printed width/thickness/voids.
- Instrumentation: force calibration, extension measurement, support compliance.
- Process: temperatures, print speed, batch variability, filament moisture and orientation.
- Fitted parameters: cross-correlated modulus/Poisson/strength/toughness values.
- Discretization: mesh resolution, cut-cell bias, stress recovery, phase-field length scale.
- Model form: continuum vs interface vs explicit geometry, assumed crack plane, choice of creep law.

Use replicates, confidence intervals/credible intervals as applicable, parameter sensitivity and at least one held-out condition. Do not quote tiny numerical fit errors as physical predictive accuracy.

### 20.6 Suggested decision rule

An advanced model deserves routine use if it:

1. Passes mathematical/numerical verification.
2. Uses identifiably calibrated parameters and transparent assumptions.
3. Improves prediction on held-out specimens beyond expected measurement variation, or captures a necessary physical phenomenon simple models cannot.
4. Remains usable within allocated RAM/time on representative research cases.
5. Produces reproducible outputs and diagnostics, including honest failed runs.

A model that runs for four hours but performs no better than a two-minute orthotropic model need not be the default.

---

## 21. Recommended code architecture and integration contracts

### 21.1 Do not rewrite the GUI or remove working stages

The current abstractions—study, specimen, material profile, stage registry, sealed requests, immutable run/artifact records—already fit the expanded scope. Add **new stage IDs and schemas** while retaining the existing isotropic stage as a verification oracle.

### 21.2 Proposed modules, not yet implemented

```text
src/fdm_strength/
  materials/
    orthotropic.py            # engineering constants -> C, checks, frame rotation
    material_registry.py      # versioned profile identity/calibration dataset
    viscoelastic.py           # constitutive state and model definitions
    cohesive.py               # mode-I/II laws and history schema
    failure_indices.py        # calibrated screening only
  meshing/
    bending.py                # parametric bars, supports, load patches
    interfaces.py             # designated layer or bead facets
    local_refinement.py       # convergence/regridding policy
  solvers/
    orthotropic_fem_stage.py
    bending_nonlinear_stage.py
    viscoelastic_stage.py
    cohesive_stage.py
    phasefield_stage.py
  gcode/
    spatial_fields.py         # densities, local orientation maps
    registration.py           # CAD/toolpath/reference frames
    volco_adapter.py          # version-pinned isolated process output
  homogenization/
    rve_contract.py
    effective_stiffness.py
  scheduling/
    durable_jobs.py           # SQLite jobs/attempts/dependencies
    leases.py
    checkpoint_store.py
    scheduler.py
    resource_policy.py
  validation/
    curve_metrics.py
    uncertainty.py
    holdout_splits.py
    compare_models.py
```

Names and layout are a **proposal**, not claims about existing directories. Preserve existing compatibility contracts and avoid introducing a second parallel, inconsistent study schema.

### 21.3 Scientific request envelope

The heavy stage inputs should be explicit and immutable. Example conceptual JSON schema fields:

```json
{
  "schema_version": 3,
  "operation": "fdm-l4-czm",
  "specimen": {"type": "interlayer_coupon", "geometry_sha256": "..."},
  "material_profile_sha256": "...",
  "interface_profile_sha256": "...",
  "boundary_condition_set_sha256": "...",
  "mesh_settings": {"element_order": 2, "target_size_mm": 0.35},
  "load_history_sha256": "...",
  "physics": {"mode": "mixed_mode_cohesive", "units": "N-mm-MPa-s"},
  "execution_policy": {"resource_class": "heavy", "max_wall_seconds": 18000},
  "provenance": {"source_commit": "...", "image_digest": "..."}
}
```

This is illustrative and contains placeholders, not actual valid submission data. The server—not the UI—must determine allowed executable image, command and resource ceilings; UI input may choose only enumerated documented profiles.

### 21.4 Stage types and escalation

| Proposed stage | Mathematical purpose | Output |
|---|---|---|
| `fdm-l3-orthotropic` | Elastic tensor by region/raster | `u`, `sigma`, stiffness and indices |
| `fdm-l3-flexure` | Roller-supported bending, initially elastic | force/extension, field, support reactions |
| `fdm-l4-creep` | Incremental viscoelastic/plastic history | `u(t)`, history state, recoverable/irreversible strain |
| `fdm-l4-czm` | Incremental interface damage | load–separation, crack/damage map, energy |
| `fdm-l5-phasefield` | Coupled damage and displacement | damage field, reaction curve, energy history |
| `fdm-rve-volco` | Convert print instructions to voxel RVE | occupancy, porosity, geometry checks |
| `fdm-rve-homogenize` | Derive effective `C_eff` | 6×6 tensor, convergence/periodicity checks |
| `fdm-compare-models` | Matched held-out comparison | metrics and publication-ready figures |

These IDs are **suggested**, not existing registered operations. Version each stage independently and keep scientific identity checks.

### 21.5 Container isolation/version mismatch

Several candidate implementations demand different Python and DOLFINx versions:

- Host: current DOLFINx 0.11.0.post0.
- PhaseFieldX inspected current environment: DOLFINx 0.11.0.
- Hageman research code inspected environment: DOLFINx 0.10.0.
- fenics-constitutive inspected environment: DOLFINx 0.9.x.
- HomiCSx inspected environment: DOLFINx 0.9.0, single-rank tests.
- Stewart/Anand viscoelasticity examples: DOLFINx 0.8.0.

Do not force all projects into one Python environment. Run a candidate's own reference verification first under an independent pinned image, and port only if the expected benefit outweighs compatibility work. Separate solver images must still implement the common application result/provenance contract.

### 21.6 Licensing architecture

Before embedding code, record each dependency's full SPDX/license terms and obligations. MIT components are generally easier to adapt with notices; GPL-3.0 VOLCO and AGPL-3.0 filaSim impose stronger conditions; other projects may have documentation/content licenses rather than conventional software terms. Runtime/process isolation **does not automatically settle** copyright derivative-work questions; get competent advice when distributing a combined product. Private scientific experiments and reading algorithms are not the same as redistributing copied source.

### 21.7 Performance strategy

1. Maintain direct-solver reference on small models.
2. Expose vetted PETSc solver profiles and log all actual settings.
3. Benchmark iterative linear elasticity before adding massive voxel models.
4. Tune nonlinear state updates and output frequency separately from matrix solve.
5. Introduce GPU only after establishing and profiling a consistent PETSc CUDA build.
6. Never silently trade accuracy/convergence for speed.

---

## 22. Detailed development roadmap and exit gates

The long-term software roadmap and the school submission have different acceptance criteria. The teacher-issued sheet confirms the individual Netprøver deadline of **Sunday 13 December 2026 at 14:30 Copenhagen time**, with extra time granted. The official work includes your own FDM orientation experiment and relevant calculations with a moulded-specimen comparison. The queue and advanced predictions are software development work. Progress on capturing usable experimental evidence can run in parallel with the simulation roadmap. Official assignment (private project reference; retained in personal archive)

### Phase 0 — Preserve a known-good reference

- Pin the source revision, Python/Rust/container dependency versions.
- Run all current isotropic tests and reproduce the October 2026 verification gate.
- Archive a reference run's mesh, fields, residuals, provenance, source commit and plotting script.
- Fix README/roadmap wording where it contradicts merged verification results.

**Exit gate:** one-click reproducible D638 isotropic model; numerical checks pass from a clean checkout.

### Phase 1 — Durable queue and hardware policy

- Persist immutable request payload before acknowledgment.
- Introduce SQLite transactional scheduler and idempotent submissions.
- Make queued jobs survive runner restart.
- Disk-backed stage workspace and safe artifact streaming.
- Explicit heavy-resource classes and per-job wall-time limits.
- Checkpoint/restart state contracts for future incremental solvers.
- Cancellation, retries, statuses and logs in UI.
- Benchmark on the actual i5/32GB system.

**Exit gate:** kill/restart a runner, safely recover submitted queue, complete multiple simulations, and show accurate terminal states. A compatible long-run checkpoint passes restart equivalence.

### Phase 2 — Orthotropic material and bending

- Create engineering-constant schema and positive-definite tests.
- Implement tensor transformations and per-element local axes.
- Validate against analytical uniform-direction coupons and independent CalculiX.
- Implement three-point bending with P2 mesh and physically justified roller/load patches.
- Separate gauge strain from machine extension.
- Add simple maximum-stress failure indices with measured directional allowables.

**Exit gate:** predict at least one withheld flexural response within reported experimental uncertainty, with independent solver/mesh verification.

### Phase 3 — First true fracture model, preferably CZM

- Reproduce a source-code two-block opening example in its original environment.
- Implement and test a standalone bilinear traction–separation interface.
- Support incremental imposed displacement and force–extension output.
- Check area-under-traction curve and energy balance.
- Fit interface strengths and fracture energy from suitable test measurements.
- Predict a held-out interlayer failure path/peak load.

**Exit gate:** meaningful and reproducible post-peak interface separation, with no unexplained mesh-dependent load spike and at least one physical comparison.

### Phase 4 — Time-dependent polymer behavior

- Implement SLS analytical creep/relaxation benchmark.
- Port/adapt compatible state updates from fenics-constitutive or independent law.
- Fit generalized Maxwell/Burgers alternatives using multiple load holds.
- Add temperature history only once sensor data exist.
- Check time-step convergence and checkpoint correctness.

**Exit gate:** held-out physical creep/recovery history predicted with honest error bounds; no claim of rupture unless a separate damage law is validated.

### Phase 5 — Phase-field and unknown cracks

- Run PhaseFieldX's supported 0.11 example in an isolated stage.
- Reproduce analytical/research benchmark and convergence monitors.
- Create small 2D notched-PLA calibration and held-out examples.
- Compare AT2/alternative formulation and length-scale sensitivity.
- If needed, investigate cohesive strength-surface formulations from Hageman/Heinzmann.
- Only then add orthotropic toughness and selected 3D meshes.

**Exit gate:** a mesh/length-scale sensitivity report and accurate enough withheld load/crack evolution to justify compute cost over CZM/simple criteria.

### Phase 6 — G-code and local microstructure contribution

- Normalize and register actual slicer toolpaths to specimen CAD.
- Compute local deposition volume and orientation field with transparent averaging scale.
- Integrate VOLCO geometry in isolated container with mass/void tests.
- Homogenize selected representative voxels using fedoo/fibergen or equivalent.
- Compare uniform `C`, local G-code `C(x)`, explicit small RVE and filaSim elastic predictions against the same specimens.

**Exit gate:** evidence for or against improved held-out accuracy, with computation-time and uncertainty comparison. Accept a negative result.

### Phase 7 — Extended fatigue and coupled multiphysics

- Measure cyclic fatigue and crack-growth data.
- Test Paris/hybrid fatigue models before phase-field every-cycle simulation.
- Explore creep damage and viscoelastic-cohesive coupling only with identifiable parameter sets.
- Model heating/temperature profiles only after real chamber measurements.
- Consider MOOSE only if a documented blocking feature or validation advantage exists.

### Realistic immediate SOP scope

The first milestone is usable experimental evidence. Set up the specimen registry and calibration/measurement records described in §14.6, and use a supervised machine with an appropriate force and displacement measurement method when available. The existing import and analytical tension calculations can support the required orientation study before the dedicated recorder is complete. Choose one test mode that fits the brief and produces comparable replicates. Use suitably documented injection-moulded measurements and make remaining material, geometry and protocol differences explicit. An isotropic FEM example can illustrate elastic stress or geometry effects. Orthotropic, cohesive and creep benchmarks remain part of the wider research roadmap. Official assignment review (private project reference; retained in personal archive)

---

## 23. Risk register, contradictions and corrections

The conversation included several estimates and source inconsistencies that must remain visible rather than being silently normalized.

| Risk / previous uncertainty | Evidence or explanation | Proposed mitigation |
|---|---|---|
| Treating DOLFINx, current app, VOLCO and filaSim as identical categories | Framework vs app vs geometry generator vs specialized solver [D01], [P01], [V01], [F01] | Compare their **roles** separately, and only benchmark common physics directly |
| '40% complete' | Earlier conversational subjective estimate; not weighted project metric | Track deliverables and verification/validation gates instead |
| FEM verification red versus passing | README wording older than PR #10/roadmap status | Re-run exact main-branch CI and label measured version |
| Assuming current production solver uses the whole PC | Registry restricts to 2 CPUs, 4 GiB, 600 s [P06] | Introduce per-stage resource profiles and re-run provenance tests |
| Assuming GPU helps automatically | Current CPU PETSc/MUMPS stage; PETSc CUDA must be configured [P05], [H03] | Separate GPU benchmark with verified build |
| Assuming all jobs survive restarts | Only status persistence; `fail_interrupted` marks queued/running failed [P08] | Persist complete request, recover scheduler and checkpoints |
| Treating 32 GB RAM as 32 GB for MUMPS factors | Host, WSL, Docker, GUI and solver overhead | Measure peak RSS and protect OS headroom |
| Treating a 5-hour budget as performance promise | No local benchmarks | Job-specific deadline and safe timeout/partial results |
| Assuming equivalent 'anisotropy' everywhere | filaSim cubic infill uses build-axis TI; roadmap's initial raster-axis assumption differs | Specify local constitutive symmetry and frame explicitly |
| Confusing tension/compression split with material anisotropy | Phase-field use of 'anisotropic' can refer to energy split [C04] | Independently implement/check orthotropic `C` and `Gc` |
| Assuming PhaseFieldX requires 0.9 | README mentioned older version, current `environment.yml` pins 0.11 | Pin tested commit/dependencies; trust executable config over stale README |
| Assuming fenics-constitutive installs into DOLFINx 0.11 unchanged | `environment.yml` uses `>=0.9,<0.10` | Isolated container verification and controlled port |
| Treating Hageman 2026 model as plug-and-play | Research snapshot with env 0.10 | Use as research benchmark, not instant production dependency |
| Treating generic concrete/nuclear constitutive parameters as PLA values | 3dcp-fea and Z3ST built for other materials | Reuse algorithms only after PLA-specific calibration |
| Extrapolating VOLCO geometry to bond strength | Geometry does not determine polymer welding strength | Model interface laws and calibrate separately |
| VOLCO connectivity concern | 26-neighbor voxel components and shared corner nodes [V03] | Benchmark corner/edge-only contacts; define physical connection rules |
| Double-counting voids | Explicit void geometry plus porous effective modulus would penalize twice | Choose explicit or homogenized representation per feature |
| Trusting peak element stress at a notch | Mesh singularity and recovery bias; filaSim documents examples [F08], [F09] | Mesh/regularization convergence and physical process-zone interpretation |
| Treating Tsai–Wu/Hill48 first criterion crossing as complete break | Onset/yield ≠ progressive fracture | Separate metrics: initiation, peak load, final separation |
| Assuming classical Maxwell predicts creep rupture | Viscoelastic deformation has no damage mechanism by default | Calibrated damage/time-to-failure law as separate gate |
| Directly transferring phase-field `Gc` from other PLA brands | Process and orientation dependence | Own specimens, uncertainty, calibration splits |
| Treating filaSim speed benchmark as comparison with DOLFINx fracture | Different physics/elements/hardware/solver settings | Matched linear elastic benchmark and equal-error comparison |
| Claiming source license compatibility automatically | GPL/AGPL/CC-BY-SA / unlicensed snapshots | Dependency-by-dependency license review |
| SOP schedule | Official sheet gives 13 December 2026 at 14:30 with extra time | Prioritize traceable physical measurements and the required process comparison |
| Source completeness | Some bibliography entries are literature pointers, not full-text reviews | Verify detailed claims against full methods/results before formal SOP citation |

### 23.1 Important scientific corrections

**More detail is not automatically more accuracy.** Explicit bead modeling depends on a correct bead shape, interface law and support conditions. An oversimplified homogenized continuum can outperform a detailed but wrongly bonded mesh.

**Physical calibration is not validation.** Reproducing the specimens that supplied the parameters is a consistency check. Hold-out specimens, print conditions or loading cases are required to assess prediction.

**Accuracy is a vector, not one number.** A model may predict stiffness well and breaking force poorly, or peak load well but fracture location incorrectly. Define all relevant outputs.

**Creep, fatigue and crack propagation are separate physical mechanisms.** A package that implements one should not be advertised as implementing all three.

**The GPU is neither useless nor a free speedup.** Suitable PETSc/CUDA routines can benefit but data movement, preconditioners and solver availability determine whether your model runs faster.

### 23.2 Evidence-quality categories used in this dossier

- **Direct source-code fact:** a named function, dependency pin, condition or hard-coded value observed in a current GitHub file; best for describing *what the code says*.
- **Documented developer benchmark:** generated by project authors on their hardware; can be repeated but is not independent measurement.
- **Published experimental result:** paper/article; still may be specific to material, method and parameters.
- **Engineering inference:** a conclusion reasoned from architecture and numerical methods, such as probable memory limits; not a measurement.
- **Recommendation/proposal:** future architecture or experimental method; not implemented or validated.
- **Unresolved:** needs source retrieval, local execution or physical measurement.

---

## 24. Decisions, unknowns and evidence still needed

### 24.1 Decisions firmly supported by the conversation

1. Retain the current StyrkeAnalyse-FDM project as the GUI/research host.
2. Retain DOLFINx/PETSc as the central continuum mechanics system.
3. Keep the existing isotropic solver as a long-term baseline even after adding advanced models.
4. Add orthotropic elasticity before investing heavily in progressive fracture.
5. Prefer a calibrated interlayer CZM as the first progressive failure model.
6. Develop creep/viscoelasticity as a separate validated stage.
7. Investigate PhaseFieldX for crack paths not predetermined by layer interfaces.
8. Treat VOLCO as geometry/RVE input and filaSim as elastic modeling/verification reference.
9. Design for one powerful unattended workstation, up to ~5 h per simulation and a queue lasting several days.
10. Make the queue durable and checkpoint-aware before depending on it for long research jobs.
11. Preserve a clear calibration-versus-validation split, numerical convergence and full provenance.

### 24.2 Key unresolved scientific questions

- Which exact PLA formulation, brand/color/batch and print settings will be studied first?
- What is the strain-rate dependence of the print under chosen test speeds?
- Is a five-constant TI approximation valid or must the model use full orthotropy?
- What is the dominant failure mode for each printed orientation (road rupture, layer debonding, mixed)?
- Is a real fracture interface known well enough to favor CZM over phase-field?
- Which measured test can isolate Mode-I/Mode-II interface strength and toughness?
- How much creep arises in planned working temperature/stress ranges, and how much is recoverable?
- What is the smallest meaningful RVE and average length scale for a given infill pattern?
- How accurately does VOLCO reconstruct the actual as-printed voids/road shape in these specimens?
- How much accuracy is lost or gained by mapping G-code fields versus explicitly meshing beads?
- Is force at first damage or peak load the best dependent variable for the SOP question?
- What level of experimental variability dominates any small predicted improvement?

### 24.3 Key unresolved computing questions

- The exact i5 model, core count, thermal/power behavior and SSD free capacity.
- The active WSL2/Docker runtime mode and effective memory ceiling.
- Actual RAM usage of DOLFINx/MUMPS on Type I/IV/V specimens at increasing P1/P2 resolution.
- Whether PETSc GAMG/hypre profiles improve memory/time on the actual elastic matrices.
- Which candidate code versions build and pass tests under exact pinned dependencies.
- Whether existing job runner can adopt living containers after controller restart; likely requires deliberate redesign.
- Whether checkpoint files are small enough to save frequently for nonlinear 3D runs.
- What results can actually finish inside five hours for selected fracture meshes.

### 24.4 Research evidence still missing

- Local direct performance benchmarks for any candidate solver.
- Direct physical validation of the current production FEM stage against printed PLA.
- Actual creep and interface fracture calibration datasets from the planned rig.
- Source-code integrated orthotropic/CZM/creep/phase-field stages.
- Independent confirmation that the proposed GUI can execute a multi-day queue safely unattended.
- Full original paper review for every quantitative claim needed in a formal SOP.

---

## 25. Reproducible benchmarks and concrete tests

### 25.1 Baseline elasticity convergence

Construct a straight homogeneous prismatic bar with known `E,nu`; apply a uniform axial load under boundary conditions designed to reproduce the analytical solution. Refine `h` and P1/P2 order. Check displacement, average `sigma=F/A`, reaction and energy. Compare with CalculiX on an identical mesh/BC/material definition. Record solver residual, wall time and peak RAM.

### 25.2 Orthotropic tensor checks

1. Create a positive-definite TI/orthotropic material.
2. Test reciprocal symmetry of compliance.
3. Rotate material axes 90° and check predicted uniaxial modulus exchanges directions as expected.
4. Apply an arbitrary rotation and verify scalar elastic energy invariance.
5. Patch-test a uniform strain field.
6. Compare with independent CalculiX `*ELASTIC, TYPE=ENGINEERING CONSTANTS` under matching local orientation.
7. Deliberately submit a nonphysical tensor and verify the GUI rejects it rather than running for hours.

### 25.3 Three-point bending

- Begin with Euler–Bernoulli beam reference where slender-beam assumptions apply.
- Use Timoshenko correction for shear when appropriate.
- Use P2 tetrahedra and refine through thickness.
- Compare prescribed point/patch load and physically realistic roller/support contact; note differences.
- Reproduce linear stiffness, then replace material with calibrated orthotropy.
- Predict a withheld 0/90/45° printed bar response.

### 25.4 Cohesive interface unit tests

- Single interface under uniform opening; verify traction and peak strength.
- Numerically integrate the full cohesive law and recover specified fracture energy.
- Introduce opening+sliding mixed-mode loading and verify selected energy law.
- Check reversible elastic unloading before damage, irreversible behavior after damage.
- Check no unphysical penetration/compression opening under chosen contact formulation.
- Refine interface mesh and load increments; compare peak load and dissipated energy.
- Test checkpoint at a converged partially damaged state; resume and compare to uninterrupted run.

### 25.5 Viscoelasticity tests

- Apply step strain and reproduce Standard Linear Solid stress relaxation.
- Apply step stress and reproduce creep compliance response.
- Apply hold-unload-recovery and compare with analytical solution.
- Check internal variable update after restart and when time-step is halved.
- Fit one specimen's relaxation times and predict a second loading history without refitting.
- Confirm units seconds versus hours explicitly.

### 25.6 Phase-field fracture tests

- 1D analytic bar/crack nucleation benchmark, then 2D notched plate.
- Compare mesh size relative to `ell` and plot peak load versus `h/ell`.
- Enforce and test damage irreversibility (`d_{n+1} >= d_n` under applicable convention).
- Check reaction/work and fracture-energy balance.
- Compare staggered residual and convergence criteria after restart.
- Test the effect of using actual orthotropic tensor versus isotropic elasticity without changing the notch geometry.
- Reject unreasonably small `ell` with insufficient elements.

### 25.7 VOLCO/RVE tests

- Simple straight single road, then two crossing roads; compare commanded and voxelized material volume.
- Vary grid spacing 0.2/0.1/0.05 mm only on small cells; measure volume error and computational cost.
- Test two voxels touching by a **corner only** and **edge only**. Check physical connectedness policy and whether native HEX8 FE transmits unintended stiffness.
- Check an RVE of known isotropic solid returns the expected 6×6 stiffness tensor.
- Check a voided periodic cell against a high-resolution benchmark and vary averaging domain/periodicity.
- Compare `C_eff` after voxel refinement; do not copy a single-grid result as exact.
- On physical specimens, compare imaged road width/void fraction with VOLCO predictions where optical characterization is available.

### 25.8 filaSim comparison tests

- Match a homogeneous prismatic bar for `u`, energy and stress with DOLFINx.
- Match print-skin fractions and simple sandwich-beam analytical stiffness.
- Repeat a smooth curved geometry with orientation/grids shifted to measure voxel phase bias.
- Compare cost to achieve the **same output error**, not the same element count.
- Keep filaSim calibration parameters/source separate from measured PLA parameters.

### 25.9 Scheduler reliability tests

A complete unattended-queue test batch should include:

```text
01 Small isotropic FEM                    -> success
02 Orthotropic reference                  -> success
03 Creep known analytical curve          -> success
04 Deliberately invalid material tensor  -> rejected before running
05 Long-running stage                    -> checkpoint after converged increment
06 Controller restart                    -> recovery of pending jobs
07 Container interruption                -> resume if compatible checkpoint
08 Disk-low-watermark case               -> safe admission failure
09 Explicit cancellation                 -> cancelled, not failed/succeeded
10 Provenance replay                     -> identical input and version hashes
```

A successful scheduler test is not only 'the first job finished'. It must handle adverse conditions **without data loss, duplicate execution or false scientific status**.

---

## 26. Source register: primary repositories, files and papers

This register uses stable URLs, not ephemeral chat search reference IDs. The content above cites bracketed identifiers such as `[P05]`. Source classification: **Primary code** = inspected source file; **Project docs** = maintainer documentation; **Research article** = journal/publisher/PMC page; **Official docs** = software/platform developer documentation. External links can change after the date of this dossier. A reader should pin exact commits/DOIs when producing the final SOP.

### 26.1 User project and implementation (`P`)

- **[P01]** *StyrkeAnalyse-FDM* — main repository and README. Primary project documentation. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM>
- **[P02]** *Roadmap to the first accurate simulation results*. Project methodology and planned M0–M7 stages. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/docs/roadmap-first-accurate-results.md>
- **[P03]** *Reference implementations: what to build on, and what it costs*. Earlier project dependency survey and architectural recommendations. Some effort estimates are planning judgments, not verified schedule commitments. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/docs/reference-implementations.md>
- **[P04]** *Execution environments: scientific stages over dependency universes*. Runner architecture, provenance, isolation, TODOs. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/docs/execution-environments.md>
- **[P05]** `src/fdm_strength/isotropic_fem_stage.py`. Primary code: Gmsh, DOLFINx, PETSc MUMPS, boundary conditions, fields, metrics. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/isotropic_fem_stage.py>
- **[P06]** `src/fdm_strength/stage_registry.py`. Primary code: 600 s, 2 CPU, 4 GiB, one MPI rank and output policies. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/stage_registry.py>
- **[P07]** `src/fdm_strength/runner_service.py`. Primary code: thread executor, Docker lifecycle, work tmpfs, timeout and artifacts. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/runner_service.py>
- **[P08]** `src/fdm_strength/run_jobs.py`. Primary code: persistent status, `fail_interrupted` startup behavior. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/run_jobs.py>
- **[P09]** `src/fdm_strength/toolpath.py`. Primary code: bounded G-code parser, hashes, direction and raster angles. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/toolpath.py>
- **[P10]** October 2026 isotropic FEM verification PR #10. Merge discussion and changed verification/test files. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/pull/10>
- **[P11]** `src/fdm_strength/isotropic_fem_verification.py`. Solver-generated numerical evidence, mesh fixtures and CalculiX input generation; see [P13] for gate assessment. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/isotropic_fem_verification.py>
- **[P12]** `compose.yaml`. Container configurations and restart policies. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/compose.yaml>

- **[P13]** `src/fdm_strength/verification.py`. Numerical gate tolerances, metric blockers and evidence assessment. <https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/verification.py>

### 26.2 DOLFINx, PETSc and official compute docs (`D`, `H`)

- **[D01]** DOLFINx Python documentation. Official reference. <https://docs.fenicsproject.org/dolfinx/main/python/>
- **[D02]** FEniCS/dolfinx source repository. <https://github.com/FEniCS/dolfinx>
- **[D03]** PETSc manual, getting started. <https://petsc.org/main/manual/getting_started/>
- **[H01]** Microsoft — advanced WSL settings and conventional `.wslconfig` memory defaults. <https://learn.microsoft.com/en-us/windows/wsl/wsl-config>
- **[H02]** Microsoft — WSL container-specific settings, where resource behavior can differ. <https://learn.microsoft.com/en-us/windows/wsl/wsl-container-settings>
- **[H03]** PETSc — GPU support roadmap and available CUDA/HIP matrix/vector types. <https://petsc.org/main/overview/gpu_roadmap/>

### 26.3 VOLCO (`V`)

- **[V01]** FullControlXYZ/VOLCO README and configurations. <https://github.com/FullControlXYZ/volco>
- **[V02]** Native FEA `solver.py`, SciPy sparse stiffness and direct solve. <https://github.com/FullControlXYZ/volco/blob/main/app/postprocessing/fea/solver.py>
- **[V03]** Native FEA `mesh.py`, occupied-voxel HEX8 and 26-neighbor `check_continuity`. <https://github.com/FullControlXYZ/volco/blob/main/app/postprocessing/fea/mesh.py>
- **[V04]** Periodic FEA boundary conditions. <https://github.com/FullControlXYZ/volco/blob/main/app/postprocessing/fea/periodic.py>

### 26.4 filaSim (`F`)

- **[F01]** CNC Kitchen filaSim source and README. <https://github.com/CNCKitchen/smartInfillGenerator>
- **[F02]** Matrix-free/multigrid source. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/crates/filasim-core/src/mg.rs>
- **[F03]** June 2026 developer performance/verification results, including 1.05m cells / 3.26m DOF / 0.88 s native. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/PHASE1_RESULTS.md>
- **[F04]** Effective per-cell stiffness/skin/infill factors. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/crates/filasim-core/src/eps.rs>
- **[F05]** Calibrated transversely isotropic cubic-infill ratios and physical admissibility. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/crates/filasim-core/src/ti.rs>
- **[F06]** Material/interlayer safety criteria. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/crates/filasim-core/src/strength.rs>
- **[F07]** Connectivity and rigid-body constraint tests. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/crates/filasim-core/src/check.rs>
- **[F08]** Verification and Validation Manual. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/docs/verification-manual.md>
- **[F09]** Cut-cell integration experiments and measured limitations. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/crates/filasim-core/src/cutcell.rs>
- **[F10]** Design decisions, including as-sliced G-code and modeling details. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/DESIGN.md>
- **[F11]** License and commercial exception discussion (AGPL-3.0-only and material-data exclusions). <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/COMMERCIAL.md>
- **[F12]** Theory Manual: mesh, solver and printed-material theory. <https://github.com/CNCKitchen/smartInfillGenerator/blob/master/docs/theory-manual.md>

### 26.5 Advanced GitHub projects (`C`)

- **[C01]** BAMresearch/fenics-constitutive; `README.md`, `environment.yml`, `pyproject.toml` directly inspected. <https://github.com/BAMresearch/fenics-constitutive>
- **[C02]** bleyerj/dolfinx_materials; constitutive framework and JAX/MFront route, prior reference survey [P03]. <https://github.com/bleyerj/dolfinx_materials>
- **[C03]** comet-fenicsx. General numerical tours: <https://github.com/bleyerj/comet-fenicsx> ; example interface-only CZM <https://bleyerj.github.io/comet-fenicsx/tours/interfaces/czm_interface_only/czm_interface_only.html> ; viscoelastic JAX tour <https://bleyerj.github.io/comet-fenicsx/tours/nonlinear_problems/linear_viscoelasticity_jax/linear_viscoelasticity_jax.html>
- **[C04]** CastillonMiguel/phasefieldx; README.rst, `environment.yml`, current fracture solver, CI and monitoring source inspected. <https://github.com/CastillonMiguel/phasefieldx> ; <https://github.com/CastillonMiguel/phasefieldx/blob/main/environment.yml>
- **[C05]** T-Hageman/Cohesive-PhaseField-FenicsX, research code and env. <https://github.com/T-Hageman/Cohesive-PhaseField-FenicsX>
- **[C06]** giozu/z3st; README, creep source and numerical patterns directly inspected. <https://github.com/giozu/z3st> ; <https://github.com/giozu/z3st/blob/main/z3st/models/creep_model.py>
- **[C07]** Kamhawi/3dcp-fea; README and time-step source inspected, checkpoint/restart described. <https://github.com/Kamhawi/3dcp-fea> ; <https://github.com/Kamhawi/3dcp-fea/blob/main/solver/time_stepper.py>
- **[C08]** jonas-heinzmann/phase_field_cohesive_fracture. <https://github.com/jonas-heinzmann/phase_field_cohesive_fracture>
- **[C09]** idaholab/moose. <https://github.com/idaholab/moose> ; <https://mooseframework.inl.gov>
- **[C10]** CastillonMiguel/A-Phase-Field-Approach-to-Fatigue-Analysis-Bridging-Theory-and-Simulation. <https://github.com/CastillonMiguel/A-Phase-Field-Approach-to-Fatigue-Analysis-Bridging-Theory-and-Simulation>
- **[C11]** ericstewart36/finite_viscoelasticity, FEniCSx v0.8 examples. <https://github.com/ericstewart36/finite_viscoelasticity>
- **[C12]** AmirTahouni/HomiCSx, periodic homogenization + generalized-Maxwell example. <https://github.com/AmirTahouni/HomiCSx>
- **[C13]** bin-mech/anisotropic_phase-field_fracture, legacy FEniCS. <https://github.com/bin-mech/anisotropic_phase-field_fracture>
- **[C14]** Manishkumar923/GPFniCS, legacy FEniCS. <https://github.com/Manishkumar923/GPFniCS>
- **[C15]** MCM-QMUL/PhaseFieldComp, research method and proprietary-solver ecosystem. <https://github.com/MCM-QMUL/PhaseFieldComp>
- **[C16]** FullControl toolpath generation. <https://github.com/FullControlXYZ/fullcontrol>
- **[C17]** fedoo periodic/FE homogenization. <https://github.com/3MAH/fedoo>
- **[C18]** fibergen FFT-based voxel homogenization. <https://github.com/fospald/fibergen>
- **[C19]** ciclope-microFE voxel-to-CalculiX. <https://github.com/ciclope-microFE/ciclope>
- **[C20]** lamipy laminate/failure references. <https://github.com/joaopbernhardt/lamipy>
- **[C21]** composipy laminate/buckling. <https://github.com/rafaelpsilva07/composipy>
- **[C22]** pyxel digital image correlation and FE identification. <https://github.com/jcpassieux/pyxel>
- **[C23]** muDIC. <https://github.com/PolymerGuy/muDIC>
- **[C24]** Strecs3D CalculiX orthotropic reference. <https://github.com/tomohiron907/Strecs3D>
- **[C25]** STORMFEA independent FFF-style modeling reference. <https://github.com/micahtstoll-ai/STORMFEA>
- **[C26]** StructuralSimulationOfPrintedParts, concept for slicer-derived mesh construction. <https://github.com/yvanblanchard/StructuralSimulationOfPrintedParts>

### 26.6 Published FFF-PLA and computational studies (`L`)

- **[L01]** *Orthotropic mechanical properties of PLA materials fabricated by fused deposition modeling* (2024). Research article on orthotropic elastic response and Hill48 yield; DOI `10.1016/j.tws.2024.111800`. <https://doi.org/10.1016/j.tws.2024.111800>
- **[L02]** *Numerical and experimental investigation on creep response of 3D printed Polylactic acid (PLA) samples. Part I: The effect of building direction and unidirectional raster orientation* (2023). Zener/Burgers/modified Burgers. <https://pubmed.ncbi.nlm.nih.gov/37467555/>
- **[L03]** *Enhancing the creep resistance of 3D-printed polylactic acid at varied operating temperatures by heat treatment: An experimental and numerical analysis* (2025). <https://www.sciencedirect.com/science/article/pii/S0997753825002475>
- **[L04]** VOLCO original and VOLCO-X research papers are linked by the VOLCO maintainers. VOLCO-X source page: <https://www.sciencedirect.com/science/article/abs/pii/S2214860421000658> ; original VOLCO source: <https://www.sciencedirect.com/science/article/pii/S2214860417304852>
- **[L05]** *In-situ full-field measurements for 3D printed polymers during mode I interface failure* (2022). Microstereoscopic DIC of interlayer and interfilament fracture. <https://www.sciencedirect.com/science/article/pii/S0013794422002260> ; institutional record <https://publications.polymtl.ca/51488/>
- **[L06]** *A finite element approach for modelling the fracture behaviour of unidirectional FFF-printed parts* (2025); strand octagon and element deletion/erosion. <https://pmc.ncbi.nlm.nih.gov/articles/PMC12287248/> ; DOI <https://doi.org/10.1007/s40964-025-01021-8>
- **[L07]** *Evaluating the role of printing orientation and infill strategy on 3D-printed PLA failure mechanisms* (2025). <https://www.sciencedirect.com/science/article/pii/S1350630725012282>
- **[L08]** *Effects of Printing Patterns on Fracture Behavior in 3D-Printed Polymer Structures* (published online 2026-10-03). <https://www.sciencedirect.com/science/article/abs/pii/S0263823126012723>
- **[L09]** Hybrid fatigue research project and its references. Primary source at [C10]; the publication/DOI must be checked in the repository citation file before formal reference submission. <https://github.com/CastillonMiguel/A-Phase-Field-Approach-to-Fatigue-Analysis-Bridging-Theory-and-Simulation>
- **[L10]** *Predicting the long-term viscoelastic response by short-term tests in polymers* (2025). Fractional Maxwell and time–temperature superposition, selected printed-PLA tests. <https://link.springer.com/article/10.1007/s42452-025-07468-2>
- **[L11]** *Fatigue Life Assessment of Notched PLA Manufactured Using FDM 3D-Printing Technique* (2025). <https://pmc.ncbi.nlm.nih.gov/articles/PMC12787623/>
- **[L12]** *Assessment of mixed-mode I/II fracture behavior of blunt V-notched 3D-printed PLA specimens: A strategy of material simplification using VIMC and EMC* (2025). <https://www.sciencedirect.com/science/article/abs/pii/S0997753825002815>
- **[L13]** T. Hageman, *Cohesive phase-field fracture with an explicit strength surface: an eigenstrain-based return-mapping formulation*, *Engineering Fracture Mechanics* 343 (2026) 112292. DOI <https://doi.org/10.1016/j.engfracmech.2026.112292>
- **[L14]** F. Vicentini, J. Heinzmann, P. Carrara and L. De Lorenzis, *Variational phase-field modeling of cohesive fracture with flexibly tunable strength surface*, *Journal of the Mechanics and Physics of Solids* (2025). DOI <https://doi.org/10.1016/j.jmps.2025.106424>
- **[L15]** *Experimental determination of mechanical properties of 3D printed PLA. Methodology for testing orthotropic materials* (2025). Complete stiffness identification and test-method sensitivity. <https://www.sciencedirect.com/science/article/pii/S0142941825001746>
- **[L16]** *Identification, uncertainty quantification and validation of orthotropic material properties for additively manufactured polymers* (2024). Relevant calibration/UQ workflow. <https://doi.org/10.1016/j.mechmat.2024.105100>
- **[L17]** *Influence of the deposition pattern on the interlayer fracture toughness of FDM components* (2023). <https://link.springer.com/article/10.1007/s00170-023-12223-1>
- **[L18]** *Commonalities and unique characteristics of mixed-mode fracture in various additively manufactured polymers* (2025). <https://www.sciencedirect.com/science/article/abs/pii/S0013794425001213>
- **[L19]** *3D-Printed PLA Mechanical and Viscoelastic Behavior Dependence on the Nozzle Temperature and Printing Orientation* (2025). <https://www.mdpi.com/2073-4360/17/7/913>
- **[L20]** *Effect of Printing Orientation on the Mechanical and Geometrical Properties of FDM-Printed Specimens Manufactured from PLA* (November 2026). Helpful warning about crosshead-displacement-based **apparent** modulus. <https://www.mdpi.com/2673-4591/157/1/45>

**Source-scope notice:** Some supporting GitHub repositories [C13]–[C26] and reference-list entries are known from previous project source surveys and have not each been exhaustively audited again for this document. The principal code paths and constraints of [P], [V], [F], [C01], [C04]–[C07], [C11] and [C12] were directly inspected in the conversation. Consult exact current license/commit information before copying code or citing a candidate as operationally mature.

---

## 27. Appendices: equations, glossary and implementation checklist

### Appendix A — quick formulas and units

| Quantity | Expression/definition | Caveat |
|---|---|---|
| Tensile nominal stress | `sigma = F / A` | Use actual specimen cross-section |
| Tensile nominal strain | `epsilon = DeltaL / L0` | Gauge extension, not blindly crosshead extension |
| Simple beam bend deflection | `delta = F L^3/(48 E I)` | Ideal 3-point beam, Euler–Bernoulli assumptions |
| Square/rectangular second moment | `I = b h^3/12` | Correct bending axis |
| Elastic energy | `U = 0.5 * integral(epsilon:C:epsilon)` | Assumes linear elasticity |
| LEFM plane stress | `G = K_I^2/E` | Isotropic mode-I small-scale yielding |
| LEFM plane strain | `G = K_I^2(1-nu^2)/E` | Same assumptions |
| Bilinear cohesive fracture work | `Gc = integral T(delta) d(delta)` | Actual envelope and mode matter |
| Generalized Maxwell relaxation | `E(t)=E_inf+sum(E_i exp(-t/tau_i))` | Relaxation, not direct creep compliance |
| Paris fatigue | `da/dN=C(DeltaK)^m` | Crack growth only, needs data |
| 3D elasticity displacement DOF | about `3*N_active_nodes` | Other coupled fields add DOFs |
| Stress conversion | `1 MPa = 1 N/mm^2` | In SI `1 MPa = 10^6 Pa` |
| Fracture energy conversion | `1 N/mm = 1000 J/m^2` | Consistent mechanical dimensions |

### Appendix B — representative multi-model selection flow

```mermaid
flowchart TD
  Q[What physical effect are you trying to predict?] --> S{Primary quantity}
  S -->|Initial stiffness| O[Orthotropic elasticity]
  S -->|First yielding| H[Hill48 / calibrated failure screen]
  S -->|Known layer separation| C[CZM]
  S -->|Unknown crack path| P[Phase-field fracture]
  S -->|Creep or relaxation| V[Viscoelasticity / Burgers]
  S -->|Repeated cycles| F[Fatigue crack-growth law]
  O --> G{Does local G-code variation matter?}
  G -->|Maybe| R[Spatial properties and VOLCO RVE]
  G -->|No or not shown| B[Use uniform calibrated continuum]
  C --> X[Validate on held-out physical tests]
  P --> X
  V --> X
  F --> X
  H --> X
  R --> X
  B --> X
```

### Appendix C — estimated relative computational cost

This qualitative ordering is for similar reasonable geometries and resolutions, **not fixed runtimes**:

```text
analytical statics / CLT
   < small linear isotropic FEM
   ≈ orthotropic linear FEM at same mesh
   < incremental viscoelastic / plastic FEM
   ≈ selective interface CZM (depends on number of interfaces)
   < many-step nonlinear phase-field fracture
   << fully resolved 3D bead/interface fracture at fine resolution
```

Exceptions exist: a small phase-field 2D problem can run faster than a huge linear 3D FEM model. PETSc solver choice, number of increments and convergence condition matter.

### Appendix D — extended software research question and hypotheses

**Research question:** To what extent do orthotropic material behavior and G-code-informed deposited structure improve the prediction of stiffness and fracture of FFF-printed PLA specimens compared with isotropic and homogenized models?

**Null hypothesis:** At the chosen print conditions, calibration and specimen types, adding local G-code/voxel structure does not significantly improve held-out predictions relative to a calibrated uniform orthotropic continuum, after accounting for experimental scatter and numerical error.

**Alternative hypothesis:** For selected nonuniform toolpaths, interfaces or stress concentrations, G-code-informed material variation and/or an interface-fracture model improves held-out stiffness, breaking force, energy or failure-location predictions sufficiently to justify its added complexity.

A separate research subquestion concerns time and temperature dependence: which viscoelastic model best predicts load/hold/recovery creep histories under the selected printed-PLA conditions?

### Appendix E — compact implementation checklist

- [ ] Verify current isotropic production stage on clean repository commit.
- [ ] Save full source/image/mesh/BC/material provenance for baseline.
- [ ] Implement recorder fixture replay and an immutable calibration-linked run bundle.
- [ ] Check sign-aware peak extraction, loading-window modulus handling, and preservation of raw samples through import.
- [ ] Record original reference and specimen measurements, with a separate status for synthetic fixtures.
- [ ] Implement durable queue with request persistence, leases and restart recovery.
- [ ] Replace RAM tmpfs for heavy solver workspace with durable disk-backed storage.
- [ ] Add checkpoint formats and solver-specific restart integrity tests.
- [ ] Record real CPU/RAM/disk metrics on the user's actual system.
- [ ] Add P2 3-point bending geometry and verify against beam formula.
- [ ] Add orthotropic compliance/stiffness schema with positive-definite checks.
- [ ] Add local frame rotations and CalculiX cross-check.
- [ ] Calibrate elastic data from measured orientations.
- [ ] Implement maximum-stress and selected directional failure index.
- [ ] Hold back validation specimens before fitting advanced models.
- [ ] Prototype and test bilinear CZM with interface fracture calibration.
- [ ] Add Standard Linear Solid creep and compare Burgers/generalized alternatives.
- [ ] Integrate a PhaseFieldX benchmark in a pinned stage with all dependencies verified.
- [ ] Add G-code spatial properties and independent mass/orientation checks.
- [ ] Validate VOLCO local RVEs; test face/edge/corner contacts and voxel convergence.
- [ ] Compare uniform orthotropy, local fields and VOLCO homogenization under matched conditions.
- [ ] Produce curve-overlays, uncertainty and compute-cost tables for the report.
- [ ] Retain full failed-attempt diagnostics and explain unverified assumptions in outputs.

### Appendix F — final synthesis

The useful project is not a miniature commercial 'everything simulator', and it is not simply a wrapper around one GitHub project. It is an **inspectable, reproducible research instrument** that can increase model complexity deliberately and measure whether that complexity pays off.

A credible sequence is:

> verified isotropic model → calibrated directional elasticity → held-out bending/tension → calibrated interface damage → creep and general crack propagation as independently verified tracks → measured comparison of homogenized versus G-code-informed geometry.

Your PC can support meaningful three-dimensional FEM and selected long nonlinear jobs. It cannot safely or predictably handle arbitrarily fine full-part microscopic fracture just because it has 32 GB of RAM. Use science-driven model scope, efficient linear algebra, explicit resource budgets and recoverable long runs.

**Primary recommendation:** Preserve the existing DOLFINx/GUI foundation. First make it unattended-job reliable, then establish an independently validated orthotropic model. The first advanced fracture system should be a calibrated CZM for known weak interfaces; PhaseFieldX is the best first general-crack-path benchmark; fenics-constitutive concepts are the most immediately relevant creep starting point; VOLCO and filaSim remain complementary rather than replacement solvers.

---

*End of research dossier. Revised 2026-11-30. Quantitative solver runtimes originally reported by developers or estimated during planning keep those evidentiary labels.*
