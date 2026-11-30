# StyrkeAnalyse-FDM — active software development plan

**Revision E / v1.6 — 30 November 2026, documentation reconciliation only.** Software baseline [b550adf](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/commit/b550adfe77f5e68a20c2c5bed5bc9bf620184a9d), PR #15. Time zone Europe/Copenhagen. Scope: generic polymer coupons and civilian material characterization; the SOP company case is academic source criticism. No application implementation, completed fresh software tests, calibration or experiments performed by this revision.

The [Revision D plan at the baseline](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/b550adfe77f5e68a20c2c5bed5bc9bf620184a9d/docs/sop/01_Software_Development_Plan.md) remains the complete historical planning baseline. DEC-20261130-flexure-001 and current user direction supersede its tensile-first sequence, mandatory recorder/queue/solver work and stale implementation descriptions for Prompt A only; the wider computational research program is retained as an active parallel track. Preserve immutable archive and historical test records.

## 0. Start here

Execution is staged by [execution contract](Execution_Contract.md) and [progress ledger](Stage_Progress_Ledger.md). [Planning disposition](Revision_E_Planning_Disposition.md) separates F01–F05 software gaps from F06–F18 planning corrections. Start with A0 only when explicitly assigned.

Read root and SOP AGENTS, [current state](Current_Project_State.md), [active timeline](03_Active_Timeline_and_Milestones.md), [parallel computational research plan](Computational_Research_Track.md), [pre-hardware test-data policy](Pre_Hardware_Test_Data_Policy.md), [protocol](Flexure_Protocol.md), [workflow](Flexure_Workflow.md), [pilot](Flexure_Pilot.md), [findings ledger](Flexure_Findings_Disposition.md), [living log](04_Development_Log.md), research index and correction review. Official assignment governs academic scope; latest approved decisions govern priorities; protocol governs scientific definitions; source plus pinned evidence establishes implementation. Report conflicts and preserve user work. Use one integrator, isolated branches, exact revisions/locks, unique log IDs and append-only evidence.

## 1. Goal and limits

Three-point bending is the sole SOP mechanical test. Primary evidence: own dense flat/upright generic PLA observations, force/moment/gross nominal stress and eligible strength/modulus, relevant statics and published injection-moulded comparator with method caveats. Sparse elastic shell/core holdout is conditional and optional. No physical machine or installed calibration records are available. Next agent task is A0 in [pre-hardware software verification](Codex_Pre_Hardware_Verification_Prompt.md), with controlled synthetic oracles and realistic external published replay data used together. The external archive is strictly software-test material, not part of the actual SOP. It is not a request to execute this plan now. Three-point bending limits the physical SOP campaign, not the numerical research program. Track A protects measurement software and the primary experiment; Track B investigates comparative numerical representations of generic civilian polymer coupons, with separate authorization and evidence gates. Neither track may substitute synthetic predictions or external test-only measurements for own experiments.

Do not equate implementation, software verification, numerical verification, material identification, physical calibration and physical validation. Do not claim standards compliance or readiness from synthetic results. Keep acquisition and safety independent of analysis. Do not optimize military components or manufacture. Written SOP remains student's work; follow school rules.

## 2. Active work packages and ownership

