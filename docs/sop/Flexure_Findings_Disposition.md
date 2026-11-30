# Flexure readiness findings disposition

> **Evidence status:** this ledger records implementation and earlier synthetic checks, not a fresh independent 52-item verification. During the next explicitly assigned verification pass, account for each finding individually with independent evidence or a blocked/deferred/not-implemented reason. Physical gates remain due; no current machine data. See [prepared prompt](Codex_Pre_Hardware_Verification_Prompt.md) and [current state](Current_Project_State.md).

The ledger follows the 52 pre-implementation findings. **Implemented** means the branch supplies the software or documented procedure. **Lab evidence due** means the procedure is in place and a real observation, calibration or approval is outstanding. Synthetic data are labelled in the fixture and derived outputs.

The [review follow-up](04_Development_Log.md#evt-20261130-flexreview-001--flexure-eligibility-and-portable-evidence) tightens P04 and V02–V04 with a pre-break chord, independently sampled interior point, force-range checks at measured anchors and complete peak evidence. S02, C09 and V07 use declared orientation pairs, matched setup and portable specimen bundles. S06 and V06 freeze and verify the holdout setup. The [active plan](01_Software_Development_Plan.md) addresses P01. The [pilot mapping procedure](Flexure_Pilot.md#map-the-native-export) prepares C05 and V08 for the first exports. Lab evidence remains pending for method approval, installed calibration, physical measurements, equipment access and optional holdout data.

| ID | Disposition |
| --- | --- |
| P01 | Implemented. The flexure-only critical path supersedes the tensile-first execution plan in the living log and workflow. |
| P02 | Implemented. Dense orientation comparison is primary. Independent sparse prediction is optional and scoped to the tested orientation(s). |
| P03 | Lab evidence due. Versioned dense, sparse and spare-span profiles defined. The lab confirms edition, rate, setup and deviations. |
| P04 | Implemented. Distinct observed peak, eligible strength, recorded break, conventional deflection and stop reason. |
| P05 | Implemented. Tare, contact, deflection origin and optional documented toe correction have distinct fields and source evidence. |
| P06 | Lab evidence due. Configurable native CSV adapter and synthetic tests are available. Obtain a representative unmodified machine export. |
| P07 | Implemented. Force-only mode retains documented break force, moment and stress. A physical break record is due where this path is used. |
| P08 | Lab evidence due. Installed displacement accuracy and verified force range are explicit reduction gates. |
| P09 | Implemented. Primary Benwood comparison, grade, rates, conditioning and example printed and moulded rows recorded in the protocol. |
| P10 | Implemented. Specimen, print batch, raw acquisition and processing IDs, exact source bytes and digest, protocol and calibration references. |
| P11 | Implemented. Single pure reducer shared through the standalone CLI and formal stage. |
| P12 | Lab evidence due. Early supervised pilot and approved fallback gate documented. Access requires a confirmed appointment. |
| S01 | Implemented. Independent beam reactions, shear, moment and deflection functions and numerical checks. |
| S02 | Implemented. Gross geometry, different force/moment/stress metrics and material failure location, mode and evidence stored. |
| S03 | Implemented. Nominal stress distinguished from applied load and elastic-only prediction. Formal standard claims require the lab method. |
| S04 | Implemented. Freeze stage predeclares rigidity error per specimen and optional matched force levels. |
| S05 | Implemented. Core envelope, bounded infill fraction and limiting cases verified. |
| S06 | Implemented. Apparent dense modulus and measured rigidities stay separate from the shell/core and dense-outline predictions. |
| S07 | Lab evidence due if selected. Worked leverage check, actual slicer inspection reference and optional holdout geometry contract provided. |
| S08 | Implemented as optional diagnostic. Rank, conditioning, residuals and estimate signs retained. Independent configurations are needed to make a physical fit. |
| S09 | Implemented as optional diagnostic. Three distinct spans and residual check. Independent installed fixture calibration is due if selected. |
| S10 | Implemented. Directional hypothesis and failure-photo interpretation recorded. |
| M01 | Lab evidence due. Actual geometry reduction, measurement positions and instrument record defined. |
| M02 | Lab evidence due. Coupon coordinates and loading-face convention defined. Obtain each orientation's photo and setup record. |
| M03 | Lab evidence due. Retain recipe hash, midspan previews, specimen geometry and mass. |
| M04 | Lab evidence due. Matched print blocks and randomized or alternating order established as targets. Reporting separates specimen and batch counts. |
| M05 | Lab evidence due. Low-end and upper force calibration checks, drift and independently approved limits included in the pilot sheet. |
| M06 | Lab evidence due. Resolution and installed change accuracy separated and checked against the chord budget. |
| M07 | Lab evidence due. Support-relative direct sensing, calibrated crosshead and force-only choices documented and handled independently. |
| M08 | Lab evidence due. Effective rates, filters, time alignment, dropouts and instrument peak reference are recorded as acquisition evidence. |
| M09 | Lab evidence due. Fixture radius, measured spacing and overhang checks specified. The longer spare-beam case has its own profile. |
| M10 | Lab evidence due. Load envelope treated as sizing arithmetic. Actual apparatus limits and usable travel require the lab. |
| C01 | Implemented. Dedicated CLI, browser route and formal worker operation. |
| C02 | Implemented. Explicit span, measured depth and flexural kind; tensile-only parameters are rejected. |
| C03 | Implemented. Zero-force trace and nominal stress supported, geometry stays strictly positive. |
| C04 | Implemented. Signed peaks and bounded chord in flexure, plus regressions for the two inherited tensile defects. |
| C05 | Implemented. Explicit preamble, encoding, delimiter, decimals, physical rows and chronology. The browser uses the backend trace. Machine-specific mapping awaits the export. |
| C06 | Implemented. Explicit compression signs and units; direct and crosshead channels remain separate. |
| C07 | Implemented. Versioned flexural evidence and formal Run artifacts, with separate legacy v2/v3 workspace workflow. |
| C08 | Implemented. Runner validates parameters and MIME, seals inputs, dispatches the allowed stage and replays identical source and metadata. |
| C09 | Implemented. Flexural campaigns use reproducible specimen bundles with per-metric eligibility and protocol-separated summaries. |
| C10 | Implemented. Native CSV, exact metadata, normalized trace, result, hashes and evidence IDs in portable bundles. |
| C11 | Implemented with explicit byte/sample limits and full input retention within them. Effective lab acquisition rate and any larger-source adapter remain conditional on the actual export. |
| C12 | Addressed by experimental and analytical delivery independent of FEM and queue recovery. Building and validating a bending FEM stage is separate optional work. |
| V01 | Numerically verified on the synthetic golden data with stated tolerances. |
| V02 | Synthetic tests cover break, declining peak, conventional endpoint, early stop and later opposite-sign force. |
| V03 | Synthetic tests cover within-chord reversal, near-contact reversal, plateaus, nonlinearity, insufficient coverage, missing samples and unload. Native behavior is checked at the pilot. |
| V04 | Synthetic tests cover direct, corrected crosshead and force-only, conversion, missing calibration and range gating. |
| V05 | Verified sample evidence, deterministic identity and hash-verified replay. |
| V06 | Verified holdout freeze, independent identity, two baselines and signed/absolute errors on synthetic data. Physical holdout is conditional. |
| V07 | Implemented metric-specific specimen and batch counts, sample SD and separate raw-trace geometry sensitivity. |
| V08 | Browser upload, original-byte download, reopen and formal stage replay verified with synthetic source in the local worker harness. Both native pilot exports, calibrations, manual review and lab acceptance are due. |

- [Protocol and source references](Flexure_Protocol.md)
- [Supervised pilot and fallback checklist](Flexure_Pilot.md)
- [CLI, runner and GUI workflow](Flexure_Workflow.md)
