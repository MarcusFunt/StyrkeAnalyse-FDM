# StyrkeAnalyse-FDM — updated research dossier and SOP synthesis

> **Revision E/v1.3 active overlay:** this document retains Revision D's synthesis as historical background. The original full dossier was subsequently recovered (see research index and correction review). The latest documented software baseline is b550adf, PR #15. Three-point bending is the only SOP mechanical test: dense flat/upright primary, optional sparse holdout. Dedicated flexure import/reduction, bundle/replay, formal runner/browser, campaigns and existing analytical prediction are implemented per the living log; historical tensile reduction defects are recorded as addressed. Physical machine and approved calibration data remain absent. Prompt A is synthetic pre-hardware verification and requirements-gap analysis, not new implementation. The [parallel computational research track](Computational_Research_Track.md) remains active with P1 isotropic/orthotropic bending and G-code-informed representations, P2 voxel/RVE references, P3 advanced models; separate assignments required. [Current state](Current_Project_State.md) · [active plan](01_Software_Development_Plan.md) · [active timeline](03_Active_Timeline_and_Milestones.md) · [findings ledger](Flexure_Findings_Disposition.md). The official assignment, comparator limitations and historical evidence remain authoritative in their own domains.

**Version:** 2026-11-30, revision D (repository-reconciled working edition)  
**Purpose:** Research context and evidence register for Teknologi A / Statik og styrkelære C; technical platform for generic polymer specimen characterization. Not the submitted SOP manuscript.

> **Source integrity:** This is a new, condensed reconstruction and planning update, not an in-place, verbatim revision of the 210 KB, 2,438-line original dossier. The re-uploaded raw Markdown was missing at the supplied sandbox path in both filesystem and Python checks; project raw-byte materialization was denied. The indexed original was accessible and its headings and selected detailed sections were reviewed, including §1, §4, §6–8, §10–11, §14, §17–18, §20–24, §26–27. The separate project review and official assignment were available directly. Keep the original in the project as the full historical research record; this edition supersedes its *execution priorities*, not its source inventory or previously documented evidence. No fresh GitHub checkout, numerical run or physical test was performed. External source links and audit findings below are inherited from the source documents and should be rechecked before formal citation. No actual experiment or calibration values exist in the evidence supplied.

## 1. Historical Revision D synthesis and priorities

The project evolved from FDM failure prediction (SO3A) into a comparison of FDM and injection moulding (official SOP). Its ambitious research software should be retained, but its educational purpose is to support independently understood and documented mechanical and technological analysis, not replace it. The user now proposes three concurrent streams: agent-led software development through Friday 4 December; physical rig/specimens and experiments; and personally performed academic work through the writing period. Next week, verified simulations and physical tests can proceed alongside writing, with final results frozen Thursday 10 December and submission Sunday 13 December 14:30 Copenhagen time.

The plan is credible only conditionally: hardware must arrive; the rig must be safe and measurement channels checked; agents must produce tested rather than merely implemented code; solver runtimes need real benchmarks. Agent development can be asynchronous in separately launched sessions, but it does not eliminate dependency and review time. Prioritize a stable end-to-end data path and a known-good numerical baseline; advanced implementations are isolated optional work. The original dossier's multi-day scheduler priority is appropriate for the long research program; during the SOP it becomes critical only for genuinely long jobs, not a prerequisite for collecting experiments. The measurement program can run independently from the solver queue.

### Evidence classification

| Label | Meaning | Example in this project |
|---|---|---|
| Direct document evidence | Official or supplied document actually inspected | Five official questions and deadline |
| Inherited source audit | Previous inspection of pinned code and test artifacts | 159 Python tests, 57 frontend tests, formal isotropic gate |
| Developer benchmark | Results reported by external maintainers, not locally reproduced | filaSim benchmark on its developer workstation |
| Published experiment | Paper-specific measurements, not own measurements | PLA orientation studies |
| Engineering inference | Reasoned expectation, not tested | Direct LU memory pressure, voxel contact risk |
| Proposal | Design to implement and test | Calibration registry, durable SQLite queue, advanced solver stages |
| Unresolved | Requires data, physical tests or actual code checkout | Rig readiness, fracture properties, exact current repository state |

## 2. Official task and evidence map

The official title is *3d print til produktion af droner*. The actual question is:

> Hvordan adskiller FDM-3D-print og sprøjtestøbning sig som produktionsmetoder for plastkomponenter, og hvilken betydning kan fremtidig teknologisk udvikling få for deres anvendelse?

| Requirement (paraphrased) | Available support | Missing evidence / immediate action |
|---|---|---|
| Brief explanation of FDM and injection moulding, process and material differences | Literature, process fundamentals, orientation concepts | Write concise comparison; distinguish process-specific structure from material grade |
| Analyze orientation using own tests and relevant strength calculations; compare moulded specimens | Dog-bone models, analytical calculations, CSV reduction, isotropic FEM verification | Own raw data, physical calibration, repeatability, suitable comparator; document deviations |
| Analyze chosen company's product and requirements for strength, quality, volume and flexibility | Public case statements, secondary coverage | Source criticism; avoid assuming exact process, grade, production counts or internal costs |
| Economic analysis incorporating materials, investments, time and production quantities | Kazmer et al. and related literature | Transparent neutral/civilian comparison, exact input sources and assumptions, sensitivity and limitations |
| Evaluate suitability and future technological developments | Extensive process and simulation research | Draw conditional conclusions supported by results; no extrapolation from coupons to actual drone engineering |