| ID | Priority | Scope / owner | Acceptance |
|---|---|---|---|
| E00 | P0 now | Integrator: baseline and documentation | Current main, clean/dirty state, locks, CI, branch ownership and conflicts recorded |
| E01 | P0 now | Verification: mapping, calibration handling, zeros/compliance and scientific reducer | Independent synthetic oracles plus realistic published replay; boundary/negative cases; 52-item disposition and reproducible matrix |
| E02 | P0 now | Verification/reporting: CLI, bundles, formal worker, browser/API, campaign, statics and exports | Source/metadata hashes, replay, five primary Dataverse and five secondary Baker curves, GUI and existing calculation exercises, per-metric eligibility, paired groups and portable evidence; environmental skips explicit |
| E03 | P0 gap analysis | Integrator: capability and interface inventory | Distinguish raw sensor conversion/fitting, calibrated engineering values, evidence records, acquisition, compliance and material fitting; propose ownership; no new feature work in this pass |
| E04 | P1 existing-code verification | Mechanics: current analytical shell/core, freeze/score and diagnostics | Synthetic limits, realistic test-only input exercises where feasible, independent holdout/digest and error metrics; no new solver or compulsory sparse experiment |
| E05 | P0 future, separately authorized | Acquisition/calibration owner + user | Plan and implement missing software only after contract review; synthetic recorder/calibration tests before hardware when possible; physical approval separate |
| E06 | P0 physical, user/lab | Supervised machine and fallback | Installed sensor calibration, native export, peak capture, two pilot orientations and review, then own dense campaign |
| E07 | P0 academic | User/reporting | Conventional hand/Maple/WinBeam checks as applicable, empirical results, comparator caveats and report; source-critical company/economics separate |
| E08 | P2 conditional infrastructure | Long-run reliability and advanced supporting research | Separately authorized, isolated; no dependency for short-run measurement or SOP evidence |
| E09 | P1 active parallel research | Computational owner: baseline and isotropic/orthotropic flexure research | Separate Prompt C; independent numerical verification and explicit physical-validation limits |
| E10 | P1 active parallel research | Computational owner: G-code-informed representation research | Separate Prompt C; source/representation inventory, reference comparison and documented evidence gaps |
| E11 | P2 conditional research | VOLCO, filaSim, RVE and independent reference evaluation | Pinned references, licensing and numerical evidence; no claim of integration until demonstrated |
| E12 | P3 extended research | Cohesive, phase-field, creep and other advanced models | Appropriate separate physical evidence; not required for the SOP campaign |

E00–E04 remain Prompt A (existing verification), split into A0–A9; assign bounded stages using the execution index. E05 is Prompt B (B0–B5 staged acquisition/calibration; B1 contract review before implementation). E09–E12 are Track B / Prompt C (C0–C5 separately assigned research stages), active in project planning and eligible to run concurrently with Track A. E06–E07 remain human/lab and academic responsibilities. No prompt is automatically launched by this plan. No live actuation/control, new calibration fitter, recorder, durable queue, FEM or new simulation development during verification. Small fixes only for reproduced clear defects; escalate shared contracts/scientific policy. Do not publish or merge without authorization.

## 3. Historical work-package crosswalk

WP00 → E00; WP01 → retained tensile regression coverage when affected, flexure is E01; WP02–03 → E03/E05 (CSV import already implemented; raw calibration/acquisition gaps); WP04 → E08; WP05 → E01/E02/E04 and E09; WP06 → E04/E09; WP07 → E02/E07; WP08 → E09/E11; WP09–10 → E12; WP11 → E10/E11. The original model hierarchy and reference catalogue remain relevant to Track B. Historical definitions and resource estimates remain in pinned Revision D plan; they are not current implementation assignments.

## 4. Current baseline and verification contract

See [Current_Project_State.md](Current_Project_State.md) and living log. PR #15 supplies versioned flexural reducer, protocol, CLI, formal stage, browser path, immutable bundles, campaigns and optional prediction. Prior 183 Python passes/1 solver skip, 57 frontend passes and build are inherited records at a0704fe; Verify 46439106110 succeeded at b550adf. No new test count claimed.

Use independent expected values/tolerances before fixture execution. Cover all supported format mappings, signed force/zero conventions, range and displacement gates, compliance, peak/break/strength/conventional/modulus, full V/M and deflection, trace evidence, campaign stats/geometry sensitivity, holdout and provenance. Run locked existing tests and affected regressions after scoped fixes. Distinguish local harness and Docker/browser evidence. See master prompt for acceptance cases and the assigned A-stage for execution scope. Verify all 52 findings individually: implemented does not mean independently verified, and physical gates remain blocked.

Deliver verification matrix, requirements coverage matrix, findings disposition update, defect register, calibration/acquisition inventory, environment/commands/commit/test totals, artifacts/digests, remaining risks and prioritized future work. Use PASS/FAIL/SKIP/BLOCKED/NOT_RUN/DEFERRED/NOT_IMPLEMENTED; preserve separate evidence levels and inherited history. A skipped case is not a pass.

### Test-data environments and permissive software exercise

