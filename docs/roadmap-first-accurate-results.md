# Roadmap to the first accurate simulation results

> **Active overlay (Revision E/v1.3, 30 Nov 2026):** this is the original numerical research roadmap. Its model questions remain active through the separately assigned [computational research track](sop/Computational_Research_Track.md); its historical sequencing is not a mandatory agent checklist. Three-point bending constrains the physical SOP campaign, not computational research. The current documented baseline is b550adf; installed calibration and own data remain pending. Isotropic/orthotropic flexure and G-code-informed representations are P1 research, voxel/RVE references P2, advanced fracture/time-dependent research P3. The next verification assignment (Prompt A) does not implement new models. See [active plan](sop/01_Software_Development_Plan.md) and [state](sop/Current_Project_State.md). Historical evidence below remains historical.

This document defines what "accurate" has to mean before the word is usable and
lays out the shortest defensible path to a first validated prediction. The
inventory in §1.1–§1.3 is a historical snapshot of the baseline commit below;
the October implementation update records a historical GUI/mechanics state.
The reconciliation below establishes the current documented baseline.

It is written against commit `0269782` (branch `main`) and against the project's
source review (`Kilder – alle kilder med metoder`, 86 entries). Bracketed numbers
such as [17] refer to that list; §10 maps each milestone back to its sources.

## Historical documentation reconciliation — 2026-11-30 (before PR #15)

Remote main was read back at `512a9130e66db0d55cd6c12a38194b8b0ed1d972`. The [historical Verify run
37127467518](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/37127467518)
completed successfully at feature head `ad6e2e5fad6ed812d662f6786a14319777f82bc7`.
The formal isotropic stage supports rectangular and ASTM D638 Type I/IV/V
tensile models. `isotropic_fem_verification.py` generates solver evidence and
`verification.py` assesses gate metrics; both exist at the pinned baseline.
The solver's success or numerical verification does not prove physical strength
prediction. Own measurements, approved calibration records and independent
validation remain outstanding. Prior test totals are inherited, not rerun.

The current SOP execution plan is parallel rather than the sequential M0–M7
research ladder. See [the plan](sop/01_Software_Development_Plan.md), [dossier
index](sop/Research_Dossier/00_Index.md), [development log](sop/04_Development_Log.md)
and [timeline](sop/03_SOP_Timeline_and_Milestones.pdf). Stable recording/import,
correct reduction, and the experimental evidence path are independent of
optional modelling. Target essential software and rig readiness 4 December;
freeze software 9 December and evidence 10 December. The official deadline is
13 December 14:30 Copenhagen time. These dates are targets, not claims of
completion. The signed peak and global strain-monotonicity findings remain
visible in source, and durable scheduling is still planned.

## Historical implementation update — 2026-10-01 (PR #9 merged)

This branch adds an experimental tensile workflow, solver-independent
mechanics references, stage-provenance v2 for the formal reduction stage, a
digest-pinned DOLFINx development base, and the first G-code toolpath model. It
did not, at that point, establish the complete numerical M4 gate or an
experimental validation result. The subsequent M4 evidence is noted below;
physical validation is still pending. Historical status by roadmap milestone:

| Milestone | Historical status at the October update (including the subsequent M4 note) |
| --- | --- |
| M0 foundations | Versioned workspaces and `mm / N / MPa` mechanics references exist. Formal reduction and FEM Runs use stage-provenance v2 with image identity, lock/contract/artifact hashes, command, git state, resources, timestamps, and runtime versions. The DOLFINx base is digest-pinned. PR #9 exercises solver provenance through a real asynchronous FEM solve and replay in CI. |
| M1 analytical baselines | Tensile stress/strain and chord-modulus references plus three-point-bend nominal stress/strain/modulus functions have hand-calculated unit coverage. They are references, not a solver verification result. |
| M2 CLT | Plane-stress lamina transforms, ABD assembly, and effective laminate moduli are implemented with analytical fixtures. No FEM cross-check has run. |
| M3 experiment campaign | The desktop GUI imports tensile files, records campaign/configuration/specimen, test/print/sensor/compliance metadata and source provenance, and reduces one modulus per physical specimen. It reports mean, sample SD, CoV, valid `n`, and the roadmap `n ≥ 5`, `CoV ≤ 15%` readiness check. No physical campaign dataset is included. |
| M4 isotropic FEM gate | PR #9 adds the formal `fdm-l2-isotropic` Gmsh + DOLFINx tensile stage, immutable inputs, mesh/field/result artifacts, solver/material/BC metadata, and provenance. The `codex/m4-isotropic-verification` branch adds solver-generated P1/P2 convergence, uniform-stress patch, closed-form tensile agreement, and same-mesh CalculiX evidence, bound to image IDs and artifact hashes. Its local report passes for that exact model configuration; Verify CI now builds both solver images and retains the report bundle. Physical FEM-versus-experiment validation is still pending measurements. |
| M5 orthotropic | The five-constant transversely isotropic stiffness relation, maximum-stress index, and plane-stress Tsai–Wu reference are present. There is no orthotropic FEM adapter, calibrated strength data, CalculiX cross-check, or held-out prediction. `F12` remains an explicit caller-supplied assumption. |
| M6 fracture | The isotropic elastic `J ↔ K` conversion and a bilinear cohesive traction envelope are analytical helpers only. There is no domain-integral implementation, DCB calibration record, cohesive solver, phase-field model, or fracture validation. |
| M7 G-code fields | The first data layer is implemented: `parse_toolpath(bytes)` hashes exact source bytes and emits immutable millimetre-based linear moves, extrusion, direction, raster angle, and deposition bounds. Curves and unsupported transforms fail explicitly. Specimen registration, mesh mapping, bead/porosity inference, local material fields, and FEM integration are not implemented. |

