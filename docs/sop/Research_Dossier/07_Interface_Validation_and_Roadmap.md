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

