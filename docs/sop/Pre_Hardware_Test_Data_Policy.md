# Pre-hardware test-data policy and external archive

**Revision E / v1.4 — active requirement, 30 November 2026.** Decision DEC-20261130-testdata-001. Applies to generic civilian polymer specimen software testing. This is a documentation change, not a test result or authorization to execute a prompt.

## 1. Purpose

The owner explicitly requires the published external archive to be used solely for testing the software before the owner's physical machine exists. It will not go into the actual SOP. The goal is to exercise as much of the existing GUI, ingestion, analysis, fitting and numerical functionality as is practical before hardware, not to establish publishable material properties. Differences in measurement method, specimen geometry, rate, missing calibration or orientation are ordinarily low-priority for software exercising. For instance, machine travel can serve as a labelled displacement proxy in a test graph or calculation. Do not claim this is measured midspan deflection or assume the physical error magnitude is known. Missing evidence is a useful test case rather than a blanket reason not to run a software feature.

## 2. Three separate environments

| Environment | Purpose | Evidence rules |
|---|---|---|
| SYNTHETIC_TEST | Deterministic mathematical verification, boundaries, error cases and simulated measurement chains | Independent expected values; explicit synthetic labels; may exercise strict laboratory gates with isolated test-only flags |
| EXTERNAL_SOFTWARE_TEST | Realistic published records for GUI, parser, reporting, fitting and compatible existing numerical workflows | Permissive exploratory calculations; label proxies, assumptions and unqualified outputs; never own measurements or qualified SOP results |
| OWN_EXPERIMENT | Own physical calibration/pilot and actual specimen campaign; segregate calibration/pilot from final campaign as appropriate | Full applicable protocol, instrument and specimen evidence, per-metric eligibility and lab review |

These are policy names, not claims about existing schema enum values. Inspect supported origins and test-mode capabilities. Keep source origin distinct from qualification and test context. Do not pass off external published measurements as generated synthetic records or as approved own laboratory measurements.

## 3. Permissive software-test behavior

A software-testing context should make available as many feasible existing computations and visualizations as possible even when scientific qualification metadata is missing. In the isolated test context allow nominal geometry, clearly stated proxy travel, fictional test group labels and explicitly supplied test assumptions to exercise features; retain source facts and separately record overrides. Avoid needless workflow blocking. Missing calibration may yield an unqualified preview or calculation; do not fabricate approval, claim physical accuracy, bypass malformed-input/finite-value/geometry checks, suppress required diagnostics or alter strict own-experiment gates. Distinguish an unavailable calculation (e.g. mathematically necessary input is absent) from an available but scientifically unqualified calculation. Label numerical results and graphs "SOFTWARE TEST ONLY — NOT SOP EVIDENCE" (or equivalent visible text). Keep origin and qualification visible in GUI, saved workspace, replay and exports wherever supported.

The permissive test context is a project requirement, not evidence it already exists. Prompt A verifies supported paths and records defects/gaps. Use an isolated test harness or explicitly separated non-qualifying preview when the current formal route rejects external metadata. Do not misuse origin flags, silently weaken scientific gates or broaden shared schemas without owner review. Focused, unambiguous in-scope regression fixes remain allowed only when Prompt A is separately assigned; larger missing features go into the requirements gap inventory.

## 4. Owner-supplied local archive