At that October update the browser GUI had a focused FEM setup page for the
rectangular isotropic tensile stage; the later ASTM merge expanded the geometry
presets as described in the current status above. It submits an asynchronous Run and, on success, shows
scalar outputs, an interactive boundary-field preview, exact mesh/full-field
downloads, and solver provenance. The page labels Run execution, M4 verification,
and experimental validation separately: a successful Run is not a passing M4
gate, and neither the FEM result nor five-specimen campaign readiness establishes
experimental validation. The specimen workflow remains tensile-only and records
metadata for later test types.

For the existing open-source implementations behind most of these milestones —
what each one contains, its licence, and a planning estimate of the work to
adopt it — see `reference-implementations.md`. The candidates span several
incompatible FEniCS/DOLFINx versions; reproduce them in pinned environments;
`execution-environments.md` covers that split and the data contract between
stages.

---

## 1. Where the implementation actually stands

### 1.1 What existed at the audited baseline commit

At the audited commit, the repository contained a **reproducible environment and
nothing else**. That was an honest state for the baseline; it is not the current
branch state summarized above.

| Area | Status |
| --- | --- |
| Container image (DOLFINx + PETSc + MPI, CalculiX, Gmsh) | Implemented |
| `uv.lock` dependency pinning | Implemented |
| Compose + Dev Container for Windows/WSL2 | Implemented |
| `scripts/verify-environment.sh` (import + CLI smoke check) | Implemented |
| Python package `fdm_strength` | Two commands, no physics |
| Toolpath parsing, meshing, material mapping, solvers, calibration, validation | **Not started** |

At that point, the whole of `src/fdm_strength` was 25 lines:

- `__init__.py` — a version string.
- `cli.py` — `info`, which prints a banner, and `inspect`, which prints a path and
  a file size. Neither touches the problem domain.

`tests/test_smoke.py` asserts that `__version__ == "0.1.0"` and that the banner
contains the project name. These tests cannot fail for any reason connected to
correctness of a result.

### 1.2 The declared-but-unused surface

Every scientific dependency in `pyproject.toml` is currently unreferenced by the
package. A grep across `src/` finds zero imports of `gcodeparser`, `pynitefea`,
`trimesh`, `meshio`, `polars`, `pyarrow`, `pydantic`, `pyvista` or `scipy`.
They appear only inside `scripts/verify-environment.sh`, which imports them to
prove the image built.

The source review reaches the same conclusion about one of them independently:
PyNite is a frame/truss solver and is "for groft til realistisk bead-level
fracture" [57]. It is useful only as the classical beam cross-check in M1, and
should not be planned into any later milestone.

### 1.3 Baseline defects and their current status

These findings describe the audited baseline. Their current status is recorded
below so baseline observations are not mistaken for the implementation today.

1. **DOLFINx base image pinning is fixed; solver-run provenance remains open.**
   Compose and the development Dockerfile default to the official
   `v0.11.0` image pinned by digest, and the Dockerfile rejects a floating
   `DOLFINX_IMAGE`. The digest and lock hash are recorded as image labels.
   This pins the base runtime but does not establish a formal solver image or
   an M4 result; those still need a built image ID, solver version, and evidence.

2. **Fixed: mechanics units are declared.** `fdm_strength.units` defines
   `mm / N / MPa` and the conversion from density in `kg/m³` to `tonne/mm³`.

3. **Fixed: `.gitignore` preserves reference data.**
   The broad CSV, Parquet, and mesh ignores now have negations for
   `data/reference/` and `tests/data/`.

4. **Fixed: `inspect` reports SHA-256.** It now reports both input byte count
   and the hash of the exact bytes read.

