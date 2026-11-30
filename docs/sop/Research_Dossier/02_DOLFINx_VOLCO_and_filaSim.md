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

