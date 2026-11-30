# StyrkeAnalyse-FDM — active software development plan

**Revision E / v1.2 — 30 November 2026, documentation reconciliation only.** Software baseline [b550adf](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/commit/b550adfe77f5e68a20c2c5bed5bc9bf620184a9d), PR #15. Time zone Europe/Copenhagen. Scope: generic polymer coupons and civilian material characterization; the SOP company case is academic source criticism. No implementation, tests, calibration or experiments performed by this revision.

The [Revision D plan at the baseline](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/b550adfe77f5e68a20c2c5bed5bc9bf620184a9d/docs/sop/01_Software_Development_Plan.md) remains the complete historical planning baseline. DEC-20261130-flexure-001 and current user direction supersede its tensile-first sequence, mandatory recorder/queue/solver work and stale implementation descriptions for this task. Preserve immutable archive and historical test records.

## 0. Start here

Read root and SOP AGENTS, [current state](Current_Project_State.md), [active timeline](03_Active_Timeline_and_Milestones.md), [protocol](Flexure_Protocol.md), [workflow](Flexure_Workflow.md), [pilot](Flexure_Pilot.md), [findings ledger](Flexure_Findings_Disposition.md), [living log](04_Development_Log.md), research index and correction review. Official assignment governs academic scope; latest approved decisions govern priorities; protocol governs scientific definitions; source plus pinned evidence establishes implementation. Report conflicts and preserve user work. Use one integrator, isolated branches, exact revisions/locks, unique log IDs and append-only evidence.

## 1. Goal and limits

Three-point bending is the sole SOP mechanical test. Primary evidence: own dense flat/upright generic PLA observations, force/moment/gross nominal stress and eligible strength/modulus, relevant statics and published injection-moulded comparator with method caveats. Sparse elastic shell/core holdout is conditional and optional. No physical machine or installed calibration records are available. Next agent task is [pre-hardware software verification](Codex_Pre_Hardware_Verification_Prompt.md), synthetic inputs first. It is not a request to execute this plan now.

Do not equate implementation, software verification, numerical verification, material identification, physical calibration and physical validation. Do not claim standards compliance or readiness from synthetic results. Keep acquisition and safety independent of analysis. Do not optimize military components or manufacture. Written SOP remains student's work; follow school rules.

## 2. Active work packages and ownership

| ID | Priority | Scope / owner | Acceptance |
|---|---|---|---|
| E00 | P0 now | Integrator: baseline and documentation | Current main, clean/dirty state, locks, CI, branch ownership and conflicts recorded |
| E01 | P0 now | Verification: mapping, calibration handling, zeros/compliance and scientific reducer | Independent synthetic oracles; boundary/negative cases; 52-item disposition and reproducible matrix |
| E02 | P0 now | Verification/reporting: CLI, bundles, formal worker, browser/API, campaign, statics and exports | Source/metadata hashes, replay, per-metric eligibility, paired groups and portable evidence; environmental skips explicit |
| E03 | P0 gap analysis | Integrator: capability and interface inventory | Distinguish raw sensor conversion/fitting, calibrated engineering values, evidence records, acquisition, compliance and material fitting; propose ownership; no new feature work in this pass |
| E04 | P1 existing-code verification | Mechanics: current analytical shell/core, freeze/score and diagnostics | Synthetic limits, independent holdout/digest and error metrics; no new solver or compulsory sparse experiment |
| E05 | P0 future, separately authorized | Acquisition/calibration owner + user | Plan and implement missing software only after contract review; synthetic recorder/calibration tests before hardware when possible; physical approval separate |
| E06 | P0 physical, user/lab | Supervised machine and fallback | Installed sensor calibration, native export, peak capture, two pilot orientations and review, then own dense campaign |
| E07 | P0 academic | User/reporting | Conventional hand/Maple/WinBeam checks as applicable, empirical results, comparator caveats and report; source-critical company/economics separate |
| E08 | P2 deferred | Optional numerical/infrastructure research | Isolated verified work; cannot block E01–E07 |