5. **Improved: solver verification is still separate.** The current suite
   covers data models, reductions, and analytical mechanics. It does not prove
   that a FEM solver is implemented or verified; M4 remains the required gate.

---

## 2. What the source base settles, and what it leaves to you

The 86-entry review is not background reading; it constrains the plan. Five
things in it change what should be built, and in what order.

### 2.1 The question is fracture, not stiffness

The bulk of the core sources target crack initiation, crack path and peak load —
XFEM [9][20][27], phase-field [18][66][67], cohesive zone [38][79], J-integral
[62][63], mixed-mode [19], interlayer DCB [65]. A model that predicts stiffness
well and says nothing about where the part breaks does not answer the SOP's
question. The milestone ladder below therefore ends in a fracture tier, and the
coupon campaign has to produce fracture parameters, not just elastic constants.

### 2.2 The methods table already fixes the ladder

The review's own overview assigns each method a role: classical statics as
baseline; orthotropic elasticity + CLT as "hovedmodel nr. 2"; Tsai–Wu as "god
første anisotrope brudmodel"; CZM "meget relevant til interlayer brud"; XFEM
"god avanceret sammenligning"; phase-field "bedst som avanceret benchmark";
RVE/homogenisation as the intermediate step; G-code/voxel reconstruction as "et
af de mest interessante projektspecifikke spor". This roadmap follows that
ordering rather than inventing a different one.

### 2.3 CLT is a cheap, strong baseline that the current plan omitted

Classical laminate theory applied to raster layers is reported at roughly **1.5 %
mean relative error for tensile modulus** [42], with the same approach used in
[1][3][64]. That is a better stiffness baseline than an isotropic 3D FEM, it
needs no mesh, and it runs in milliseconds. It belongs between the analytical
statics and the 3D solver, not after them — see M2.

### 2.4 Composite strength theory has documented limits here

Tsai–Wu is the standard first anisotropic criterion [76] and is used in FDM work
[1][29], but the review deliberately includes counter-evidence: composite
strength theory has documented limitations for ultimate strength of layered 3D
printing polymers [39], and mechanism-based damage work shows where simple
criteria stop being sufficient [29]. Plan Tsai–Wu as a baseline whose failure is
itself a result, not as the target model. The honest framing for the SOP is:
*how far does a failure index get you, and where does it break down?*

### 2.5 Geometric detail is a hypothesis, not an improvement

The most important methodological warning in the review is [37]: more geometric
detail does not automatically give better prediction, and the methods table
repeats it — "geometrisk detalje hjælper kun hvis materialemodellen også er
god". [70] supports the other side, showing bead shape and inter-bead voids
matter at part scale. **This is the project's actual research question**, so M6
must be run as a controlled comparison (same specimen, same material model,
CAD geometry vs G-code-derived fields) and not as an assumed upgrade.

---

## 3. What "accurate" has to mean

A simulation result is not accurate or inaccurate in isolation; it is accurate
*relative to a measurement, within a stated tolerance, on a quantity you named in
advance*. Three things must be fixed before the word is usable.

### 3.1 Separate verification from validation

These fail for different reasons and are fixed by different work.

- **Verification** — *are the equations solved correctly?* Compared against exact
  solutions, convergence rates and an independent solver. No experimental data
  involved. A verification failure is a bug.
- **Validation** — *are they the correct equations for this material?* Compared
  against measurements, with uncertainty on both sides. A validation failure is a
  modelling or calibration error.

Running validation before verification passes is the classic failure mode: you
tune material constants to absorb a discretisation error, get agreement on the
calibration geometry, and then the model fails on anything else. **Do not claim validated numerical predictions until the applicable M4 checks
pass for the exact model and image configuration.** Experimental collection
and conventional strength analysis may proceed independently.

### 3.2 Name the quantities of interest up front

Commit to these before the first comparison, so the target cannot move:

| QoI | Where it comes from | Proposed target |
| --- | --- | --- |
| Elastic modulus (loading direction) | Chord slope, strain 0.0005–0.0025 | within ±5 % of coupon mean |
| Stiffness of the structural test (F/δ) | Linear region slope | within ±10 % |
| Peak force at failure | Max of the F–δ curve | within ±15 % (isotropic), ±10 % (orthotropic) |
| Failure location / crack path | Photograph, or DIC strain field | correct region and orientation |
| Full-field strain (if DIC is available) | DIC vs FE strain field | qualitative agreement, RMS reported |

The peak-force targets are deliberately looser than the stiffness targets.
Stiffness is a volume average and predicts well; strength is governed by the
worst defect in the specimen and predicts badly. A model that hits peak force to
±5 % on FDM parts is more likely over-fitted than good.

Crack path is a first-class QoI because the fracture sources treat it as one
[9][18][62] — a model can get peak load right and the crack in the wrong place,
and that must be reported rather than hidden.