- Device: Marcus_Computer. Location: `%USERPROFILE%\Downloads\SOP_PLA_Best_5_Original` (owner's Windows Downloads folder). Use the existing local archive, not a new internet download. If not accessible, record the blocker and continue synthetic work.
- Dataset: Baker et al., [published dataset](https://doi.org/10.17632/gfpmzx49mx.1), [paper](https://doi.org/10.1016/j.dib.2023.109114), dataset licence reported as CC BY 4.0. Preserve attribution.
- Inspected inventory: README.md, manifest.csv/json, SHA256SUMS.txt, expected_numeric_results.csv, Metadata/all_ten_records.json, Original/ (two workbooks, paper, repository metadata and author script/text), Reference/ (screening and extraction script), Samples/ (five slower specimens, each with replay.csv, source_columns.csv, metadata.json).
- Published specimen geometry: nominal 154 x 12.7 x 8 mm, support span 128 mm; ASTM D790-10, slower rate 3.41 mm/min. Not the SOP geometry. Hatchbox PLA, 100% grid reported. Orientation, actual individual dimensions, calibration and direct midspan sensor evidence unknown. No original STL/G-code established.
- The replay force is published N converted from whole lbf (step 4.44822 N); displacement is derived from source travel. Time is the published time channel, observed median step around 0.05 s. No verified individual break event. Initial preload, plateaus, quantization and unloading are useful GUI/robustness cases.
- Three groups of source details: S3 has 346 and S5 has 423 missing published corrected-travel values; S4 metadata reports 199 trailing incomplete worksheet rows, not interior gaps. The replay transformation and exclusions are documented; retain original columns. The faster group is optional; its travel is based on commanded speed times time.

| Selected replay ID | Rows | Published peak N | Replay travel at peak mm |
|---|---:|---:|---:|
| Baker_3p4mm_min_S1 | 3347 | 235.75566 | 7.36 |
| Baker_3p4mm_min_S2 | 3320 | 235.75566 | 7.14 |
| Baker_3p4mm_min_S3 | 3693 | 240.20388 | 7.38 |
| Baker_3p4mm_min_S4 | 3148 | 240.20388 | 7.26 |
| Baker_3p4mm_min_S5 | 3770 | 249.10032 | 7.96 |

Total 17,278 selected rows. Ten original curves exist; the five selected are one reported configuration, not five known orientations or independent batches. These facts come from the read-only local archive inspection on 30 November; checksums and all numeric reference calculations have not yet been independently rerun. Treat expected_numeric_results.csv as a candidate arithmetic reference, not independent material truth. The per-sample replay hash and source sheet/rows identify each specimen (the same original workbook hash is shared across the five).

## 5. Acceptance of the next assigned verification task

- Synthetic oracle: independently known values and tolerances, full negative/boundary checks and unchanged laboratory eligibility tests.
- External exercise: all five replay curves, original/source mapping, hashes, row counts, raw peak/index/travel, time/force/travel plots, interactive controls, curve overlays, group selection, campaign summaries, import/mapping, GUI responsiveness, available calculations/fitting, save/reopen, export/replay, and explicit handling of unknown fields. Verify parity where supported. Check supplied path integral/final values independently if exercised; do not conflate raw peak expectations with corrected reducer outputs.
- Where a feature requires absent inputs, use separately labelled generic test fixtures or report the gap. This archive alone does not provide toolpaths or all inputs needed for complex material models. Do not invent experimental facts.
- Report which GUI/model paths were actually exercised, failures, unavailable features, assumptions and which results are arithmetic verification versus realistic smoke/regression tests. Do not require the external data to meet laboratory acceptance requirements for an otherwise successful software exercise.

## 6. Isolation and lifecycle

Leave the archive unchanged and local. Verify recorded hashes; use disposable or dedicated test working directories for adapters, sidecars, workspaces, database/run storage and outputs. Preserve original bytes and source mappings. Never publish the archive or its derived data to GitHub under this task. Never mix external or synthetic inputs with own SOP data, figures, tables, fitted parameters used for the SOP, evidence register or final submission. Test-only fitted parameters remain test-only. Replaying a test dataset must not turn it into qualified evidence. Verify export and reopen preserve origin or record a gap. Do not delete the owner's data to enforce segregation. The official SOP's separately sourced literature comparator remains governed by its existing academic method and is not this archive. The physical protocol remains unchanged.

See [Prompt A](Codex_Pre_Hardware_Verification_Prompt.md), [active plan](01_Software_Development_Plan.md), [current state](Current_Project_State.md), [workflow](Flexure_Workflow.md) and [Track B](Computational_Research_Track.md).