The school guidance gives 15–20 standard pages (2,400 characters with spaces each, with specified exclusions), Danish manuscript, official sheet, own cover, Danish resumé, contents, main sections, conclusion, APA references, page numbers and appendices. Oral examination is 30 minutes including assessment with up to 10 minutes presentation. The individual official sheet establishes extra time and 13 Dec 14:30, not the generic presentation's earlier hour. Use the actual school rules for AI assistance and individual authorship; verify formatting at submission. The project is interdisciplinary: conventional mechanics explains empirical response, and technology analysis explains process tradeoffs. Programming is an enabling method, not an extra exam subject.

## 3. Historical October implementation baseline

Repository: [MarcusFunt/StyrkeAnalyse-FDM](https://github.com/MarcusFunt/StyrkeAnalyse-FDM). Both supplied reviews identify `512a9130e66db0d55cd6c12a38194b8b0ed1d972`, 12 October, as the audited main revision. Prior tests: 159 passed / 1 skipped Python, 57 passed frontend, successful Vite production build (large viewer/chart chunks warned); separate [CI run 37127467518](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/37127467518) covers four numerical checks and GUI-to-runner integration including Type V smoke case. The skipped case requires container solver image. Treat reports of the same audit as one evidence stream. Revalidate actual head before agent edits; local/unpushed changes are outside the earlier audit.

| Subsystem | Audited capability | Remaining work |
|---|---|---|
| Analysis environment | Python 3.12, scientific packages, JupyterLab | Actual local reproducibility check |
| FEniCSx environment | DOLFINx 0.11.x, PETSc, MPI, Gmsh, CalculiX | New material laws/solvers not registered |
| RVE environment | Python 3.10 skeleton | VOLCO, fedoo/fibergen not installed at inspected revision |
| GUI | React, ECharts, jobs, field preview and result navigation | Calibration/acquisition views and comparative exports |
| Runner | Docker stage allowlist, identities and artifacts | Durable complete requests, restart recovery, disk streaming, checkpoints |
| `exp-reduction` | CSV/TSV, column/unit/geometry mapping, tensile and campaign operations, immutable linked results | Correct signed peak and loading interval; real instrument records and uncertainty |
| `fdm-l2-isotropic` | Elastic 3D rectangular and D638 I/IV/V, Gmsh tetrahedra, P1/P2 | Physical validation, optional orthotropic/bending stages |
| Mechanics helpers | Analytical tension/bending, CLT, orthotropic/TI stiffness, maximum-stress and plane-stress Tsai–Wu-type indices, isotropic LEFM, bilinear cohesive equations | Helpers are not complete production models |
| G-code | Normalized linear moves, extrusion/travel, direction, raster angle, layer/tool, source line and SHA-256 | Physical deposited geometry, voids, local material mapping, mesh registration |
| Live acquisition | Proposed in §14.6 / pre-rig plan | Recorder, actual sensor protocol, approved calibration registry, measurement runs |
| Advanced physics | Research plans | Orthotropic continuum, progressive damage, creep, phase field, fatigue not production stages |

The tensile workflow already distinguishes measured from nominal dimensions, stores specimen/campaign metadata, uses content-addressed artifacts and includes a five-valid-specimen/15% modulus CV readiness rule. That rule is not proof of sufficient statistical power, tensile strength reliability, or validation of advanced FEM. Tensile reduction currently has no complete physical instrument-calibration registry.

### 3.1 Numerical implementation details

The isotropic stage uses small-strain elasticity, prescribed displacement for the rectangular reference, D638 end traction derived from requested force and end area, minimal transverse pins and axial constraints. Not a real grip/contact/friction model. Reported reaction-like force is axial stress integrated over the loaded end. The rectangular input force is converted into prescribed displacement by the analytical solution; agreement is a verification problem, not an independent experiment. Output artifacts include `mesh.msh`, `fields.xdmf`, `fields.h5`, `field-preview.json`, `result.json`, `provenance.json`. Report mesh counts, residuals, reaction/load recovery, axial stress/displacement, strain energy and field recovery assumptions; a peak von Mises plot is not a failure prediction.

The stage registry at the audit revision allows 1 MPI rank, 2 CPUs, 4 GiB RAM, 1 GiB work tmpfs, 600 s timeout, 512 MiB artifact limit. PETSc is configured `ksp_type=preonly`, `pc_type=lu`, `pc_factor_mat_solver_type=mumps` (direct sparse CPU LU). Larger allocations require explicit stage-policy changes and host benchmarks, not disabling the safeguards. Four numerical checks: manufactured-solution convergence, uniform stress patch, analytical rectangular tensile response, CalculiX cross-check. Same BCs, units, constitutive parameters, geometry and output definitions must be aligned for any new comparison.

The G-code parser bounds input to 64 MiB/one million moves at the audited revision. Rejects unsupported curves and unresolved transforms rather than making silent approximations. Commanded path is not a measurement of as-printed morphology. A coordinate registration and extrusion/geometry model would be needed for future work.

### 3.2 Historical data-reduction defects — see current disposition

1. Positive-tension trace `0, +400, -900 N` was reported as 900 N due to absolute magnitude peak selection. Correct signed peak within a documented valid tensile interval. Preserve raw sign/time. Test negative excursion, alternate sign convention, all-compression and invalid data.
2. A valid initial modulus window followed by unloading can fail the global strain monotonicity check. Define relevant loading window, preload and displacement origin; check only the relevant interval without ignoring slip or gaps. Chord range currently 0.0005–0.0025 strain. Record raw data and interval selection.

Sources: [gui_analysis.py](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/gui_analysis.py#L120), [replicates.py](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/512a9130e66db0d55cd6c12a38194b8b0ed1d972/src/fdm_strength/replicates.py). Both findings are inherited reproducible examples, not newly executed here; the current branch may already fix them. Test first, change only if necessary.

## 4. Scientific model hierarchy and decision framework

The research question underlying the extended software project is whether more detailed models improve held-out predictions of stiffness, peak load and failure behavior sufficiently to justify complexity. A negative result is scientifically useful. The SOP requirement can be addressed with direct mechanics and own neutral coupon measurements without the full model ladder.

| Tier | Physics / representation | Identifiable inputs | Outputs and limitations |
|---|---|---|---|
| A analytical | Nominal axial stress/strain, beam statics | Dimensions, force, gauge displacement | Transparent reference, assumes simplified loading |
| B isotropic elasticity | Homogeneous linear continuum | E, Poisson ratio | Stress/displacement, no inherent failure prediction |
| C orthotropic/TI | Directional linear elastic continuum | 9 independent constants for general orthotropy; 5 for TI with justified symmetry | Stiffness/strain response, not progressive failure |
| D initiation | Maximum stress, appropriate calibrated directional criteria | Independent directional strength/yield values | First limit crossing, not rupture |
| E cohesive zone | Traction–separation interface with history | Interface strength, fracture energy, law/mode parameters | Progressive separation along defined interfaces; requires distinct data |
| F phase-field | Regularized evolving cracks | Fracture energy, length scale, strength/model details | Crack evolution with mesh/length-scale convergence; not automatic FFF anisotropy |
| G viscoelastic | SLS, generalized Maxwell/Burgers | Time-dependent tests | Creep/relaxation; no automatic rupture |
| H local fields/RVE | Toolpath, geometry, effective material tensor | Registered toolpaths, actual morphology, independent homogenization verification | Local stiffness hypotheses; no automatic bond-strength inference |
| I fatigue | Crack-growth/accumulation models | Cyclic tests, crack growth data, load ratio | Separate research topic; not established by static tests |

Full orthotropy is not determined by three axial tensile curves. Check reciprocal Poisson ratios, positive definiteness, engineering-shear versus tensor-shear conventions and material axes before use. Build-axis TI and raster-axis TI are different assumptions. A mathematical 'anisotropic' tension/compression energy split in phase field does not mean anisotropic elasticity or fracture toughness. Never transfer a generic material parameter or an external calibration to own PLA without evidence. Yield, initiation, peak and final rupture are separate quantities.

### 4.1 Standard mechanics and calculation hierarchy

For uniaxial neutral specimens: `A0=b*h`, `sigma=F/A0`, `epsilon=delta_L/L0`, `E=Delta_sigma/Delta_epsilon`. For an ideal simple rectangular beam with central load: `I=b*h^3/12`, `Mmax=F*L/4`, `sigma_max=Mmax*h/(2*I)`, `delta_max=F*L^3/(48*E*I)`. These assume linear elastic beam behavior, appropriate section geometry, ideal supports and small deflection. `1 MPa=1 N/mm²`. If using WinBeam, document ideal support/loading, N/V/M diagrams and units, then compare an independent hand calculation; the software is not an anisotropic fracture model. A force converted to nominal stress is descriptive analysis, not a prospective rupture prediction. Do not mix crosshead and gauge strain. An apparent crosshead modulus should be labeled as such when compliance cannot be independently corrected.

### 4.2 Validation design

Distinguish numerical verification (known mathematical answer), instrument calibration (physical reference), material-parameter identification (fit) and physical validation (new observations). Assign calibration/validation specimens in advance; holdout may be a new specimen/condition, and chosen observables must match model capability. Do not fit strength and then call agreement with the same specimens predictive. Use common geometry, BCs and calibration inputs when comparing like-for-like models. Compare force–extension in shared valid range, modulus, peak only if model supports it, location only if an actual fracture observable exists. Metrics: absolute/relative error for nonzero references, bias, RMSE, scatter, uncertainty, numerical convergence, peak RAM and wall time. Compare model improvement with specimen variability and measurement uncertainty. A numerical benchmark and physical comparison are different records. Report failed models and negative results. Source dossier §20 has a larger nine-arm comparison; implement incrementally and avoid overclaiming.

## 5. Software references — roles, evidence and constraints

### 5.1 DOLFINx, CalculiX, VOLCO and filaSim

| Project | Correct role | Audit evidence / limitation |
|---|---|---|
| DOLFINx/PETSc | General continuum FEM platform and primary solver | Can implement additional physics, but capability of framework is not application implementation |
| CalculiX | Independent cross-solver numerical check | Requires matched BCs, mesh convergence and material definitions; shared incorrect assumptions still fail |
| VOLCO | G-code deposition geometry, occupied voxels, small RVE input | Native Python HEX8 isotropic linear FEA, sparse assembly/spsolve, not progressive fracture |
| filaSim | Fast structured voxel elastic comparison and verification reference | Rust/WASM matrix-free multigrid PCG, selected print-aware effective material models, not general fracture |

**VOLCO** approximates deposited volumes through virtual sphere/overlap mechanism and volume conservation, produces occupancy/geometry and can represent gaps that CAD omits. It does not solve all physical melting, bonding or diffusion. Occupied HEX8 cells deduplicate corner nodes; a 26-neighbor continuity check can regard corner/edge connections as connected. This is a risk requiring a small controlled test, not proof of all outputs being wrong. Periodic RVE solver requires compatible rectangular periodic boundaries. Voxel counts grow cubically as pitch decreases; the original dossier's 165×19×3.2 mm bounding box gives roughly 1.25m, 10.03m and 80.26m voxels at 0.20, 0.10 and 0.05 mm pitch respectively (geometric count, not actual material voxels or RAM). Avoid full-volume detailed meshes before small neutral coupon tests; compare mass/volume, convergence and physical geometry. Do not count explicit voids again through a porous effective modulus. [VOLCO source](https://github.com/FullControlXYZ/volco/tree/0ea1398a824a5b67df91a4af3bf8775de10fcfbd) and [VOLCO-X paper](https://www.sciencedirect.com/science/article/abs/pii/S2214860421000658).

**filaSim** uses structured HEX8, matrix-free stiffness multiplication, multigrid PCG, block-Jacobi/Chebyshev smoothing, mixed precision and voxel masking. Developer Phase 1 report (10 Jun 2026, Ryzen 7 9800X3D, 16 threads, Windows 11, 62 GB RAM) claims 0.17 s for ~0.13m cells, 0.88 s for ~1.05m cells/~3.26m DOF native, and 4.95 s one-thread WASM+SIMD for latter. These numbers are developer-reported, not measured on user's PC or equivalent to nonlinear FEM. The effective skin/infill tensor uses a mixture and density-based stiffness assumption; calibrated cubic-infill ratios are not universal PLA data. Its build-axis TI assumption differs from raster TI. Failure screening and strength factors are not actual crack propagation. Six-neighbor connectivity and rigid-body constraints, patch tests, rotated geometry, stress recovery and cut-cell cost/benefit are useful numerical verification examples. The inspected design discusses as-sliced G-code fields but does not establish a shipping complete implementation. Source AGPL-3.0-only per prior audit, data may have separate rights. Do not copy until license resolved. [Pinned code](https://github.com/CNCKitchen/smartInfillGenerator/tree/9f8a4e019e2b27b814b6b38443cd2ae3e0045f08), [developer results](https://github.com/CNCKitchen/smartInfillGenerator/blob/master/PHASE1_RESULTS.md), [verification manual](https://github.com/CNCKitchen/smartInfillGenerator/blob/master/docs/verification-manual.md).

### 5.2 Prioritized external implementation catalog

These are source-derived candidate references, not verified integrations. Reproduce in original environments, pin commit and licenses, document exact tests. Do not port everything to the main solver environment at once.

| Candidate / link | Purpose | Version / qualification in prior audit |
|---|---|---|
| [COMET-FEniCSx](https://bleyerj.github.io/comet-fenicsx/) | Orthotropic/laminate, cohesive and viscoelastic tutorials | Reference not production package; tutorial license/version review |
| [lamipy](https://github.com/joaopbernhardt/lamipy), [composipy](https://github.com/rafaelpsilva07/composipy) | CLT cross-check | Laminate stiffness not general rupture |
| [CalculiX](https://github.com/Dhondtguido/CalculiX), [Strecs3D](https://github.com/tomohiron907/Strecs3D) | Independent solver/card reference | Match formulation/BCs, verify deck |
| [fenics-constitutive](https://github.com/BAMresearch/fenics-constitutive) | Small-strain material interface; SLS/plasticity reference | Audit 0.9.x; Python/Rust; MIT noted, recheck; no creep rupture |
| [dolfinx_materials](https://github.com/bleyerj/dolfinx_materials) | JAX/MFront constitutive integration | Alternative not mandatory second material stack |
| [PhaseFieldX](https://github.com/CastillonMiguel/phasefieldx) | Phase-field and fatigue examples | Inspected env 0.11.0 despite old README; isotropic elasticity path |
| [Cohesive-PhaseField-FenicsX](https://github.com/T-Hageman/Cohesive-PhaseField-FenicsX) | Strength-surface phase-field research | 0.10.0, research snapshot, MIT reported |
| [Heinzmann phase-field](https://github.com/jonas-heinzmann/phase_field_cohesive_fracture) | Alternative cohesive formulation | 0.9, largely small examples |
| [3dcp-fea](https://github.com/Kamhawi/3dcp-fea) | Numerical interface/history/checkpoint patterns | Concrete, not PLA; license unresolved |
| [Z3ST](https://github.com/giozu/z3st) | Constitutive state/coupled mechanics patterns | 0.11-oriented nuclear context; model-specific coupling restrictions |
| [finite_viscoelasticity](https://github.com/ericstewart36/finite_viscoelasticity) | Multi-branch large-strain viscoelastic examples | 0.8, elastomer context |
| [HomiCSx](https://github.com/AmirTahouni/HomiCSx) | Periodic homogenization, Maxwell examples | 0.9, single-rank documented tests |
| [MOOSE](https://github.com/idaholab/moose) | Alternative multiphysics framework | High duplication/porting overhead, contingency only |
| [fatigue research code](https://github.com/CastillonMiguel/A-Phase-Field-Approach-to-Fatigue-Analysis-Bridging-Theory-and-Simulation) | Hybrid fatigue crack-growth reference | Needs separate cyclic data |
| [anisotropic phase-field](https://github.com/bin-mech/anisotropic_phase-field_fracture), [GPFniCS](https://github.com/Manishkumar923/GPFniCS) | Legacy mathematical references | Legacy FEniCS; first license unclear |
| [PhaseFieldComp](https://github.com/MCM-QMUL/PhaseFieldComp) | Cohesive/phase-field concepts | Abaqus ecosystem; defer |
| [FullControl](https://github.com/FullControlXYZ/fullcontrol) | Controlled toolpath research | Not a mechanics solver |
| [fedoo](https://github.com/3MAH/fedoo), [fibergen](https://github.com/fospald/fibergen), [ciclope](https://github.com/ciclope-microFE/ciclope) | Periodic FE, FFT homogenization, voxel-to-CalculiX path | License and mesh/topology checks needed; GPL noted for first two |
| [pyxel](https://github.com/jcpassieux/pyxel), [muDIC](https://github.com/PolymerGuy/muDIC) | Optical strain measurement/DIC | Requires physical imaging calibration, not free extra evidence |
| [STORMFEA](https://github.com/micahtstoll-ai/STORMFEA), [StructuralSimulationOfPrintedParts](https://github.com/yvanblanchard/StructuralSimulationOfPrintedParts) | Independent FFF-style references | Maturity uncertain; latter conceptual description |

For neutral coupon research, reproduce matched simple elasticity first. Then independently explore reference examples of cohesive laws, creep, phase-field and homogenization only if isolated and scientifically justified. The software plan provides practical verification gates. GPL/AGPL/other obligations, separate dataset rights and no-license snapshots must be tracked. Separate process boundaries do not automatically resolve derivative-work questions. Never present unexecuted examples as integrated or validated.

## 6. Historical experimental evidence and measurement proposal

### 6.1 Minimum campaign and standards

The original dossier enumerates families A–G (in-plane, orthogonal, build direction, off-axis, flexural holdout, notched fracture, interface tests), plus creep/fatigue. It is an extended research matrix, not a promised set of completed experiments. For the SOP prioritize a single manageable orientation comparison on generic specimens, repeatability and valid comparator. Decide actual material, standard geometry, group counts and printing protocol before testing; five valid specimens per configuration is the current software readiness rule, not a teacher-specified requirement. More distinct directions or test modes are optional; insufficient replicates must be reported rather than silently pooled. Record process covariates and failure location, even invalid/partial tests. Use measured width/thickness for each specimen, gauge length, print/raster relative to load, material batch, print profile, test speed, conditioning, fixture and calibration. Hold other conditions as constant as feasible; any unavoidable coupled variables must be identified in interpretation. Tests must use appropriate supervised equipment and safeguards; no autonomous physical actuation. The rig readiness gate depends on real delivery, assembly and calibration, none of which is yet verified.

Relevant source references: ASTM D638-22 (existing D638 models); ISO 527-1:2019, ISO 527-2:2025 with ISO 20753:2023 specimen geometries; ISO 178:2019 flexural; ISO 179/180 Charpy/Izod, ISO 6603-2:2023 puncture distinct from simple impact; JIS K 7139:2026 replaces 2009, K 7161-1:2024, K 7161-2:2014 older ISO alignment, K 7171:2022 bending, K 7111-1 Charpy. Earlier audit notes ASTM D5045 fracture toughness and ASTM D5528 composite DCB; the latter does not automatically apply to pure PLA. Confirm exact current revisions, full accessible text and test applicability. A geometry matching nominal drawing does not make a test standard-compliant. ASTM E4-24 and ISO 9513:2012 concern verification/calibration in their scopes, not proof of this rig's compliance. Report deviations transparently.

### 6.2 Instrument, compliance and material fit

The standalone UTM sizing calculator in project review reproduced saved 3 kN and 6 kN design examples (17.67 and 19.32 kN/mm estimated stiffness, respectively; larger example 1.25× torque margin vs calculator 1.5× threshold). These are design assumptions, not physical measurements. At 1 kN the first estimate suggests 0.057 mm load-train deflection; for 50 mm gauge the 0.05–0.25% strain interval spans only 0.10 mm extension. This illustrates why crosshead-based modulus can be biased. No hardware strength, accuracy, motor capability or safe load is established by those examples. Use qualified lab guidance before operation.

Separate three records: (1) force/displacement sensor calibration, including approved physical reference observations, valid range, residuals, hysteresis/drift and uncertainty; (2) fixture-specific compliance, measured with an appropriate known/independently observed reference; (3) material model fit with input run IDs, parameters, uncertainty and held-out split. Session tare only changes offset. Never mark calibration approved solely because software fit a line. If direct gauge measurement is unavailable, label apparent crosshead strain and avoid unsupported modulus claims. Preserve uncertainty and validity for each derived result.

### 6.3 Recorder architecture (proposal, not implemented)

Physical instrument/fixture replay -> raw native sample capture -> approved calibration conversion -> explicit loading interval -> existing tensile reduction -> campaign aggregation and independent model comparison. Operator and approved machine controls remain independent of recording application. Local first, replay first, device adapter once actual protocol known. Record a frozen specimen/protocol/fixture and calibration version at start. Original §14.6 proposes `manifest.json`, `raw.csv`, `engineering.csv`, `events.jsonl`, `evidence/`, plus immutable calibration `record.json` and `observations.csv`. Required fields include sequence counter, monotonic device time where possible, host receipt time, native force/position values, overflow and channel flags; converted N and mm, distinct crosshead/gauge, calibration/version links, timestamped annotations, suspected slip/rupture, failed/interrupted status. Preserve original stream when available, hash final bundle, atomic finalization, repeat import by ID+digest, reject conflicts. Keep calibration history and raw bytes. Synthetic replay, gaps, saturation, wrong sign, invalid calibration, partial capture, unloading-tail tests should pass before physical acceptance. This is a recording path, not equipment-control code. Open-Pull [reference](https://github.com/CNCKitchen/Open-Pull/tree/55017419fae89409b1098540212e1620b1e46d0b) has scalar load serial output plus textual messages and spreadsheet analysis; it is not the full synchronized registry needed here.

### 6.4 Result acceptance and evidence package

For each real run, preserve input file hashes, instrument calibration/fixture IDs and validity, dimensions, loading interval and sign convention, peak force and engineering stress, rupture observation and location, strain source, exclusions and uncertainty. Report every specimen's disposition and valid sample count. Include individual curves, group mean/spread and fracture photographs when available. Model results need commit/image, geometry, mesh and BC identity, parameter source, output/error and validation scope. Do not claim physical validation of a source-only or synthetic run. No exact own-material parameters, raw curves, calibration files or validated predictions were supplied; these remain blank until real data arrive.

## 7. Reliability, compute and integration decisions

Audit of `run_jobs.py` and runner: JSON-backed statuses `queued/running/succeeded/failed`, single thread worker, execution request passed in-memory, `fail_interrupted()` marks queued and running failed on startup, work tmpfs and timeout kill, large artifact ingestion concern, limited cancel/status semantics. Strengths to preserve: stage allowlist, content hashes, strict image identity, networkless/unprivileged isolation and immutable output. Proposed architecture: local SQLite WAL job/attempt/dependency tables with durable payload committed before acknowledgment, content-addressed blob/artifact storage, leases/heartbeat/fencing, recover queued jobs after controller restart, adopt valid live attempts or explicitly interrupt/retry when safe. Distinguish cancellation, OOM, timeout, nonconvergence, disk-full, invalid input and incompatible checkpoint. Never mark success from partial output. Use disk-backed attempt directories and safe streaming. For history-dependent models checkpoint converged load/time, mesh/material/image/version identity, displacement plus complete internal state; restore only on compatible conditions; benchmark restart vs uninterrupted. For short stateless elasticity rerun if less expensive. GUI progress should label accepted increments, residual, RSS/disk and configured budget, not fabricated ETA. User wants one heavy run at a time initially; host i5 13th gen, 32 GB RAM, RTX 3060 12 GB, Windows/WSL2/Docker; exact model/SSD and actual resource limits unknown. Proposed ~24 GB WSL and 20–22 GiB heavy container not validated. Actual GPU speedups depend on build and algorithm. No measured feasibility for a 5-hour run. Avoid compromising capture and writing through contention; pilot and soak-test actual environment.

From Fri 4 Dec 15:00 to Thu 10 Dec 09:00 is 138 h. Illustrative 80% effective utilization yields ~110 h or 22 completed five-hour jobs, assuming sequential runs, no additional dependencies and fixed duration. This is not a runtime benchmark or completion guarantee. Real jobs may require drastically different time and memory. Start verification sooner, rank low-cost jobs first, stop unproductive sweeps and export incremental results. Do not wait until Thursday to discover a failed campaign.

## 8. Literature, standards and source criticism

The project review already corrected two previous bibliography problems: Rodríguez-Panes, Claver & Camacho (2018) is the correct authorship of the Materials 11(8):1333 study, not Fernández-Vicente et al.; Tagliaferri, Trovalusci, Guarino & Venettacci (2019) is the FDM/SLS/MJF economic/environmental paper. Ahn DOI 10.1108/13552540210441166 and Sood 10.1016/j.matdes.2009.06.016 are leads confirmed in the earlier review. Do not duplicate the SPE presentation and related Kazmer paper as independent studies. The previous PLA/PETG data sheets/atlas mix printed, moulded/resin and differently tested material values; use them as indices, not one comparable dataset. Select exact original source, material formulation, test geometry, process, orientation, test speed, conditioning, metric and uncertainty. Avoid comparing ABS results as quantitative PLA differences.

### 8.1 Core literature for SOP (source-derived leads)

| Reference | Use | Qualification |
|---|---|---|
| [Chacón et al. 2017](https://doi.org/10.1016/j.matdes.2017.03.065) | PLA orientation and parameters | Study-specific conditions |
| [Wang et al. 2020](https://doi.org/10.1016/j.polymertesting.2020.106483) | PLA tensile and dynamic properties | Dynamic and static measures differ |
| [Yao et al. 2020](https://doi.org/10.1016/j.compositesb.2020.107894) | Direction and failure | Verify axis conventions and test method |
| [Ahn et al. 2002](https://doi.org/10.1108/13552540210441166), [Rodriguez et al. 2003](https://doi.org/10.1108/13552540310489604) | Foundational FDM ABS directionality | Material/era differences |
| [Sood et al.](https://doi.org/10.1016/j.matdes.2009.06.016) | FDM parameters | Verify exact bibliographic record |
| [Gajdoš et al. 2021](https://doi.org/10.3390/app11156946), [Dawoud et al. 2016](https://doi.org/10.1016/j.jmapro.2015.11.002) | Direct printed vs moulded ABS comparisons | Not directly a quantitative PLA comparator |
| [Rodríguez-Panes et al. 2018](https://doi.org/10.3390/ma11081333) | Printed PLA/ABS parametric comparison | Correct attribution |
| [Cuan-Urquizo et al. 2019](https://doi.org/10.3390/ma12060895) | Characterization/modelling review | Trace quantitative findings to primary papers |
| [Casavola et al. 2016](https://doi.org/10.1016/j.matdes.2015.11.009), [Domingo-Espin et al. 2015](https://doi.org/10.1016/j.matdes.2015.06.074), [Zouaoui et al. 2021](https://doi.org/10.3390/app11115075) | Laminate/orthotropic/structural modelling | Stiffness match does not establish fracture |
| [Kazmer et al. 2023](https://doi.org/10.1002/pen.26256) | Neutral manufacturing cost comparison | ~79k crossover cited by review is not verified here; exact scenario needed |
| [Tagliaferri et al. 2019](https://doi.org/10.3390/ma12244161) | AM process economic/environmental context | SLS/MJF peripheral to assignment |

### 8.2 Extended modelling literature (keep original source register for full details)

| Reference | Research relevance |
|---|---|
| [Orthotropic FDM PLA, 2024](https://doi.org/10.1016/j.tws.2024.111800) | Orthotropic response, Hill48 yield; no universal constants |
| [PLA creep orientation, 2023](https://pubmed.ncbi.nlm.nih.gov/37467555/) | Zener/Burgers and orientation-dependent histories |
| [Heat treatment/creep, 2025](https://www.sciencedirect.com/science/article/pii/S0997753825002475) | Temperature and material conditioning |
| [Full-field interlayer/interfilament failure, 2022](https://www.sciencedirect.com/science/article/pii/S0013794422002260) | DIC, distinct interfacial observations |
| [Rivet et al.](https://doi.org/10.1016/j.addma.2022.103348), [Ochoa et al.](https://doi.org/10.1089/3dp.2023.0325) | Toolpath-informed geometry/local material; exact implementation availability unverified |
| [Sabik et al. 2022](https://www.sciencedirect.com/science/article/pii/S0167663622002708) | Directional damage and DIC |
| [Bragaglia et al. 2023](https://doi.org/10.1016/j.compstruct.2023.117379) | Laminate XFEM/cohesive fracture |
| [Lampron et al.](https://www.sciencedirect.com/science/article/pii/S0013794423006252) | Anisotropic phase-field precedent |
| [Seibel & Kiendl 2025](https://doi.org/10.1007/s40964-025-01021-8) | Strand-resolved fracture, element erosion |
| [Majeed et al. 2026](https://doi.org/10.3390/polym18020158) | Calibrated elastoplastic fitting; yield offset study-specific |
| [Orientation and infill failure, 2025](https://www.sciencedirect.com/science/article/pii/S1350630725012282), [Printing patterns, 2026](https://www.sciencedirect.com/science/article/abs/pii/S0263823126012723) | Failure mechanisms and process variables |
| [Long-term viscoelastic response, 2025](https://link.springer.com/article/10.1007/s42452-025-07468-2), [PLA viscoelastic/nozzle temperature](https://www.mdpi.com/2073-4360/17/7/913) | Time dependence; distinct calibration |
| [Notched PLA fatigue, 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12787623/), [Mixed-mode notched PLA](https://www.sciencedirect.com/science/article/abs/pii/S0997753825002815) | Separate fracture/fatigue tasks |
| [Hageman 2026](https://doi.org/10.1016/j.engfracmech.2026.112292), [Vicentini et al. 2025](https://doi.org/10.1016/j.jmps.2025.106424) | Cohesive phase-field strength-surface formulations |
| [Orthotropic characterization 2025](https://www.sciencedirect.com/science/article/pii/S0142941825001746), [Identification/UQ 2024](https://doi.org/10.1016/j.mechmat.2024.105100) | Parameter sufficiency and uncertainty |
| [Deposition/interface toughness 2023](https://link.springer.com/article/10.1007/s00170-023-12223-1), [Mixed-mode polymers 2025](https://www.sciencedirect.com/science/article/abs/pii/S0013794425001213) | Interface characterization limits |
| [PLA orientation/geometry, Nov 2026](https://www.mdpi.com/2673-4591/157/1/45) | Apparent crosshead modulus caution (prior dossier lead, verify metadata) |

These papers employ different load regimes, parameters, geometries and validation metrics; do not rank their accuracy as if identical. Quantitative numbers from a paper should be checked in original methods/results. Citation list is a working index, not final APA bibliography.

## 9. Company case and economic research — boundaries

The supplied project review identifies F-Drones/LITAVR and cites a public Ukrainian Ministry of Defence statement that plastic is moulded and printing remains for smaller parts, attributing improved strength and consistency to the change. The statement does not establish the specific type of moulding or printing, polymer grade, actual cost, volume or quantified gain; it is an interested source, not a comparative laboratory study. Independent coverage in the review corroborates identity but adds limited manufacturing detail. The report can analyze what public statements support and what remains unknown, without extrapolating generic specimen data to the actual system. No design recommendations for that product are provided here. [Ministry statement](https://mod.gov.ua/en/news/intercepting-targets-at-350-km-h-f-drones-ukrainian-litavr-counter-drone), [coverage cited in review](https://www.pravda.com.ua/eng/news/2026/05/21/8035817/). The original Ukrainian manufacturing dossier described in the review is a distinct source from the 2,438-line computational dossier; do not confuse their conclusions or citations.

For the mandated economic comparison, use a published civilian case or generic polymer coupon and explicitly document material cost, investment, production time and quantity. Label quotations, measurements and assumptions; test sensitivity within the neutral scenario and avoid treating the cited ~79,000 specimen example as universal or as a real company threshold. The available material does not verify company-specific costs or capacity. Do not present a manufacturing recommendation for a military drone based on generic cost estimates. SLS/MJF may be acknowledged as future alternatives but do not change the official two-process comparison. Maintain source criticism and conditional scope of the final assessment. Cite the original publications rather than the AI-generated research summary.

## 10. Historical report deliverables and research priorities

Recommended report allocation (planning only): introduction/scope 1 page, process theory 2, theory/method 2.5, experimental mechanical analysis 5, company 2, neutral economic analysis 2.5, discussion 2, conclusion 1 (18 standard pages/43,200 characters nominal). Preserve school exclusions and required front matter. Figures: process schematic, orientation sketch, specimen drawing, supervised setup photograph, calibration evidence, actual force-displacement/strain curves, group strengths and dispersion, fracture observations, simple beam/free-body/WinBeam examples, numerical verified field with BCs, neutral published cost comparison and model hierarchy. Raw data and long code outputs belong in appendices; core analysis remains in text. A plot is not evidence unless traceable to real data, parameters and code.

**Revised next steps:** (i) preserve baseline and set up agent ledger; (ii) fix/verify reduction, recorder, calibration record, fallback CSV path; (iii) make long job execution durable enough for scheduled research and test actual host; (iv) implement optional orthotropic and reference examples in branches; (v) physical pilot and own repeated neutral tests; (vi) independent calculations, comparable moulded data and neutral economics; (vii) incremental result exports; (viii) freeze Thursday, integrate and proofread. Do not postpone all modelling unnecessarily, but protect required physical evidence and writing from uncertain advanced software. Further creep, CZM, phase-field, RVE and fatigue work remains valuable after SOP if not sufficiently verified before the evidence freeze.

## 11. Outstanding uncertainties and explicit corrections

- Exact current repository revision, branch work and CI status unknown; previous audit is October. Raw updated dossier inaccessible; this is a condensed substitute, not a claim that every paragraph was recovered.
- No physical measurement/calibration/rig availability confirmed. Friday target depends on delivery, safety and reference checks. Alternative supervised equipment must be arranged early.
- Exact material/grade, print/test protocols, usable replicates, comparator and sensor interface unknown. No valid basis for calibrated directional strengths, full tensor, cohesive energies, creep or fatigue properties.
- Model and runtime feasibility are unmeasured on actual PC; source-derived benchmark numbers cannot be used as local evidence. No automatic CUDA acceleration, no resume without compatible state, no universal voxel resolution or safety criterion.
- The 2026 dossier source register has some inconsistent reference numbering and different environment pins across tools; use exact URLs and commit-specific manifests rather than trusting shorthand IDs. All dependencies need license review. No fresh source verification in this archive.
- A prior 40% completion estimate and later subjective readiness scores are not objective metrics. Use gate evidence and explicit test status instead.
- Evidence frozen 10 Dec may be incomplete: include verified and valid results only, discuss limitations, consult supervisors if required empirical evidence is missing. Do not fill missing measurements with synthetic data or relabel external results as own.

## 12. Source register and navigation

Primary internal sources: (A) `SOP_opgaveformulering_2026-2027_searchable.pdf`, official sheet p. 1; (B) `SO3A_SOP_Project_Review.md`, 30 Nov, §§1–6; (C) indexed `StyrkeAnalyse_FDM_Complete_Research_Dossier_2026-11-30.md`, §§1, 4, 6–8, 10–11, 14, 17–24, 26–27, with original full source register §26; (D) `SOP 2026-2027. Elev information og vejledning.pdf`, formalities/methods/assessment; (E) user's revised three-workstream plan (30 Nov conversation). These should remain alongside the archive in project sources. For exact claims return to original sources, especially §26 of the original dossier.

Code pointers (pinned source where available): [repository snapshot](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/tree/512a9130e66db0d55cd6c12a38194b8b0ed1d972), [roadmap](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/docs/roadmap-first-accurate-results.md), [reference implementations](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/docs/reference-implementations.md), [execution environments](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/docs/execution-environments.md), [stage registry](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/src/fdm_strength/stage_registry.py), [runner](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/src/fdm_strength/runner_service.py), [job store](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/src/fdm_strength/run_jobs.py), [toolpath](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/main/src/fdm_strength/toolpath.py), [DOLFINx](https://docs.fenicsproject.org/dolfinx/main/python/), [PETSc](https://petsc.org/main/manual/getting_started/), [WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config), [PETSc GPU roadmap](https://petsc.org/main/overview/gpu_roadmap/). Related audited [CSL.json-to-WordSource](https://github.com/MarcusFunt/CSL.json-to-WordSource/tree/65b88834f753c4b9799b1e879b2ab6ae01608cf7) (10 passed and build in prior audit, no actual Word import check), [Gcode-to-animation](https://github.com/MarcusFunt/Gcode-to-animation) (rendering, not integrated), [Statisk-System-Figur-Generering](https://github.com/MarcusFunt/Statisk-System-Figur-Generering) (figures, not calculation evidence), [Calibrate-3DP](https://github.com/MarcusFunt/Calibrate-3DP) (printer-profile experiments, not rig calibration). External sources listed in §§5, 6, 8, 9; verify current versions and source contents before use.

**Companion:** Read `01_Software_Development_Plan.md` for executable work packages and gate definitions, `03_SOP_Timeline_and_Milestones.pdf` for daily schedule, and `04_Development_Log.md` for the persistent decision/test ledger. This dossier records scientific context; the log records actual new evidence and decisions.


## 13. Revision C source recovery — 30 November 2026

The raw source issue described above has now been resolved for the newly supplied split ZIP. Eight numbered Markdown parts contain 209,886 bytes and 2,438 lines. They were preserved unchanged in revision C. Revision D corrects the working source and its navigation; the previous archive remains the original-byte reference. This condensed edition is no longer the sole available source. Use `Research_Dossier/00_Index.md` for navigation and `Research_Dossier/09_Full_Dossier_Review.md` for all 27 section assessments, concrete corrections DR-01–20 and the revised execution overlay. In particular, fenics-constitutive is source ID C01 in the original register, not C02 as listed in its executive evidence table. All inherited test executions remain inherited; revision D adds live source inspection and CI metadata readback, not a fresh test or physical measurement.

## 14. Revision D — live repository reconciliation

GitHub `main` was read back at `512a9130e66db0d55cd6c12a38194b8b0ed1d972`. The successful CI run 37127467518 has feature-head `ad6e2e5fad6ed812d662f6786a14319777f82bc7`. Source confirms two distinct verification files, the absolute-magnitude peak selection and the global corrected-strain monotonicity check; none was newly executed or fixed in this documentation revision. The stage limits remain 600 s, 2 CPUs and 4 GiB. Provenance is hashed/content-addressed; digital signatures are not demonstrated. The working full dossier now uses corrected C01, explicit P11/P13 source roles and portable split navigation. Revision C remains the historical record. The official deadlines and parallel lanes are unchanged.
