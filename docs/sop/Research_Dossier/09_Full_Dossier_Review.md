# Complete research dossier review — revision C

> **Revision E/v1.3 overlay (30 Nov 2026):** this review records historical Revision C/D corrections. Post-PR #15 status and sequencing are in [Current_Project_State.md](../Current_Project_State.md), [active plan](../01_Software_Development_Plan.md) and [52-item disposition](../Flexure_Findings_Disposition.md). DR-01 and old tensile-first order must not be interpreted as unresolved implementation commands; the ledger records the flexure work and inherited regressions. DR-02 remains a calibration/acquisition gap-analysis concern; no physical evidence exists. Original numerical research is retained as [active parallel Track B](../Computational_Research_Track.md); new synthetic verification (Prompt A) does not implement new acquisition, fitting or simulations. Separate tasks require assignment.

**Date:** 30 November 2026 (Europe/Copenhagen)  
**Scope:** Review of the eight original Markdown parts supplied in the ZIP, cross-checked against the teacher-issued assignment, previous project review, and revised parallel execution plan. The software research relates to neutral polymer specimens and generic material characterization. The company case remains a source-critical academic discussion.  
**Evidence boundary:** This is a document review, not a fresh repository audit, laboratory test, or external literature verification. All original claims, including mistakes and proposed designs, remain preserved in the source files. Recommendations below are new review findings, not claims that changes were implemented.

## 1. Executive conclusion

The full source is now available: eight numbered parts, 27 numbered sections, 2,438 lines, 209,886 bytes, and approximately 26,564 whitespace-separated words, plus the separate index. The ordered byte concatenation reconstructs a single Markdown document with the same length and line count as the earlier indexed dossier; the earlier raw file is not available for a byte-for-byte comparison. A manifest records the hashes of each supplied part and the reconstruction. No original text has been removed. The previous condensed synthesis is now only an orientation aid, not the authoritative research source.

The dossier is unusually mature as a *design and evidence register* for a research application. It correctly distinguishes verification from validation, provides a coherent solver architecture, specifies real acquisition and calibration contracts, and documents candidate models, sources, version conflicts, licensing and long-run reliability. Its main weakness is not lack of physics: the project still lacks physical calibration and specimen measurements, the advanced numerical stages are not established in the inspected repository, and the long-term roadmap cannot by itself answer all five SOP requirements. These limits are explicitly acknowledged in the source.

The revised strategy is feasible **conditionally**, because agent-driven software development can occur concurrently with personal experimental and academic work. The strongest immediate improvement is to split the research program into independent acceptance lanes: stable capture/reduction; verified numerical baseline and optional directional elasticity; queue reliability; and academic work. Do not equate parallel execution with zero integration effort. Protect the stable measurement path, pin results, and freeze usable evidence on 10 December even if optional agents are still working.

## 2. Source-by-source review: every numbered section

The section numbers below are the original dossier's, not invented new chapter numbers. The eight source files and their original index are in this same directory.

