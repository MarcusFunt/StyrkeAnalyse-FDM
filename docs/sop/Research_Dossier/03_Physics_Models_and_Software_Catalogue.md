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

