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