| Part / section | Main content and assessment | Action / priority |
|---|---|---|
| [01](01_Project_and_Current_Implementation.md) §1 | Role separation and ranked roadmap are scientifically sensible. Prioritizing unattended infrastructure before all physics is a long-term development decision, not a requirement for capture. | Keep host and numerical baseline; execute P0 recorder, P0 regression and queue work in parallel. Correct source ID C02 → C01 for fenics-constitutive. |
| 01 §2 | Preserves conversation history and explicitly marks the earlier 40% estimate as subjective. | Retain history; avoid percentages as evidence. |
| 01 §3 | Distinguishes stiffness, damage onset, peak, creep and crack growth; proposed model ladder. | Make these result types explicit in UI and exports. Do not present model ladder as a mandatory serial implementation path. |
| 01 §4 | Strong implementation audit at pinned October commit: import, campaign schema, tested analytical helpers, isotropic FEM and parser. | Confirm actual checkout and exact tests; preserve old revision; no claim of fresh physical validation. |
| [02](02_DOLFINx_VOLCO_and_filaSim.md) §5 | DOLFINx is a general framework. Single-rank direct MUMPS and stage limits are implementation constraints. | Verify baseline and measure actual host cost before changing solver or resources. |
| 02 §6 | VOLCO is a deposition reconstruction hypothesis; native isotropic HEX8 direct solver, contact/connectivity caveats. | Small generic reference geometry only; test volume and face/edge/corner topology; do not infer adhesion strength. |
| 02 §7 | filaSim structured voxel, matrix-free multigrid method, effective infill models, detailed verification and licensing. | Reproduce matched elastic examples; retain developer benchmark labels; do not import AGPL code/data without review. |
| 02 §8 | Correctly compares framework/app/geometry/solver as complementary. | Matched physics and output tolerance; avoid double counting voids or counting different DOF types as comparable. |
| [03](03_Physics_Models_and_Software_Catalogue.md) §9 | Catalog separates analytical, elasticity, failure onset, nonlinear, creep, fracture and fatigue. | Use first verified, identifiable tier; defer model classes that cannot be calibrated. |
| 03 §10 | Broad 26-entry candidate register with source roles and integration friction. | Keep complete list, run few highest-value examples in isolated environments. |
| [04](04_Shortlist_and_Research_Literature.md) §11 | Excellent shortlist with orthotropy, CZM, creep, phase-field and G-code tracks. Reference reproduction tasks are specific. | Select bounded benchmark per optional branch; keep model development independent of final experimental pipeline. |
| 04 §12 | Literature covers directional elastic identification, interface failure, time dependence, explicit strands and fatigue. | Read original methods and results for numbers actually used; separate published evidence from own measurements. |
| [05](05_Equations_Experiments_and_Acquisition.md) §13 | Core formulas, tensor conventions, creep, fracture and unit caveats are largely well framed. | Add executable dimensional, sign and constitutive admissibility tests; do not use general equations outside assumptions. |
| 05 §14 | Most directly SOP-relevant section. A–G campaign plus traceable capture and calibration specification. | Start with manageable orientation comparison; preregister primary endpoints, actual geometry, data origin and holdout rules. |
| [06](06_Hardware_Runtime_and_Scheduling.md) §15 | Realistic distinction of RAM/VRAM, WSL and host constraints; ranges explicitly unbenchmarked. | Benchmark on actual host and protect active capture; proposed memory settings are not measured limits. |
| 06 §16 | Good separation of wall time, simulated time and batch duration, and scope-first strategy. | Replace estimates with measured job costs and deadline-aware admission. |
| 06 §17 | Concrete failures: persistent status without durable payload, restart fails pending jobs, tmpfs loss, short limits, output ingestion and limited status. | Highest-value queue tests: queued restart, interruption, fencing, artifact integrity and explicit failure. |
| 06 §18 | SQLite/WAL, leases, durable manifests, checkpoints and admission control are coherent proposals. | Ship minimal stateless recovery first; history-dependent checkpointing independently gated. |
| [07](07_Interface_Validation_and_Roadmap.md) §19 | UI separates model classes, stage state, scientific result labels and export artifacts. | Prioritize usable evidence exports and warning visibility over broad UI redesign. |
| 07 §20 | Matched A–I model arms, common calibration set, holdout and uncertainty, compute cost. | Define comparison endpoint, split and uncertainty before fitting; don't compare rupture errors for purely elastic models. |
| 07 §21 | Suggested modules, immutable envelopes, stage-specific containers and licensing boundaries. | Preserve existing schema/contracts; verify candidate version pins and actual code licenses. |
| 07 §22 | Clear long-term phases 0–7 and exit gates, plus realistic immediate SOP scope. | Preserve roadmap but overlay schedule; do not force phases 2–7 to complete by Friday. |
| 07 §23 | Risk register correctly highlights many common scientific and implementation mistakes. | Convert open risks into tests and explicit stop rules, not narrative claims of resolution. |
| [08](08_Open_Questions_Benchmarks_and_Sources.md) §24 | Lists unanswered physics, rig data and computing questions. | Assign owner and gate; no invented material constants, runtimes or calibration records. |
| 08 §25 | Detailed numerical benchmark catalogue, including adverse scheduler tests. | Prioritize small, repeatable checks; log input/output hashes, tolerances, versions and measured costs. |
| 08 §26 | Extensive stable-source register; many entries intentionally only literature leads. | Correct ID mismatch and inspect pin/path drift before citing; preserve original IDs. |
| 08 §27 | Useful formulas, flowchart, complexity ranking, hypotheses and checklist. | Treat complexity ranking as qualitative; use actual matched timings, not theoretical ordering as measured data. |

## 3. What the full source adds to the condensed reconstruction

The condensed dossier retained the main decisions but was necessarily incomplete. The recovered material restores:

