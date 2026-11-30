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

