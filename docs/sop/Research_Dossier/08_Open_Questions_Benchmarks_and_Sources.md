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
