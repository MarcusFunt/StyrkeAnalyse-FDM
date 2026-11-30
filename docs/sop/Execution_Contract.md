# Revision E v1.6 — execution contract and handoff

Status: documentation prepared, not executed. This is the single coordination contract for explicitly assigned A, B, C and D stages; it does not launch them. All work is restricted to generic civilian polymer coupon characterization. No military design, production optimization, physical actuation or claims of installed calibration. The SOP company case remains academic source criticism.

## Start and ownership
A0 is the common baseline gate. One integrator records the approved starting SHA, main relationship, locks, worktree state, existing PRs, branch/owner and resource budget. If the documentation branch is unmerged, use that reviewed revision, not old main. After A0, assign only the named stage(s); don't ask one agent to run the entire master checklist. Tracks A/B/C/D below are execution lanes; the historical project Track A comprises A and B, historical Track B is C. One owner per shared file/interface; use separate branches/worktrees (suggested verification/aN, acquisition/bN, research/cN, datasets/dN), with integrator-controlled merges and no publication/merge without authorization. Preserve user changes.

## Dependencies and concurrency
| Stage | Prerequisites | Ownership / sequencing |
|---|---|---|
| A0 | approved docs | baseline; shared read-only source snapshot |
| A1 | A0 | parser/schema and import |
| A2 | A1 | engineering-value conversion, zeros, compliance and calibration gap |
| A3 | A2 | independent reduction and mechanics |
| A4 | A3 | synthetic and ten selected external dataset exercises; archive access not needed for synthetic cases |
| A5 | A1–A3 | GUI/API/CLI; coordinate overlapping A4/A7 tests |
| A6 | A3 | campaign comparisons and statistics |
| A7 | A1–A3, A5 | replay and provenance |
| A8 | A0 | locked worker/container verification; can overlap A1–A7 if separate resources |
| A9 | A1–A8 | integrator, all 52 dispositions and final regression, E04 analytical checks |
| B0 | A0 | capability inventory; can run alongside A1–A3, reconcile A2 results |
| B1 | B0 + A2 interface findings | contract gate, integrator/owner review of shared changes |
| B2–B5 | approved B1 contract, sequential as specified in B | simulated acquisition/calibration implementation, offline export and integration |
| C0–C1 | A0 | independent source/reference review, existing benchmarks; avoid duplicate A9 |
| C2+ | C1 and approved bounded scope | research branch only; measurement resources and dates take priority |
| Integration | A9 + relevant B/C/D stage gates | rebase/merge only with permission, regression of affected interfaces; C not prerequisite for measurement |
| Physical pilot | approved physical equipment/records and usable capture path | human/lab gate, never inferred from software |

A4/A5/A7 can share immutable test-only manifests for both archives; assign separate run directories. A6 uses independent synthetic fixtures; A8 must not overwrite live workspaces. Record actual parallel resource limits (CPU/RAM/disk/solver licences/browser) and pause research if measurement/writing at risk. Block only dependents; continue independent stages. A stage may record a supported SKIP/BLOCKED/DEFERRED instead of claiming PASS, but that cannot satisfy a mandatory gate.

## Shared contracts and change control
- Parser/reducer owner controls versioned parameter schema and scientific rules; measurement owner controls raw capture and calibration records; computational owner consumes read-only normalized inputs and explicit geometry/assumptions; no implicit changes to experimental eligibility.
- Acquisition handoff: original native bytes and hashes, stable run/specimen/channel/fixture identifiers, monotonic sample order/time basis, explicit units/signs, missingness and calibration references; retain raw and engineering-valued traces separately. Reducer receives its existing explicit mapped engineering-unit CSV/sidecar. Mapping, tare, contact/origin, toe, compliance and material fitting remain distinct. Any adapter must preserve provenance and normal validation. A2/B1 determine actual supported formats; no invented hardware defaults.
- Evidence handoff: immutable source/parameter/processing identities, exact revision/dependencies, test context and source origin distinct from qualification. Preserve SYNTHETIC_TEST, EXTERNAL_SOFTWARE_TEST and OWN_EXPERIMENT segregation as defined in policy. External archive remains local, never SOP evidence. No synthetic calibration approval, no weakening strict gates.
- Existing APIs/CLI/GUI/bundle formats are the compatibility baseline. Version new contracts, specify migrations and old-reader behavior, negative cases, and rollback. Changes to shared schemas, scientific semantics, dependencies, security/safety or interface ownership require explicit integrator/owner review before implementation. Missing features outside assigned scope go to backlog; focused reproduced in-scope fixes and regression tests permitted under A; B/C/D implementations only within separately authorized stage and approved contracts. Do not autonomously expand scope, merge or actuate.
- Mandatory SOP path: reliable own dense flat/upright capture/import, qualified reduction where evidence permits, statics, comparison/report outputs, and independent academic work. Optional: sparse holdout, research models and infrastructure. The native CSV fallback remains viable; no dependency on C for E06/E07.

## Shared ledger and definition of done
Use [Stage_Progress_Ledger.md](Stage_Progress_Ledger.md) and append unique entries in [living log](04_Development_Log.md); stage owners submit rows to integrator rather than racing on shared files. Every case: requirement/finding ID, stage, scope, expected/tolerance frozen before execution, input/assumption/hash, actual, status, evidence location, environment/commands/exit codes, branch/commit, defects and residual risks. Use PASS, FAIL, SKIP, BLOCKED, NOT_RUN, DEFERRED, NOT_IMPLEMENTED. Evidence levels remain separate (PROPOSED, IMPLEMENTED, UNIT_VERIFIED, NUMERICALLY_VERIFIED, PHYSICALLY_CALIBRATED, PHYSICALLY_VALIDATED, BLOCKED, DEFERRED, FAILED). Never relabel inherited evidence fresh.
Stage completion means required outputs delivered, checks run or individually accounted for, changes and regressions documented, blockers assigned, no unresolved critical regression silently accepted, and next-stage gate explicitly stated. No repeated broad planning pass: after a stage establishes an unambiguous in-scope failure, fix and test it if authorized; otherwise hand off a precise blocker and proceed independently. Scope/timebox set at assignment; stop at gate or freeze, preserve partial results, do not claim readiness when mandatory checks fail. Integration checks: compare changes against baseline, run affected and unaffected regression suites, verify data isolation and interfaces, record CI and approvals; preserve rollback SHA. Wed 9 Dec software freeze, Thu 10 Dec evidence freeze, Sun 13 Dec 14:30 deadline; do not make optional work block submission.

## Separate dataset implementation lane (D0–D7)
[Dataverse integration plan](Dataverse_Integration_Plan.md) and [proposed contract](Dataset_Integration_Contract.md) define dependencies, owners and acceptance. D0 after A0, D1 after D0/A1, D2 after D1 design and A2/A3 findings plus explicit owner/integrator approval, D3 after implemented D1/D2 and A3; D4–D6 conditional, D7 after affected D stages before authorized integration. A4/A5/A7 can proceed on supported paths before D and rerun after D3; no circular dependency or mandatory D gate for physical pilot. Keep one shared parser/reducer owner, coordinate B1 with D2 schema, isolate external test storage and retain original vs canonical metadata. No broad feature implementation under A; D assignment does not authorize unrelated features or hardware. Archive path and licensing unresolved; no raw or derived archive data in Git/SOP.