- The full software candidate inventory C01–C26, including the distinction between Z3ST's domain-specific constitutive patterns, 3dcp-fea's cohesive/checkpoint ideas, older DOLFINx examples, and the modern PhaseFieldX environment.
- filaSim's exact structured HEX8/matrix-free multigrid design, f32/f64 precision split, cubic-infill symmetry assumptions, rigid-body diagnostics, cut-cell experiments, and the reported 0.88 s native result for approximately 1.05m voxels / 3.26m DOF on another workstation. None is a measured runtime on the user's PC.
- VOLCO voxel-scale estimates, the specific 26-neighbor corner/edge connectivity concern and a distinction between geometry, material contact and cohesive strength.
- The full constitutive equations and caveats, all proposed experiment families, the raw-to-derived data/manifest contract and synthetic replay failure cases.
- Full runtime/host constraints, SQLite entity design, lease and recovery semantics, checkpoint contents by constitutive law, job state distinctions, and the ten-case scheduler test batch.
- Nine model-comparison arms, reference implementation reproduction tables, formal exit gates for every development phase, open scientific questions and the original source register. These are valuable requirements for agents to retain and revisit after SOP submission.

## 4. Concrete review findings and corrections

These findings supplement the existing development log. They are not code changes. Severity refers to risk to evidence or schedule.

| ID | Priority | Finding and source | Required disposition |
|---|---|---|---|
| DR-01 | P0 | §4.3/§14.6: prior audit identifies incorrect absolute-force peak selection and global monotonicity check; 0,+400,−900 N example is a prior synthetic reproduction, not a new experiment. | Reproduce on actual revision, correct both if present, test selected loading window and sign conventions; no raw alteration. |
| DR-02 | P0 | §14.6: recorder/approved calibration registry still future work; software import is already functional. | Separate fixture replay/import from live adapter; use independent physical evidence and supervision. |
| DR-03 | P0 | §14.1–2 and §20: campaign readiness (five valid specimens and modulus CV threshold) does not identify a full constitutive tensor or establish independent prediction. | Make strength, modulus, calibration and validation eligibility distinct. Predeclare split at specimen or print-batch level where possible; report sample counts and uncertainty. |
| DR-04 | P0 | §17–18: queued/running states are not durable execution requests; restart can fail pending jobs; `/work` is RAM-backed. | Use restart-tested minimal scheduler or bounded short-job fallback; require artifact commit before success. |
| DR-05 | P0 | §22/§27: long-term priority order can be misread as a dependency for the academic report. | Latest user strategy: Friday operational target, incremental results next week, Thursday evidence freeze; queue and optional models cannot block measurement or writing. |
| DR-06 | P1 | §4.5–7: requested load is applied (D638) or used to derive prescribed displacement (rectangular fixture); loaded-end stress integration is not independent proof of predicted failure. | Report it as load recovery; compare independent displacement/stiffness data, and avoid using prescribed force as proof of force prediction. |
| DR-07 | P1 | §13.3: nine constants for orthotropy, five for true TI; simple directional tensile tests do not identify all. §7.4: filaSim's build-axis TI differs from raster-axis assumption. | Record frames and constants, reciprocal Poisson ratios and engineering shear; check isotropic limit, tensor rotation and positive energy. Label any unmeasured values as literature/synthetic assumptions. |
| DR-08 | P1 | §6.3/§25.7: VOLCO 26-neighbor connectivity may join corner/edge contacts that transmit numerical stiffness without finite bonded area. | Treat as a testable risk, not universal defect; check face connectivity and toy contact cases, no automatic inference of bond strength. |
| DR-09 | P1 | §6.5/§8.6: a void penalty on already explicit voids can double-count the same porosity. | Define the geometry/material scale of every effective tensor and which voids are represented. |
| DR-10 | P1 | §7.3/§8.4/§15–16: developer benchmark and qualitative runtime/RAM estimates are not local performance measurements. | Benchmark matched output error, hardware, precision, solver and loading; report actual wall/RSS and failures. |
| DR-11 | P1 | §11.2–4/§13: peak traction, fracture energy, time-dependent response and material stiffness are separately identified; purely elastic or creep models do not predict rupture by default. | Keep advanced solvers isolated until independent benchmark and appropriate data exist. No fabricated calibration. |
| DR-12 | P1 | §1.5 cites [C02] for fenics-constitutive 0.9.x; §10.2 and §26.5 identify fenics-constitutive as [C01], [C02] as dolfinx_materials. | Correct references in future derived documents to C01. Original preserved. |
| DR-13 | P2 | §26.1 P11 lists `isotropic_fem_verification.py`; §4.7 links tolerance file `verification.py`. These could be different files; not a proven broken link. | Verify paths and actual responsibilities at pinned revision before citing or moving code. |
| DR-14 | P1 | §21.5 and §23: 0.8/0.9/0.10/0.11 DOLFINx examples and different Python requirements; §7.10/§21.6 license differences. | Pin each candidate and run its original example first; assess license/data rights, don't force upgrades or assume isolation resolves obligations. |
| DR-15 | P1 | §17.3 says “signed/hashed provenance”; the source also documents hashes, but cryptographic signing is not established by this document review. | Describe as hashed/content-addressed unless signing/key verification is actually demonstrated. |
| DR-16 | P1 | §18.6 describes atomic checkpoint finalization. Atomic rename alone does not establish power-loss durability across filesystems and buffered writes. | Test durable commit/recovery and manifest verification; document fsync policy and failure semantics; never call a visualization snapshot a checkpoint. |
| DR-17 | P1 | §13.5, §25.3: beam formulas assume ideal supports, span, central load and linear beam behaviour. | Use WinBeam/hand comparison only for matching idealized generic beam conditions; state shear, contact and material limitations. |
| DR-18 | P1 | Original part 01 includes anchor-only links for chapters now in separate files. The split index links by filename, but original TOC links outside part 01 need a navigation fix. | Keep original part bytes unchanged; use 00_Index.md or the combined Markdown reconstruction, where original TOC destinations coexist. |
| DR-19 | P0 | Official task requires own orientation tests and comparable moulded data; dossier mostly addresses simulation research. | Make own data and comparison central. Source-derived company statements do not prove exact processes or quantitative internal costs; use published civilian examples for quantitative economic comparison. |
| DR-20 | P1 | §20.4: curve alignment, error metrics and scatter noted, but acceptable error thresholds depend on quantity and measurement uncertainty. | Declare tolerances before evaluation; avoid fitting thresholds after viewing validation outcomes, retain all failed attempts. |