### 3.3 You cannot be more accurate than your scatter

FDM coupons routinely show a coefficient of variation of 5–15 % in strength
between nominally identical prints. A ±10 % accuracy claim against a single
specimen is meaningless. Therefore:

- **n ≥ 5** specimens per configuration, always.
- Report mean ± standard deviation, and the CoV alongside every target.
- The acceptance criterion is *the prediction falls within the experimental
  scatter band*, not *the prediction matches specimen #3*.

If measured CoV exceeds ~15 %, stop and fix the printing process before doing any
more modelling work. No constitutive model recovers from an uncontrolled process.

[36] is the method reference for doing this properly: parameter identification
with explicit uncertainty quantification and an independent validation step.
Identified constants should carry an uncertainty, and that uncertainty should be
propagated into the prediction band rather than quoted as a single number.

---

## 4. The FDM-specific traps

These are the reasons an otherwise correct FEM gives wrong answers on printed
parts. Each one needs an explicit decision recorded in the material profile.

1. **Interlayer strength is the governing weakness.** Z-direction (upright print)
   tensile strength is commonly 30–60 % of in-plane strength, and it fails
   brittle. A model calibrated only on flat-printed XY coupons will overpredict
   any part loaded across layers. **A Z-oriented coupon is not optional**, and
   [65] shows the interlayer interface deserves its own fracture test (DCB),
   not just a strength number.

2. **Voids: decide where porosity lives, once.** Inter-bead voids can be
   represented in the *geometry* (reduced effective cross-section) or in the
   *stiffness* (knocked-down moduli), never both. Double-counting is easy and
   produces a model that is ~15 % too compliant for no visible reason. The
   recommendation: keep nominal CAD geometry, put all porosity into the
   calibrated moduli, and always divide measured force by the **measured**
   specimen cross-section when reducing experimental data. [70] is the reference
   for when this assumption starts to cost you accuracy.

3. **Machine compliance and grip slip.** Crosshead displacement includes load
   frame stretch and specimen slip in the grips. Using it as specimen strain
   underestimates modulus by 10–30 % — which then propagates into every
   subsequent "validated" prediction. Use a clip-on extensometer or DIC
   [82][31][63]; if neither is available, characterise the frame compliance with
   a stiff steel dummy and subtract it, and record that you did. If the rig is
   self-built [53], this correction is mandatory, not optional.

4. **The slicer profile is part of the material.** Layer height, extrusion width,
   nozzle and bed temperature, print speed, cooling, and infill pattern all move
   the moduli [13]. Any change to the profile invalidates the calibration. Hash
   the profile file and store the hash in the material profile.

5. **Raster angle must be recorded per specimen**, and ideally controlled
   directly rather than inferred from the slicer. [16] and SciSlice [61] exist
   precisely for this; OrcaSlicer/PrusaSlicer [59][60] are acceptable if the
   profile and version are pinned and archived.

6. **Seams, first layer and brim** are stress concentrations the homogenised
   model does not know about. If failures cluster at the seam, that is a signal
   the model cannot yet be expected to place failure correctly.

7. **Environment.** PLA creeps at modest temperature and anneals. Record ambient
   temperature and humidity, and the time between printing and testing.

8. **Manufacturer data is a sanity check, not calibration.** The PolyLite PLA
   datasheet [51] has XY and Z tensile numbers and is useful to confirm your own
   values are in the right range. It is a producer source, not independent
   evidence, and cannot substitute for coupons printed on your machine.

---

## 5. Historical simulation research critical path (not SOP execution)

Milestones are ordered by dependency. Each has an explicit gate — do not start
the next milestone until the gate is green.

### M0 — Foundations: units, schema, provenance *(no solver)*

**Build**

- `fdm_strength/units.py` — a single declared convention plus named constants.
  Recommendation: **mm, N, MPa, tonne** (so density is in t/mm³). It keeps
  specimen dimensions and stresses in human-readable magnitudes and matches
  CalculiX practice. Whatever you choose, make conversions explicit at the
  boundaries and never inside the solver layer.
- `fdm_strength/schema.py` — pydantic models for `Specimen`, `MaterialProfile`,
  `PrintProfile`, `TestRun`, `ToolpathModel`, `SimulationResult`, each carrying a
  `schema_version`. These are not an internal convenience: because stages run in
  separate containers, they are the published interface between processes.
  Getting them right is cheap now and expensive in M5.
- `fdm_strength/provenance.py` — a record capturing, at minimum:
  git commit and dirty flag; **the image digest of every stage that ran**; hash
  of `uv.lock`; SHA-256 of every input (STL, G-code, slicer profile,
  experimental data file); mesh parameters and mesh hash; material profile id
  and hash; solver name and version; MPI rank count and thread counts;
  boundary-condition set id; timestamp; hash of the result file.
  Because the pipeline runs as a chain of single-purpose containers, this is a
  list of stages rather than one record — see `execution-environments.md` §4.