E00–E04 are next task scope. E05 requires subsequent user decision; E06–E07 can progress in parallel when feasible. No live actuation/control, new calibration fitter, recorder, durable queue, FEM or new simulation development during verification. Small fixes only for reproduced clear defects; escalate shared contracts/scientific policy. Do not publish or merge without authorization.

## 3. Historical work-package crosswalk

WP00 → E00; WP01 → retained tensile regression coverage when affected, flexure is E01; WP02–03 → E03/E05 (CSV import already implemented; raw calibration/acquisition gaps); WP04 → E08; WP05 → E01/E02/E04 for applicable existing mathematics; WP06 → E04 existing beam verification, advanced FEM E08; WP07 → E02/E07; WP08–11 → E08. Historical definitions and resource estimates remain in pinned Revision D plan; they are not current implementation assignments.

## 4. Current baseline and verification contract

See [Current_Project_State.md](Current_Project_State.md) and living log. PR #15 supplies versioned flexural reducer, protocol, CLI, formal stage, browser path, immutable bundles, campaigns and optional prediction. Prior 183 Python passes/1 solver skip, 57 frontend passes and build are inherited records at a0704fe; Verify 46439106110 succeeded at b550adf. No new test count claimed.

Use independent expected values/tolerances before fixture execution. Cover all supported format mappings, signed force/zero conventions, range and displacement gates, compliance, peak/break/strength/conventional/modulus, full V/M and deflection, trace evidence, campaign stats/geometry sensitivity, holdout and provenance. Run locked existing tests and affected regressions after scoped fixes. Distinguish local harness and Docker/browser evidence. See full prompt for acceptance cases. Verify all 52 findings individually: implemented does not mean independently verified, and physical gates remain blocked.

Deliver verification matrix, requirements coverage matrix, findings disposition update, defect register, calibration/acquisition inventory, environment/commands/commit/test totals, artifacts/digests, remaining risks and prioritized future work. Use PASS/FAIL/SKIP/BLOCKED/NOT_RUN/DEFERRED/NOT_IMPLEMENTED; preserve separate evidence levels and inherited history. A skipped case is not a pass.

## 5. Calibration and acquisition boundary

Current flexure reducer receives engineering-valued force and displacement. It normalizes units/signs, applies declared tare/origin/toe, checks calibration reference/range/accuracy and corrects linear fixture compliance. It does not expose raw ADC or encoder conversion coefficients or instrument fitting in schema. Inspect other modules before claiming repository-wide absence. Future proposed record contract: sensor/channel/fixture identity, native reference observations, coefficients, residuals, valid range, uncertainty, time/reviewer/status, frozen calibration IDs, synchronized raw and engineering traces, sequence gaps and source hashes. Separate physical approval from software fitting; a reference ID alone is not certification. Decide acquisition/firmware/reducer boundaries before implementing. Prefer supervised external equipment and native CSV fallback if own machine is not ready.

## 6. Gates and evidence freeze

See [active timeline](03_Active_Timeline_and_Milestones.md). Friday 4 Dec readiness conditional; target useful data by Monday 7 Dec; freeze scientific code Wed 9 Dec evening, evidence Thu 10 Dec, final review Sat 12 Dec, official deadline Sun 13 Dec 14:30. Protect writing and approved physical evidence from optional software work. Preserve historical archive/PDF unchanged. No timeline date establishes completion.

## 7. Long-term research

Keep existing tensile, isotropic FEM, CLT, toolpath and reference functions stable. Orthotropy, damage, CZM, creep, phase field, RVE and durable long-run scheduling are long-term work with independent gates and data. Refer to historical Revision D and [roadmap](../roadmap-first-accurate-results.md), not as mandatory current work. Record every actual test and decision in living log; no fabricated evidence.
