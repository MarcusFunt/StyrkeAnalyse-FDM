# Current project state — 30 November 2026

**Authority:** active working overlay, not a test record. Software baseline [main b550adf](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/commit/b550adfe77f5e68a20c2c5bed5bc9bf620184a9d) (PR #15); [Verify 46439106110](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/46439106110) completed successfully at that SHA. This documentation refresh does not execute the application or complete software tests; targeted offline regression was blocked before collection (see readiness review). Local checkout, actual machine exports, installed calibration and physical test evidence remain unverified.

## Approved scope and priorities

- Official SOP: Teknologi A / Statik og styrkelære C; own print-orientation experiment, relevant strength calculations, comparison with corresponding injection-moulded properties, process explanation, company analysis, economic analysis and evaluation. Individual deadline 13 December 2026, 14:30 Copenhagen.
- DEC-20261130-flexure-001: three-point bending is the only mechanical test on the SOP critical path. Primary: dense flat/upright generic PLA coupons under active protocol. Sparse independent elastic holdout optional, scoped to tested orientations. Do not substitute tensile or FEM for own experiments.
- Current task: pre-hardware verification using controlled synthetic data and realistic external published software-test datasets, not physical pilot or new feature implementation. The [test-data policy](Pre_Hardware_Test_Data_Policy.md) requires broad permissive test-only exercise with explicit assumptions, while preserving strict qualification for own SOP data. The [Codex prompt](Codex_Pre_Hardware_Verification_Prompt.md) is now the master register for A0–A9, prepared, not executed; see [execution contract](Execution_Contract.md) and [progress ledger](Stage_Progress_Ledger.md).
- Active parallel computational research: three-point bending restricts the physical campaign only. The original numerical comparison and G-code-informed research remain active under [Track B](Computational_Research_Track.md); separately assigned work may proceed before physical data exist. Prompt A stays focused.
- User needs synchronized measurement path for eventual machine. Raw instrument calibration, acquisition and evidence-recording capabilities must be inventoried; responsibility/interface decisions pending. New calibration fitting/acquisition development is staged B0–B5 after B1 review, not authorized by this documentation change. C0–C5 research stages also require separate assignment.
- Safety, actuation, force/travel limits and supervision remain independent; no military component engineering or production optimization. Company discussion is academic and source-critical.

## Status register

| Subsystem | Current documented evidence | Remaining work |
|---|---|---|
| External published software-test archives | Primary: owner-supplied Dataverse ZIP, package checksums 77/77 matched; 45 unique originals / 102,775 rows checked independently; five selected / 11,339 rows. Secondary: Baker local on Marcus_Computer, five slow curves / 17,278 rows; ten originals | Confirm Dataverse execution path; independent inventory/numeric checks and D0–D7; both test-only; no reducer execution or physical validation claimed |
| Permissive test context | Required project behavior; current implementation not established | Verify available paths and identify gaps; keep external/synthetic outputs segregated, with visible unqualified labels |
| Flexure protocol and pure reducer | Implemented, reducer 1.2; documented synthetic checks | Independent adversarial verification, actual exports and physical approval |
| Native CSV mapping | Explicit UTF-8-sig/CP1252, comma/semicolon/tab, point/comma, header row, N/kN, mm/um/cm, s/ms and signs; 24 MiB/500,000 samples | Actual instrument format; both displacement channels currently share unit/direction |
| Force/displacement handling | Engineering values, sign/unit conversion, selected tare, origin/toe, reference IDs, force range and displacement eligibility | Raw ADC/encoder conversion and fit not exposed in flexure reducer; repository-wide capability inventory due |
| Compliance | Declared linear fixture coefficient and residual applied to force change from origin | Physical calibration, accuracy and residual evidence; no automatic certification |
| CLI/bundle/runner/browser | Dedicated flexure operation, immutable artifacts, replay, browser JSON sidecar upload | New independent parity/edge tests; GUI mapping/calibration editing not established |
| Campaigns and prediction | Metric-specific reports, matching orientation pairs, portable evidence, optional shell/core freeze and score | Independent coverage checks, real specimens, comparator method qualification |
| Legacy tensile and isotropic FEM | Retained; prior signed peak/chord regressions addressed in flexure implementation record; historical elastic solver gates | Regression if affected; no requirement for fresh advanced solver development |
| Acquisition/calibration registry | Planned; no approved installed records or verified live recorder | Document boundaries and missing capabilities; future separate implementation and physical validation |
| Isotropic bending FEM | Not established by the current documented baseline | P1 research; existing tensile FEM is retained |
| Orthotropic FEM | Constitutive helpers, not established production flexure stage | P1 research; separate evidence gates |
| G-code-informed FEM | Initial normalized toolpath parser; spatial material/geometry mapping not established | P1 active research; no new implementation claimed |
| VOLCO/filaSim/RVE | Research references; not established integrated stages | P2 conditional research |
| Cohesive/phase-field/creep | Helpers or external references, not validated production solvers | P3 extended research requiring suitable data |
| Queue reliability | Existing job status, historical durability proposals | P2 conditional, not a prerequisite for measurement |
| Physical and academic evidence | Own measurements absent; published comparator contextual | Supervised pilot, real dataset, hand calculations, source-critical written analysis |

The log records 183 Python passed/1 solver skip, 57 frontend passed and successful build at a0704fe; inherited local results, not current-run totals. The CI link above is separate evidence at the merge SHA, not physical validation.

[Active plan](01_Software_Development_Plan.md) · [Test-data policy](Pre_Hardware_Test_Data_Policy.md) · [Parallel computational research](Computational_Research_Track.md) · [Timeline](03_Active_Timeline_and_Milestones.md) · [Protocol](Flexure_Protocol.md) · [Workflow](Flexure_Workflow.md) · [Physical pilot](Flexure_Pilot.md) · [52-item ledger](Flexure_Findings_Disposition.md) · [Living log](04_Development_Log.md).

Historical research, old work packages and Revision D PDF remain accessible, not active instructions. If documents disagree, report it and follow authority rules in AGENTS.md. Do not rewrite history or claim planned work completed.

Dataverse adapter, external context, unknown geometry/orientation and two-speed handling, campaign group support and persistent test-only export are not established in baseline source. See [D plan](Dataverse_Integration_Plan.md) and [contract](Dataset_Integration_Contract.md). Existing laboratory protocol remains unchanged.