- Keep `DOLFINX_IMAGE` pinned to a digest in `.env` and retain it in the image
  labels and each formal solver stage's provenance.
- Fix the `.gitignore` negations and make `inspect` emit a SHA-256.

**Gate**
Every stage in an actual FEM run emits a complete record tied to the resolved
image ID, immutable contract, lock hash, input/output bytes, solver version,
mesh parameters/hash, material profile, boundary-condition set, resource
allocation, and timestamps. A deliberately modified input changes its recorded
hash, and `fdm-strength provenance --run <uuid> --data-root <dir>` resolves the
stored stage manifests. Existing v1 Run records remain readable. The current v2
implementation covers the formal experimental-reduction stage and defines the
solver metadata fields, but no FEM stage has yet run; this gate is therefore
still open.

### M1 — Analytical baselines *(the oracle for everything after)*

**Build** `fdm_strength/analytical.py`:

- Uniaxial tension: `σ = F/A`, `ε = δ/L₀`, chord modulus over ε ∈ [0.0005, 0.0025]
  (ISO 527 [50] / ASTM D638 [46]), with an explicit machine-compliance
  correction term.
- Three-point bend (ISO 178 [49] / ASTM D790 [48], span-to-depth 16:1):
  `σ_f = 3FL / (2bh²)`, `ε_f = 6δh / L²`, `E_f = L³m / (4bh³)` where `m` is the
  force–deflection slope.
- Optionally the `pynitefea` beam cross-check for the bend case — its only role
  in the project [57].

**Gate**
Unit tests against hand-computed values for a known geometry, to 1e-12. These
functions become the reference the FEM is verified against — they must be
trustworthy before anything else leans on them.

### M2 — Classical laminate theory *(high value per hour)*

**Build** `fdm_strength/clt.py`: each raster layer as an orthotropic lamina,
stacked into an ABD matrix, giving laminate in-plane and flexural moduli for an
arbitrary raster sequence.

This is the cheapest model in the whole ladder that captures anisotropy, it is
the review's "hovedmodel nr. 2", and [42] reports ~1.5 % mean relative error on
tensile modulus. It also gives you a second independent stiffness prediction to
check the 3D FEM against before any experiment is involved.

**Gate**
A unidirectional laminate reproduces the input lamina constants exactly; a
symmetric cross-ply reproduces hand-computed ABD terms; CLT and the M4 3D FEM
agree on in-plane laminate modulus to within 1 % for the same constants.

### M3 — Experimental campaign *(the schedule driver — start immediately)*

You cannot validate a simulation before you have material data measured on *your*
printer with *your* profile. Published PLA moduli span roughly 2.5–3.9 GPa; any
of them is a guess for your machine, and a guessed modulus makes a "validated"
model meaningless.

**Design the whole matrix before printing anything, and print it in one batch
with spares.** Process drift between batches [13] makes specimens from different
sessions non-comparable, and a reprint costs weeks.

**Which test you need is decided by how far up the ladder you intend to go:**

| Specimen | Standard | Raster / orientation | Yields | Needed for |
| --- | --- | --- | --- | --- |
| A — tensile | ISO 527-2 [50] / D638 [46] | 0° | `E1`, `ν12`, `X_t` | CLT, orthotropic FE |
| B — tensile | ISO 527-2 / D638 | 90° | `E2`, `Y_t` | CLT, orthotropic FE |
| C — tensile | D3518-style ±45° | ±45° | `G12`, `S` | CLT, orthotropic FE |
| D — tensile | ISO 527-2 / D638 | upright (Z) | interlayer `E3`, `Z_t` | any cross-layer load |
| E — bend | ISO 178 [49] / D790 [48] | raster **not** in A–D | held-back validation | M5 blind test |
| F — notched | ASTM D5045 [45] (SENB or CT) | ≥2 orientations | `K_Ic` / `J_Ic` | LEFM, J-integral, phase-field |
| G — DCB | ASTM D5528 [84] | interlayer | Mode-I `G_Ic`, interface strength | cohesive zone model |
| H — mixed mode | D6671 [85] / D7905 [86] | interlayer | mixed-mode envelope | **only** if M6 goes mixed-mode |

n ≥ 5 for every row. A–E are the minimum for the elastic and failure-index
tiers; F and G are what make the fracture tier possible at all. H is explicitly
optional and should be dropped unless time allows.

Two caveats the sources raise about their own standards, which belong in the
SOP's method criticism:

- D5045's plane-strain/LEFM validity requirements are hard to satisfy in small
  FDM specimens [45]; check the size criteria and report honestly if `K_Q` does
  not qualify as a valid `K_Ic`. This is also why J-integral [73] is the more
  defensible route when PLA shows plasticity.