[Pre_Hardware_Test_Data_Policy.md](Pre_Hardware_Test_Data_Policy.md) is authoritative for the three separate environments: synthetic verification, external published software-test data, and own experimental/lab data. Use the owner's Dataverse archive as primary and local Baker archive as secondary for broad realistic GUI, ingestion, reporting, replay and existing calculation/fit exercises before hardware. Use independently controlled synthetic fixtures to establish mathematical correctness and strict-gate behavior. A permissive, clearly marked test-only context should allow useful plots and exploratory calculations with incomplete scientific metadata or explicitly stated proxy values; do not block tests solely because real calibration or midspan-deflection evidence is absent. Preserve normal mathematical/input validation and the unchanged scientific eligibility rules for own data. Test-mode availability is a requirement to verify, not a claim of implementation; record gaps and use isolated supported paths/harnesses, with separate review for schema or policy changes. All external archive inputs and outputs remain outside the actual SOP and its figures/results. No archive data publication is authorized.

## 5. Calibration and acquisition boundary

Current flexure reducer receives engineering-valued force and displacement. It normalizes units/signs, applies declared tare/origin/toe, checks calibration reference/range/accuracy and corrects linear fixture compliance. It does not expose raw ADC or encoder conversion coefficients or instrument fitting in schema. Inspect other modules before claiming repository-wide absence. Future proposed record contract: sensor/channel/fixture identity, native reference observations, coefficients, residuals, valid range, uncertainty, time/reviewer/status, frozen calibration IDs, synchronized raw and engineering traces, sequence gaps and source hashes. Separate physical approval from software fitting; a reference ID alone is not certification. Decide acquisition/firmware/reducer boundaries before implementing. Prefer supervised external equipment and native CSV fallback if own machine is not ready.

## 6. Gates and evidence freeze

See [active timeline](03_Active_Timeline_and_Milestones.md). Friday 4 Dec readiness conditional; target useful data by Monday 7 Dec; freeze scientific code Wed 9 Dec evening, evidence Thu 10 Dec, final review Sat 12 Dec, official deadline Sun 13 Dec 14:30. Protect writing and approved physical evidence from optional software work. Preserve historical archive/PDF unchanged. No timeline date establishes completion.

## 7. Active parallel computational research

See [Computational_Research_Track.md](Computational_Research_Track.md) for priorities, comparison questions, existing capabilities, source references and evidence gates. Preserve existing tensile, isotropic FEM, CLT, toolpath and reference functions. Isotropic/orthotropic bending and G-code-informed representations are P1 research, not a requirement for Prompt A or a guarantee of implementation by the deadline. VOLCO, filaSim and RVE remain P2 conditional research; cohesive, phase-field and creep are P3 extended research. Retain the original research dossier and [roadmap](../roadmap-first-accurate-results.md). Record negative results and distinguish synthetic numerical verification from independent physical validation. Work only on generic civilian material characterization; the company case remains academic source criticism. No optimization of military components or manufacturing.

## 8. Separate agent assignments

- [Prompt A](Codex_Pre_Hardware_Verification_Prompt.md): existing flexure verification, all 38 recommendations preserved.
- [Prompt B](Codex_Acquisition_Calibration_Task_Brief.md): staged acquisition/calibration design and offline implementation after B1 contract approval.
- [Prompt C](Codex_Computational_Research_Task_Brief.md): staged computational research and separately authorized bounded generic implementations. Neither B nor C is automatically authorized to implement code.

One integrator coordinates shared contracts, dependency gates, branch ownership, ledger, regression and resource use under the execution contract. Track B may proceed independently of physical hardware when separately assigned, but results without independent physical evidence are numerical research only. Protect the primary measurement path and writing schedule.

## 9. External dataset integration (D0–D7)
See [Dataverse integration plan](Dataverse_Integration_Plan.md) and [proposed contract](Dataset_Integration_Contract.md). D0 after A0; D1 after A1; D2 after A2/A3 findings and explicit contract approval; D3 after approved D1/D2 implementation; D4–D6 conditional; D7 regression before integrating affected changes. Separate assignments, not new feature orders in A. Existing verification can proceed before D using supported isolated paths; no D dependency for physical measurement, writing or A0.
