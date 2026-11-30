# Dataverse integration plan — Revision E v1.6

Status: proposed, not executed. Scope: generic civilian polymer coupons and pre-hardware software verification only. Primary external dataset Dataverse; secondary Baker; independent synthetic oracles mandatory. No archive or derived results, fitted parameters or figures in actual SOP evidence, Git or CI. No hardware actuation, application-specific component engineering, new solvers or automatic merges.

## Delivery sequence

A0 is common baseline. A1–A3 verify existing behavior without waiting for D. D0 may run after A0 in parallel. D1 requires D0 and A1 mapping findings; D2 requires D1 design plus A2/A3 findings and explicit owner/integrator approval of the [dataset contract](Dataset_Integration_Contract.md) and versioned interfaces. D3 requires D1/D2 and A3. Existing A4/A5/A7 can start on supported isolated paths before D implementation; record missing features as NOT_IMPLEMENTED/BLOCKED, then rerun relevant cases after D3. No circular dependency. D0–D3 are P0 for external-data integration, not gates for physical measurement or A0. D4–D6 conditional; D7 mandatory regression for integrating affected D changes. No D stage is assigned merely by updating these docs.

| Stage | Owner / dependency | Task and gate |
|---|---|---|
| D0 | Dataset owner; A0 | Locate supplied ZIP/path, register both datasets, verify manifest/hashes, 45 unique originals and five duplicate copies; safe read-only inventory. Inaccessible archive BLOCKED; continue synthetic work. |
| D1 | Adapter owner; D0 + A1 | Native TXT and replay adapter, explicit encoding/header/units mapping, original bytes and physical row map, source metadata, reject malformed files; five selected replay equivalence. Approve shared parser changes separately. |
| D2 | Integrator/reducer owner; D1 design + A2/A3 | Approve explicit external context, qualification/eligibility split, legacy migration and output contract before separately assigning implementation across reducer, bundle, runner/API and consumers. Fail closed; preserve v1 laboratory behavior. |
| D3 | Verification owner; D1/D2 + A3 | Independent references frozen before execution; five Dataverse and five Baker primary paths as feasible, raw versus normalized results, regression/replay and negative isolation tests. No machine-modulus equality requirement. |
| D4 | Campaign owner; D3 | All 45 unique originals, nine source-code/layer-height groups, 44 reconstructed + one missing geometry; group stats and counts, missing geometry raw preview, dedup and source provenance. Separate external summary from laboratory orientation contrasts. Conditional. |
| D5 | GUI owner; D3 | First verify existing CLI/API/browser. Separately approve minimal generic dataset browser, test-only banner, axes/overlays/group filters, assumptions and export/reopen if needed. No full rewrite. |
| D6 | Mechanics owner; D3 + coordinate A9/C1 | Exercise existing generic analytical interfaces with explicit proxy/geometry. No invented orientation, toolpaths, shell geometry or physical validation; independent synthetic cases for unsupported model inputs. |
| D7 | Integrator; D3 and affected D4–D6 | Rerun five Baker cases, strict laboratory and legacy regression, parity, tamper/isolation tests, evidence ledger, rollback SHA. No automatic merge. |

## Proposed implementation locations (not existing files)

Use src/fdm_strength/datasets/{registry,provenance,dataverse,baker}.py if justified; do not fork scientific formulas. Add adapter tests with tiny self-authored fixtures, optional local archive checks (scripts/verify_external_datasets.py), and context/serialization/campaign/GUI tests. Existing owners review flexure.py, flexure_bundle.py, flexure_campaign.py, flexure_prediction.py, cli.py, exp_reduction_stage.py, stage registry, runner, API and frontend/src/FlexurePage.tsx. Discover actual paths; no prescribed new dependencies. Normal locked CI must run without archives. Local archive tests explicitly opt in and report SKIP/BLOCKED if unavailable.

## Verification and release

- D0: 77/77 listed file checksums; 45 unique TXT records (102,775 rows independently counted during planning), 5 duplicate copies; selected 5 (11,339 rows). Recompute counts and numeric references independently; report discrepancies. ZIP SHA-256 f1887cef0e472be018d84122c0461a66f41bf756945190ac588d9eb639b93e18 recorded from supplied package; not publisher signature.
- D1/D3: preserve original TXT and replay separately; exact decimal numeric equivalence, physical row mapping, units-row exclusion, original time origin and negative terminal values. Missing/bad metadata must not become fabricated measurements. Check source header reference values separately from recalculated outputs; retain raw maximum even if reduced loading window differs.
- D2/D7: own-experiment and synthetic v1 behavior unchanged, external results never SOP eligible including exports/reopen/campaigns/holdouts, forbidden mixed-context runs rejected, no silent migration or legacy-reader acceptance. Full locked tests and affected frontend/worker parity; report unavailable paths.
- D4: 45 unique IDs across nine source groups; distinguish curve counts from eligible metric counts and unknown batch counts. D5: browser-only evidence actually exercised, not assumed from backend. D6: explicit test-only parameters and no physical-validation claim.
- Deliver frozen inputs/assumptions/tolerances, case-level status, commands/revision/locks, independent arithmetic, evidence paths/hashes, limitations, defects and rollback. Preserve original 52 findings, R01–R38, F01–F18. A9/D7 integrator reconciles D01–D05 and cross-stage gaps. Stop at assigned gate and protect 9/10 December freezes and 13 December deadline.

See [contract](Dataset_Integration_Contract.md), [policy](Pre_Hardware_Test_Data_Policy.md), [execution contract](Execution_Contract.md) and [ledger](Stage_Progress_Ledger.md).

## Bounded stage assignment template
Assign one D stage by ID and approved base SHA; name owner, scope, prerequisites, allowed files, time/resource budget and required outputs. Read this plan, contract, policy, execution contract, applicable A-stage evidence and relevant code. If a prerequisite is missing, record BLOCKED and proceed only with independent authorized checks; do not auto-launch next stage. D0 and D1 design may be read-only; D1 adapter implementation and D2 schema implementation require explicit scope. Never claim D3/D7 complete while mandatory regressions fail or remain unrun. See [readiness review](Revision_E_v1.6_Readiness_Review.md).