- D5528/D6671/D7905 are written for fibre-reinforced composite laminates
  [84][85][86]. Applying them to FDM interlayer interfaces is reasonable and is
  done in the literature [65], but the deviation must be stated as an adapted
  method, not presented as standard compliance.

**Build** `fdm_strength/experiment.py`: load raw rig output (CSV/Parquet) into
the `TestRun` schema, apply compliance correction, extract chord modulus, peak
force, failure strain, and — for F/G — compliance-calibration fracture energy;
emit per-configuration mean/SD/CoV.

**Gate**
CoV ≤ 15 % per configuration; compliance correction applied and documented;
reduced data written to a hashed Parquet with a provenance record attached.

### M4 — Isotropic 3D FEM baseline *(first point where "accurate" is meaningful)*

**Build**

- `fdm_strength/mesh.py` — Gmsh parametric specimen geometry (do not start from
  STL; a parametric bar removes an entire class of geometry ambiguity) with
  controllable characteristic length.
- `fdm_strength/solvers/dolfinx_linear.py` — small-strain linear elasticity,
  isotropic, with boundary conditions that actually represent the rig: model the
  grip as a clamped face over the true grip length, not a point constraint, and
  apply load as a traction over the gripped area.

**Use P2 (quadratic) tetrahedra for the bending model.** Linear tets are
excessively stiff in bending and will make a three-point-bend prediction wrong by
a large factor while converging smoothly and looking entirely healthy. This is
the highest-probability silent error in the whole plan.

**Verification gate — all four must pass, before any experimental comparison:**

1. **Manufactured solution / convergence study.** L2 displacement error converges
   at O(h²) for P1 and O(h³) for P2 under uniform refinement. A wrong rate means
   a bug in the weak form, BCs or quadrature.
2. **Uniform stress patch test.** A prismatic bar under end traction reproduces
   `σ = F/A` to ~1e-12 relative, everywhere.
3. **Against M1 and M2.** Tensile stiffness within 0.1 % of the analytical bar;
   three-point-bend stiffness within 1 % of beam theory with shear correction;
   in-plane laminate modulus within 1 % of CLT for identical constants.
4. **CalculiX cross-check** [52]. Export the same mesh (C3D10), same BCs, same
   isotropic constants; peak displacement agrees within 0.5 %. This catches
   errors that both of your own implementations would share.

**Validation** Only now: compare to the M3 tensile and bend data. Keep this arm
in the final comparison rather than discarding it — [6] found isotropic FE
performs surprisingly well in the elastic range, and that result is part of the
SOP's answer about how much fidelity actually buys you.

### M5 — Orthotropic FEM + failure index *(the first genuinely new result)*

**Build**

- Constitutive model: full orthotropy needs 9 constants, which you do not have.
  Use the standard transversely-isotropic reduction about the raster direction —
  `E2 = E3`, `G12 = G13`, `ν12 = ν13`, `G23 = E2 / (2(1 + ν23))` — giving five
  independent constants `E1, E2, ν12, ν23, G12`, all measured in M3. This matches
  the orthotropic characterisation practice in [3][4][14][35].
- A per-element local material frame aligned with the raster direction.
- Failure post-processing, in this order:
  1. **Maximum stress** (`σ1/X`, `σ2/Y`, `τ12/S`) first — less smooth than a
     quadratic surface but it tells you *which* mode is critical, which is what
     you need while debugging.
  2. **Tsai–Wu** [76] as the review's "første anisotrope brudmodel". Note that
     the interaction coefficient `F12` is not directly measurable from A–D and
     is normally assumed; record the assumption.
  3. Report where the index **fails**, citing [39] and [29]. A documented
     breakdown is a result, not a defect in the work.

CalculiX supports orthotropic elasticity and local orientations directly, so
the cross-check from M4 extends to this milestone unchanged. With measured
engineering constants, use `*ELASTIC, TYPE=ENGINEERING CONSTANTS` — nine values
in the order `E1, E2, E3, nu12, nu13, nu23, G12, G13` on the first line and
`G23` on the second — together with `*ORIENTATION` for the per-element raster
frame. (`TYPE=ORTHOTROPIC` takes the nine stiffness-matrix terms instead, which
is the less convenient input here.) Strecs3D's `MaterialSetter.cpp` is a working
reference for the card; see `reference-implementations.md` §3bis.

**Gate — and this is the one that matters:**

Reproducing coupons A–D is a *consistency check*, not validation — those coupons
set the constants, so agreement is arithmetic, not evidence. The real gate is a
**blind prediction**: predict stiffness, peak force and failure location for the
held-back bend bars (row E) from M3 *and write the prediction down before
unblinding the measurements*.