## 5. Updated execution priorities and readiness gates

These are a planning overlay, not replacements for the original scientific roadmap. Dates are targets supplied or inferred from the user's strategy; they are not confirmation that hardware has arrived or an agent has completed code.

| Date | Stable software and experimental lane | Optional numerical lane | Human academic lane |
|---|---|---|---|
| Mon 30 Nov | Confirm repository/branch and audit prior defects; freeze task ownership. | Reproduce baseline and identify external reference environments. | Set scope, source table, specimen method and supervised fallback. |
| Tue 1 Dec | Agree data schema, raw capture, calibration IDs, fixture replay and import. | Orthotropic mathematical reference tests; queue recovery tests. | Draft theory and method; continue material/comparison source work. |
| Wed 2 Dec | Contract freeze, regression and synthetic import checks; release candidate. | Independent baseline cases, test resource policy on actual host. | Draft company analysis and generic economics. |
| Thu 3 Dec | Hardware interface check if known; backup/restore and failure tests. | Short stateless benchmark, optional verified directional stage. | Prepare conventional neutral specimen calculations and result templates. |
| Fri 4 Dec | Target operational rig/essential software; only use after independent physical safety/calibration review. Alternative supervised machine if blocked. | Launch only gated jobs; retain known-good short-job path. | Complete protocol and report draft sections. |
| Sat–Sun 5–6 Dec | Pilot, usable dataset, incremental exports, correct critical failures. | Numerical reference batches and measured timing; hold out data before fitting. | Methods, literature comparison and economics. |
| Mon 7 Dec | Minimum evidence gate; repeat invalid tests only if valid rationale and time. | Compare available models with stated input origin and error scope. | Mechanical interpretation and report draft. |
| Tue–Wed 8–9 Dec | Finish prioritized experiments and exports; software freeze Wed evening. | Complete bounded verified runs; stop jobs that cannot finish before freeze. | Integrate results incrementally; draft discussion and limitations. |
| Thu 10 Dec | Freeze evidence and versioned analysis artifacts. | Freeze only usable model results; defer incomplete physics. | Incorporate figures, calculations, interpretation and limitations. |
| Fri–Sat 11–12 Dec | Only essential evidence corrections via new IDs. | No new feature merges for final figures. | Complete manuscript, check APA, school formalities and PDF. |
| Sun 13 Dec | Archive raw evidence and source versions. | No dependence on late runs. | Submit on Netprøver before 14:30. |

