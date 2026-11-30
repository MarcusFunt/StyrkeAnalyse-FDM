# Prompt review traceability — Revision E

All 38 recommendations from the 30 November prompt review are incorporated in [the revised prompt](Codex_Pre_Hardware_Verification_Prompt.md). This is a document checklist, not software test evidence.

| Review ID | Prompt section and requirement |
|---|---|
| R01 | §2: active development plan mandatory reading |
| R02 | §2: superseding flexure decision and authority |
| R03 | §1: hardware not prerequisite |
| R04 | §4: calibration versus units, tare, compliance, material fit |
| R05 | §4, §7: missing capability and interface inventory |
| R06 | §4: isolate synthetic lab-flagged fixtures |
| R07 | §2: independent frozen expectations |
| R08 | §1, §7: no weakened scientific rules |
| R09 | §7: all 52 original findings |
| R10 | §3: documented formats/units |
| R11 | §4: combined signs, units and tare |
| R12 | §4: distinct contact, origin and toe |
| R13 | §4: nonzero force at compliance origin |
| R14 | §4: range boundaries and incomplete metadata |
| R15 | §4–5: measured chord anchors and interior points |
| R16 | §5: separate endpoints |
| R17 | §5: interrupted/early/rig-fault cases |
| R18 | §5: full V/M and reactions |
| R19 | §5: geometry sensitivity |
| R20 | §6: metric-specific specimen and print-run counts |
| R21 | §6: independent statistics and differences |
| R22 | §6: matched declared pairs and mismatches |
| R23 | §6: duplicate and reanalysis identities |
| R24 | §6: tamper detection and portability |
| R25 | §6: CLI, worker, API and browser parity |
| R26 | §3: source/sample bounds |
| R27 | §6: existing shell/core calculations |
| R28 | §6: holdout freeze, scoring and digest |
| R29 | §3, §6–7: provenance and exports |
| R30 | §3–4: graphical mapping/calibration inventory |
| R31 | §2, §7: inherited versus fresh evidence |
| R32 | §7: blocked, deferred and not run |
| R33 | §7: defect register before changes |
| R34 | §1, §7: review shared contracts/scientific policy |
| R35 | §7: physical dependencies and pilot |
| R36 | §7: freeze dates and deadline |
| R37 | §6: unaffected regressions/legacy compatibility |
| R38 | §2, §6–7: revision, locks, environment, hashes, CI |

The prompt is prepared for later explicit assignment; no instruction in it has been executed by this documentation change.

Revision E/v1.3 retains all R01–R38 requirements for Prompt A. The active parallel computational research track and separate B/C task briefs do not expand or execute Prompt A.

Revision E/v1.4 retains R01–R38 and adds DEC-20261130-testdata-001: §3a and §7 of Prompt A cover the external archive, permissive isolated non-qualifying software exercises and evidence segregation. See [test-data policy](Pre_Hardware_Test_Data_Policy.md). No change to strict scientific eligibility or prior test results.

## Revision E v1.5 — stage crosswalk

All original requirements remain in the master prompt. Every R ID is owned by the following stage(s); shared rules apply throughout.

| Review ID | Execution owner |
|---|---|
| R01 | A0 |
| R02 | A0 |
| R03 | A0/A4 |
| R04 | A2 |
| R05 | A2/B0 |
| R06 | A2 |
| R07 | A0/A3 |
| R08 | A2/A3 |
| R09 | A9 |
| R10 | A1 |
| R11 | A2 |
| R12 | A2 |
| R13 | A2 |
| R14 | A2 |
| R15 | A3 |
| R16 | A3 |
| R17 | A3 |
| R18 | A3 |
| R19 | A3 |
| R20 | A6 |
| R21 | A6 |
| R22 | A6 |
| R23 | A7 |
| R24 | A7 |
| R25 | A5/A8 |
| R26 | A1 |
| R27 | A9 |
| R28 | A9 |
| R29 | A7 |
| R30 | A1/A2/A5 |
| R31 | A0/A9 |
| R32 | A9 |
| R33 | All A stages |
| R34 | All A stages |
| R35 | A9/B5 |
| R36 | All stages |
| R37 | A9 |
| R38 | A0/A7/A8/A9 |

The 52 original IDs remain in Flexure_Findings_Disposition.md; A9 owns individual reconciliation. A1–A8 supply supporting evidence. F01–F05 from the later review remain implementation investigation, not pre-start fixes. See [final planning disposition](Revision_E_Planning_Disposition.md).

## v1.6 — dataset crosswalk
R01–R38 and original 52 findings unchanged. D01: A1/D1; D02: A1/A4/A5/A7/D2; D03: A3/D2/D3; D04: A6/D4; D05: A2/D1/D2. A9 and D7 reconcile; D0 archive registration, D3 independent raw/normalized oracles, D5 GUI, D6 compatible existing model exercises, D7 Baker and laboratory regression. Separate execution permission, no new evidence from planning. See [integration plan](Dataverse_Integration_Plan.md).