**A blind prediction landing inside the experimental scatter band is your first
accurate simulation result.** Everything before it is infrastructure, and
everything after it is refinement.

### M6 — Fracture tier *(only after M5 validates)*

This is where the SOP's central question gets answered, and where the toolchain
constrains the choice — see §6. Ordered by cost:

1. **LEFM / J-integral post-processing** [71][72][73]. Compute `K` or `J` on the
   M5 orthotropic model for the notched F specimens, compare against measured
   `K_Ic`/`J_Ic`. No new solver machinery — a domain-integral post-process on a
   model you already have. Start here. [62] and [63] are the FDM-side
   references, and [63] is the workflow to copy if DIC is available.
2. **Cohesive zone at the interlayer interface** [79][38]. Insert a
   traction–separation law at layer interfaces, calibrated from the DCB data
   (row G). This is the physically natural model for FDM's known weak plane and
   the review rates it "meget relevant". [79] is specifically the reference for
   handling mesh-size effects, which is the practical failure mode here.
3. **Phase-field fracture** [80][81], with FDM validation from [18][66] and the
   parameter-identification method from [67]. Highest fidelity for crack path
   and branching, highest parameter cost (`G_c`, length scale `l_c`, and their
   identification).
4. **XFEM** [78][9][20] — treat as a literature comparison rather than an
   implementation target; see §6.

**Gate** Predicted crack path and peak load on a notched specimen that was not
used for calibration, against photographs or DIC fields.

### M7 — G-code-informed local fields *(the project-specific contribution)*

`gcodeparser` → normalised `ToolpathModel` → per-element raster orientation and
local porosity → spatially varying stiffness tensor. Closest prior work is
[30] and [26]; [10] is the voxel route.

**Run this as a controlled experiment, not an upgrade.** Per §2.5, the claim
under test is whether G-code-derived fields beat CAD-plus-homogenised-constants.
So: same specimen, same material model, same solver, same mesh density — only
the material field differs. Validate on a geometry where the toolpath genuinely
varies through the part (a curved or notched specimen), because on a straight bar
this degenerates to M5 and cannot show a difference either way.

A negative result here is publishable within the SOP and is directly supported by
[37]. Per the README, defer `pyGCodeDecode` [54] until timing-aware boundary
conditions are actually needed; `gcodeparser` is enough for geometry and
orientation.

---

## 6. What this toolchain can and cannot do

The solver stack constrains the fracture tier, and it is better to know now.

| Method | DOLFINx | CalculiX | Verdict |
| --- | --- | --- | --- |
| Orthotropic linear elasticity | Yes | Yes (`*ELASTIC, TYPE=ORTHOTROPIC`) | Both — use as cross-check |
| Failure index post-processing | Yes | Yes | Trivial either way |
| J-integral / domain integral | Yes (write the domain integral) | Limited | DOLFINx |
| Cohesive zone | Possible, needs interface elements or a mixed formulation | Limited cohesive support | Moderate work either way |
| Phase-field fracture | **Natural fit** — a coupled two-field variational problem, exactly what DOLFINx is for; Miehe's operator split [81] maps onto a staggered solve | No | DOLFINx |
| XFEM | Impractical — enrichment machinery DOLFINx does not provide | No | Use as literature comparison [9][20], or another platform |

The non-obvious consequence: **phase-field is easier in this repository than
XFEM**, which inverts the usual assumption that phase-field is the more advanced
option. The XFEM results in [9][20][27][64] should be cited as comparison, not
reimplemented. If phase-field in DOLFINx stalls, MOOSE [58] has it natively and
is the documented fallback — the review calls it overkill for the main SOP, which
is fair, but it is the right escape hatch for one benchmark case.

---

## 7. Test strategy

Replace the current tautological suite with three tiers, separated by pytest
markers so the fast tier stays usable:

- **`unit`** (milliseconds, no solver) — schema round-trips, unit conversions,
  analytical formulas against hand-computed values, CLT against hand-computed
  ABD terms, experimental-reduction logic against synthetic curves with known
  slope.
- **`verification`** (marked, needs DOLFINx/CalculiX) — convergence rates, patch
  test, analytical agreement, CLT-vs-FEM agreement, cross-solver agreement.
  These are the tests that would actually have caught a P1-tet bending error.
- **`validation`** (marked, needs data) — comparison against committed reduced
  coupon data with the tolerance bands from §3.2. Skipped when data is absent so
  the suite stays green on a clean checkout.

Extend `scripts/verify-environment.sh` to run `unit` always and `verification`
when the solver stack is present. Add CI that runs at least the `unit` tier.

---

## 8. Definition of done for the first accurate result

All of the following, together:

- [ ] Container pinned by digest; a provenance record exists for the run and its
      hashes resolve.