A five-hour job budget is not a performance guarantee. If Friday afternoon to Thursday morning gives roughly 138 h of host availability, a planning utilization of 80% yields around 110 h effective compute, or about 22 sequential five-hour jobs, before accounting for parameter availability and non-independent resource contention. Prefer shorter verified cases and incremental exports. No use of models on real specimens is justified merely because the software runs.

## 6. Academic alignment and evidence handoff

The teacher's actual task has five questions. The dossier contributes strongly to the mechanical analysis and future technological developments but is not sufficient for company or economic evidence on its own. The separate project review should remain in the package. For the academic report: explain FDM and moulding briefly; use your own neutral orientation experiments and conventional relevant mechanics; compare with published moulded evidence only where comparable; distinguish public company claims from unknowns; use a documented generic/civilian economic example; integrate strengths and limitations. The user must author and understand the exam submission and verify the school's rules for agent assistance. The supplied assignment is the binding scope, not the expanded research question in §27.

### Minimum evidence packet for a reported result

- Raw measurement file or published data source, specimen/material/protocol ID and calibration/compliance record as applicable.
- Selected loading interval, dimensional measurements, sign convention, data origin, reduction version and uncertainty/quality flags.
- For a model: exact source commit/image, geometry, material input origin, boundary conditions, mesh/solver settings, convergence evidence, measured runtime and output limitations.
- Plotted source CSV, figure/table identifier, calculation check and link back to immutable run artifacts.
- If validation is claimed: preregistered held-out specimens/conditions, prediction frozen before evaluation, observed outcome/error and scope.

## 7. Recommended first agent assignment

Read `../01_Software_Development_Plan.md`, `../04_Development_Log.md`, this review and the original dossier index. Establish the actual Git checkout status, discover existing tests and record the precise evidence. Confirm whether the two reduction issues remain present, and build reproducible regression fixtures. Freeze the shared record and import contract with the recorder and calibration agents before editing those shared interfaces. Do not start by implementing phase-field, replacing the solver or restructuring the entire repo. The queue and mechanics agents can then begin independent tasks in isolated branches.

## 8. Document verification and remaining limitations

The original split files passed ZIP CRC checks, UTF-8 decoding and basic structural checks. Their concatenation has all 27 original numbered sections in order. The original source SHA-256 values are included in `../MANIFEST.sha256`. Previous audit findings, test totals and source descriptions remain inherited, even when two documents repeat them. No physical measurements, calibration observations, actual checkout, external source re-verification, development execution or numerical rerun was performed during this document review. The previous inability to access the raw file is resolved for this uploaded split archive; the original single-file byte identity cannot be independently established beyond matching its indexed length and line count.

## 9. Revision D correction disposition

The table above is the historical review record. This edition corrects the actual working Markdown, while revision C preserves the unmodified upload. Live GitHub inspection confirmed the audited main commit and the successful CI feature head; no fresh numerical or physical test was run.

| Finding | Disposition in revision D |
|---|---|
| DR-01–04 | Source findings retained; actual software fixes/tests remain open. No false completion. |
| DR-05 | Parallel SOP execution overlay added to §1.2, plan and repository status. |
| DR-06–11 | Scientific limitations retained and explicit in acceptance criteria; no claim that code or models are validated. |
| DR-12 | Corrected reference ID C02 → C01 in §1.5. |
| DR-13 | Confirmed both modules exist on pinned main; P11 generates evidence, P13 assesses the gate. Added pinned source link. |
| DR-14 | Existing version and licensing cautions retained; external repository pins not independently re-audited. |
| DR-15 | Replaced unsupported signing claim in §17.3 with hashed/content-addressed provenance. |
| DR-16 | Added power-loss durability, filesystem and synchronization caveat; implementation remains open. |
| DR-17 | Existing ideal-beam assumptions retained; WinBeam not a progressive fracture solver. |
| DR-18 | Fixed cross-part links in split TOC and preserved same-document anchors in combined edition. |
| DR-19–20 | Mandatory academic scope and predeclared evaluation thresholds retained; physical evidence and comparator still missing. |