- [ ] All four applicable M4 verification gates pass on the pinned numerical
      configuration and are recorded in the run artefacts (a historical CI pass
      does not establish verification of a changed build).
- [ ] Material constants come from measured coupons on the same printer and
      profile, with CoV ≤ 15 % and n ≥ 5, and carry an identified uncertainty [36].
- [ ] A prediction was written down **before** the comparison data was unblinded.
- [ ] The predicted stiffness and peak force fall inside the experimental scatter
      band, and the predicted failure region matches observation.
- [ ] Re-running from the recorded provenance on a clean checkout reproduces the
      numbers.

Anything short of this is a preliminary number, and should be labelled as one in
the SOP.

---

## 9. Sequencing

The software milestones are mostly serial; the physical campaign is not, and it
is the schedule driver.

```text
M0 foundations ──┐
M1 analytical  ──┼──► M4 isotropic FEM ──► M5 orthotropic ──► M6 fracture ──► M7 G-code
M2 CLT         ──┤         ▲                     ▲               ▲              ▲
                 │         │                     │               │              │
M3 print + test ─┴─────────┴─────────────────────┴───────────────┴──────────────┘
   A–E elastic/strength coupons · F notched · G DCB interlayer
   (start immediately — printing and testing dominates elapsed time)
```

M0–M2 are a few days of focused work. The M3 campaign — eight configurations at
n ≥ 5, printed in one batch with spares, plus testing — is weeks, and any process
problem found during testing sends you back to its start. Begin printing on day
one, and do not begin M6 planning until you know whether rows F and G are
actually feasible on the available rig [53].

---

## 10. Source map

Where each part of the plan comes from. Numbers refer to
`Kilder – alle kilder med metoder`.

| Roadmap element | Sources |
| --- | --- |
| Orthotropic constants, characterisation method | [3][4][7][12][14][32][34][35][36] |
| CLT as stiffness baseline | [1][3][42][64] |
| Isotropic FE surprisingly adequate in elastic range | [6] |
| Process parameters affect properties; profile is part of the material | [13][16] |
| Tsai–Wu and its FDM use | [76][1][29] |
| Documented limits of composite strength theory | [39][29] |
| Hashin damage / separate failure modes | [77][31] |
| Anisotropic plasticity if PLA yields visibly | [74][4][11] |
| LEFM, J-integral | [71][72][73][45][47][62][63] |
| Cohesive zone, mesh-size handling | [79][38][65] |
| Interlayer Mode-I fracture (DCB) | [65][84] |
| Mixed mode (optional) | [19][85][86] |
| Phase-field fracture, parameter identification | [80][81][18][66][67][69] |
| XFEM (comparison only) | [78][9][20][27][64] |
| RVE / homogenisation as intermediate step | [75][8][22][32][33][34][12] |
| Multiscale / defect-aware models | [5][70] |
| G-code / voxel reconstruction | [30][26][10][61][54] |
| Geometric detail is not automatically better | [37][70] |
| DIC as field-level validation | [82][31][63][28][41] |
| Uncertainty quantification in calibration | [36] |
| Tensile / flexural standards | [46][48][49][50] |
| Fracture standards | [45][47][84][85][86] |
| Tooling | [52][55][56][57][58][59][60][61][53] |
| Material datasheet (sanity check only) | [51] |
| Reviews for orientation and primary-source discovery | [43][44] |
| ML comparison arm (only with enough data) | [40][44] |

---

## 11. Historical proposed next commits (not current assignments)

The `codex/m4-isotropic-verification` branch now implements the solver-generated
four-gate evidence bundle and connects it to Verify CI. After that branch is
reviewed and integrated, the next pre-rig work is:

1. Add three-point bending with an explicitly tested higher-order element.
   Document mesh sensitivity and keep it as held-out validation geometry until
   its own solver verification passes.
2. Freeze the raw rig run and immutable calibration-record schema before the
   firmware output contract is finalized; rehearse normal ingestion with
   synthetic files.
3. Implement orthotropic FEM with explicit material axes and failure criteria,
   then verify it against analytical cases and CalculiX.
4. Generate synthetic tensile campaigns and validate material fitting, frozen
   profiles, and blind prediction/unblinding end-to-end.
5. Extend the existing toolpath model through specimen registration and local
   element orientation mapping after homogeneous orthotropic FEM works.
6. Add the FEM GUI after the solver interface stabilizes, with field viewing,
   scalar results, artifacts/provenance, and separate replicate-readiness,
   solver-verification, and model-validation states.

The GUI solver workflow follows the stable, verified solver interface. Keep
replicate readiness, solver verification, and model validation as separate
states. In parallel, finalise the M3 specimen matrix and print it when the rig
schedule permits.
