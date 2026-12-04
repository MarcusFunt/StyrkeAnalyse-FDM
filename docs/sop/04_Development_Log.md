# StyrkeAnalyse-FDM — persistent development and decision log

**Initialized:** 2026-11-30 (Europe/Copenhagen)  
**Canonical copy:** proposed repository path `docs/sop/04_Development_Log.md`; integrator must confirm path and commit it once.  
**Purpose:** Shared append-only journal for agent handoffs, decisions, checks, implementation status and unresolved work. It is not a substitute for raw logs, source control or laboratory records. This copy is pre-seeded from the existing project documents and the user's revised plan. No fresh code execution or physical measurement is represented.

## Operating rules — every agent must read before work

1. Read the entire current log or its relevant decisions, open issues and evidence before editing. Compare with actual repository revision and uncommitted changes. Never revert user work simply to make the repository match an older plan. Report conflicts with evidence.
2. Append new entries at the bottom. Do not edit or delete previous entries, not even if they are wrong. Correct by a new entry referencing the old ID and explaining why. A decision is not overwritten; a new approved decision may explicitly supersede it. A failed test stays in history even after a fix passes. An inherited result is not newly run.
3. IDs: `DEC-<date>-<agent>-<seq>`, `ISS-...`, `TEST-...`, `RUN-...`, `EVT-...`; initial seed uses short unique numeric IDs. Never reuse IDs. Use actual timestamps with offset, not invented times. A single integrator owns canonical ordering; agents submit append-only patches or unique handoff fragments if working concurrently. Resolve conflicts by preserving both entries, not last-writer-wins.
4. Decisions need scope, rationale, alternatives, conditions, source/evidence, reviewer/owner and status. Status: `proposed`, `accepted`, `superseded`, `rejected`, `blocked`. User-approved statements are distinguished from assistant recommendations. Only owner/integrator with review can approve reversals to shared contracts.
5. Test evidence must specify revision, environment/image, exact command or procedure, input/fixture ID or hash, expected/observed outcome, exit status, raw log/artifact path/hash, scope and limitations. Verdict: `PASS`, `FAIL`, `SKIP`, `BLOCKED`, `NOT_RUN`; a report of old tests is `INHERITED`, not a fresh pass. Never infer test success from prose or a green badge alone. Record invalidating changes and re-run only with reason, not because an agent overlooked history.
6. Record data origin: `synthetic`, `replayed`, `published`, `physical-own`; never mix. For physical data require immutable run and calibration IDs, actual sensor/protocol/fixture, timestamps, quality flags, raw hash and operator review. No instrument approval or scientific validation solely by agent. Data are linked, not embedded or altered in this log. Keep measured quantities distinct from fitted and assumed inputs.
7. On handoff specify task, branch/worktree, commit(s), files changed, pending work, exact verification, issues/decisions touched, and next unambiguous action. Report unsuccessful and blocked work. State if test could not run. Do not merge unrelated work, replace the architecture without approval, or weaken regression criteria to force a pass.
8. Check the last `EVT`/`DEC` that changes each work package before continuing. Use actual git artifacts, not just this ledger, as verification authority. Maintain a derived status summary if helpful, but never erase original entries. Every session should end with an appended record even if it made no code changes. Archive this file with the final commit and report evidence package.

## Seed record — 30 November 2026

### Source evidence register

| ID | Source | Status / limits |
|---|---|---|
| SRC-001 | Official `SOP_opgaveformulering_2026-2027_searchable.pdf`, p.1 | Directly inspected; deadline 13 Dec 2026 14:30, extra time; five required questions |
| SRC-002 | `SO3A_SOP_Project_Review.md`, 30 Nov | Directly accessible; contains prior audit, company and literature review |
| SRC-003 | Indexed original `StyrkeAnalyse_FDM_Complete_Research_Dossier_2026-11-30.md`, 2,438 indexed lines | Selected detailed sections inspected; raw re-upload missing and materialization denied; no full verbatim copy |
| SRC-004 | User revised strategy, 30 Nov conversation | User intention: parallel agents, hardware/software ready by Fri 4 Dec, tests and simulations next week, integrate Thu 10 Dec, conventional calculations incl. WinBeam |
| SRC-005 | School `SOP 2026-2027. Elev information og vejledning.pdf` | Formalities, individual work, methods and examination criteria |
| SRC-006 | `01_Software_Development_Plan.md` / `02_Updated_Research_Dossier.md` / `03_SOP_Timeline_and_Milestones.pdf` | New recommendations; not evidence that implementation happened |

### Decision records — seed (not all approved)

| ID | Status / source | Decision and rationale | Change trigger / owner |
|---|---|---|---|
| DEC-001 | Accepted user intention; SRC-004 | Agent-led coding concurrent with personal physical/academic work. Do not serialize the entire SOP behind software. | User changes strategy |
| DEC-002 | Accepted official constraint; SRC-001 | Submission Sun 13 Dec 14:30; five questions remain mandatory; own orientation experiments required. | Only official updated brief |
| DEC-003 | Accepted user target; SRC-004 | Target Fri 4 Dec rig/software readiness; Thu 10 Dec evidence integration. Not guaranteed. | User or schedule evidence; document fallback |
| DEC-004 | Proposed; SRC-002/003/006 | Keep StyrkeAnalyse-FDM host and DOLFINx/PETSc baseline; CalculiX independent check; avoid wholesale replacement. | New evidence of blocking limitation; integrator approval |
| DEC-005 | Proposed | Stable capture/import, calibration records and signed reduction take precedence over advanced solver dependencies; physical tests may proceed with supervised machine export. | Verified alternative path, user approval |
| DEC-006 | Proposed | Preserve data origin, raw bytes and hashes, explicit signed loading intervals; separate instrument calibration, compliance, material fit and holdout validation. | Schema change with backwards compatibility and scientific review |
| DEC-007 | Proposed | Durable local queue for long runs, one heavy job initially, explicit failure status and restart tests; current short-job path is fallback. | Host benchmarks and review |
| DEC-008 | Proposed | Keep optional orthotropic, reference, CZM, creep, phase-field and RVE code isolated until verified. No unmeasured material properties presented as calibrated. | Verified integration and independent evidence |
| DEC-009 | Proposed; SRC-004 | Hand/Maple calculations and WinBeam for applicable ideal statics; compare with verified FEM and physical data; do not treat WinBeam as fracture solver. | Actual fixture choice and method review |
| DEC-010 | Proposed | One integrator, isolated agent branches, stable IDs and append-only canonical log; corrections by superseding entry. | Approved workflow change preserving history |
| DEC-011 | Proposed | Generic polymer specimen software and civilian economic comparison; company case confined to source-critical academic discussion, no military component optimization. | Scope of supplied assignment and ethical boundaries |
| DEC-012 | Proposed | Freeze code affecting required results Wed 9 Dec evening, freeze evidence Thu 10 Dec; late fixes require explicit review and new run IDs. | User-approved critical correction |

### Verification records — inherited, not rerun

| ID | Revision / source | Evidence reported | Verdict and scope | Missing evidence / next check |
|---|---|---|---|---|
| TEST-001 | `512a9130e66db0d55cd6c12a38194b8b0ed1d972`, 12 Oct; SRC-002/003 | Locked Python suite: 159 passed, 1 skipped (container solver image needed) | INHERITED; software behavior on prior inputs | Actual command/raw logs not supplied here; rerun current confirmed base and record artifacts |
| TEST-002 | same commit; SRC-002/003 | Frontend 57 passed, Vite build success; chunk warnings | INHERITED; UI/build not physical validation | Rerun on actual base |
| TEST-003 | CI [37127467518](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/37127467518); SRC-002/003 | Manufactured solution, uniform stress patch, analytical rectangular tension, CalculiX comparison, Type V smoke and GUI/runner checks | INHERITED; numerical/functional verification at cited CI revision | Reproduce exact gate; do not treat as physical validation |
| TEST-004 | previous audit, same pinned repo; SRC-002/003 | Positive tension trace 0/+400/−900 N yields 900 N peak due to abs magnitude | INHERITED FAIL at prior revision | Confirm current branch; regression expected signed peak 400 N within valid selected loading interval |
| TEST-005 | previous audit; SRC-002/003 | Valid early chord followed by unload rejected by full-series monotonicity check | INHERITED FAIL at prior revision | Confirm exact current fixture and define interval; preserve raw trace |
| TEST-006 | standalone UTM calculator, SRC-002 | Two saved TOML examples reproduced; design stiffness estimates only | INHERITED; arithmetic/model output, not instrument evidence | No real rig calibration/strength verification |
| TEST-007 | prior review, CSL.json-to-WordSource `65b88834f753c4b9799b1e879b2ab6ae01608cf7` | 10 tests pass and build; no Word desktop import checked | INHERITED; citation tool only | Check actual Word-rendered APA bibliography |
| TEST-008 | filaSim developer report, SRC-003 §7.3 | ~1.05m cells / 3.26m DOF in 0.88 s native on developer host | INHERITED DEVELOPER BENCHMARK; not local or fracture result | Compare equivalent linear problem on user's host; license review |
| TEST-009 | physical data/acquisition | No own raw curves or calibration records supplied | NOT_RUN / BLOCKED on physical evidence | Human approval and actual measurements |

### Open issue register — initial observations, not current checkout confirmation

| ID | Priority | Status | Issue / next action | Owner proposed |
|---|---|---|---|---|
| ISS-001 | P0 | Open | Actual current branch, dirty state, PRs and CI unknown; inventory before edits. | integrator |
| ISS-002 | P0 | Open, prior defect | Signed peak selection; TEST-004. Verify present code before fix. | data agent |
| ISS-003 | P0 | Open, prior defect | Modulus window; TEST-005. Verify before fix. | data agent |
| ISS-004 | P0 | Blocked physical | Live acquisition interface/rig delivery not confirmed; fixture replay and CSV fallback first. | user + acquisition agent |
| ISS-005 | P0 | Blocked physical | No approved calibration records; separate instrument/compliance/material fits. | user + calibration agent |
| ISS-006 | P0 long-run | Open, prior audit | Queue status not complete request; startup fails pending work; tmpfs and short time limit. | infrastructure agent |
| ISS-007 | P0 long-run | Open | Actual host resource and runtime measurements missing. | verification agent |
| ISS-008 | P1 | Open | Production orthotropic stage not established; reference helpers only. | mechanics agent |
| ISS-009 | P1 | Open | Comparable moulded dataset and exact material/protocol unresolved. | user |
| ISS-010 | P1 | Open | Economic source assumptions and company facts need verification; no company-specific figures confirmed. | user |
| ISS-011 | P1 | Open | Bibliography corrections and standard edition review; check source details. | user |
| ISS-012 | P2 | Open | DOLFINx candidate environment mismatch, AGPL/GPL/data rights and unresolved licenses. | research agent |
| ISS-013 | P2 | Open | Physical validation sets, directional tensor and interface/time-dependent parameters absent. | user + mechanics agent |
| ISS-014 | P0 schedule | Open | Friday target conditional; identify supervised fallback machine before parts arrive. | user |
| ISS-015 | Documentation | Blocked | Raw original dossier unavailable; condensed reconstruction cannot preserve every line. Keep original project source intact. | integrator |

### Work package initial state (derived only as of seed)

WP00–WP11 from the software plan are `PROPOSED / NOT_STARTED_IN_THIS_ARCHIVE`. Existing implementation is inherited from the October audit, not counted as new WP completion. Actual agent owner, session and branch are unassigned. No coding task or physical rig was started through this archive. No physical or simulation result has been created. See the acceptance gates in the plan.

### EVT-001 — Planning archive initialized

- Date: 2026-11-30 (time not recorded).
- Actor: planning assistant; no repo credentials/action assumed.
- Scope: review official task, project review, accessible indexed dossier; create coordinated plan, consolidated dossier, dated schedule and log.
- Outcome: decisions and inherited evidence seeded above; raw dossier retrieval failed; no code changes or tests performed.
- Next: integrator reads actual repo state, confirms canonical log location and appends WP00 handoff. Human confirms rig component arrival and supervised fallback equipment.

## Append-only entry templates (copy below; do not fill placeholders as historical facts)

### EVT-YYYYMMDD-agent-001 — [session / handoff title]

- Timestamp (local ISO 8601 with offset):
- Actor / session ID / assigned WP:
- Base branch + commit, worktree, dirty files before start:
- Task scope, relevant DEC/ISS IDs:
- Actual changes (files, commits, PR links):
- Evidence: TEST/RUN IDs, artifacts, raw logs:
- Outcomes: completed / in progress / blocked; why:
- Limitations and untested behavior:
- Shared-contract or dependency changes (reviewed by):
- Next exact action and owner:
- Review/merge status:

### DEC-YYYYMMDD-agent-001 — [decision title]

- Timestamp / proposer / reviewer:
- Status: proposed / accepted / rejected / superseded / blocked
- Scope / affected WP and files:
- Previous decision(s), if any:
- Alternatives considered:
- New evidence (TEST/RUN/source IDs):
- Decision, rationale and known tradeoffs:
- Impact on previous tests, schemas and downstream jobs:
- Migration/revert plan and revalidation trigger:
- Approval by owner/integrator (or pending):

### TEST-YYYYMMDD-agent-001 — [check title]

- Timestamp / actor / WP / linked issue:
- Revision, environment/image digest, actual host:
- Exact command/procedure and fixture/source hash:
- Preconditions and expected result:
- Observed result, exit code, duration/peak memory if relevant:
- Verdict: PASS / FAIL / SKIP / BLOCKED / NOT_RUN / INHERITED
- Raw log/artifact path, SHA-256, PR/CI link:
- Scope of claim and limitations:
- Recheck trigger / next action:

### RUN-YYYYMMDD-agent-001 — [experiment or simulation]

- Timestamp / owner / data origin (`synthetic`, `replayed`, `published`, `physical-own`):
- Immutable run ID / specimen ID / protocol / input and raw hashes:
- Calibration ID(s) and reviewer, validity/range; or N/A with reason:
- Model/material/mesh/BC/code/image identity (simulation), or machine/fixture/instrument (physical):
- Observables and units; valid loading interval or numerical convergence:
- Status and quality flags / exclusions / failed attempts:
- Results and artifact links, uncertainties, validation scope:
- Interpretation limitations and report destination:

### ISS-YYYYMMDD-agent-001 — [issue or issue status update]

- Timestamp / reporter / priority / WP:
- References prior ISS/TEST/DEC IDs (if update):
- Actual evidence / reproduction / affected revision:
- Impact and severity:
- Status: open / in-progress / blocked / fixed-pending-verification / verified-closed / deferred
- Owner and next action:
- Resolution evidence and recheck condition:

## New records (append here)

<!-- First active coding agent starts here. Preserve every entry above. -->


### EVT-20261130-review-001 — Source archive recovered and reviewed

- Date: 2026-11-30; exact time not recorded. Actor: document-review assistant.
- Prior records: SRC-003, ISS-015, DEC-001 through DEC-012.
- New source SRC-007: `StyrkeAnalyse_FDM_Dossier_Markdown_Parts.zip`, supplied by user; eight original parts plus index. All entries CRC-valid, UTF-8-readable. Combined original: 209,886 bytes / 2,438 lines, matching the prior indexed file's length and line count. Prior single-file bytes unavailable for comparison. SHA-256 manifest in archive.
- Review: `Research_Dossier/09_Full_Dossier_Review.md`, all 27 sections, findings DR-01–20, schedule overlay. No previous test record overwritten.
- ISS-015 disposition: resolved for this archive (raw split source readable and preserved); historical blocker remains recorded above.
- Actual code changes/tests: NONE. Physical observations: NONE. Prior test records remain INHERITED.
- Next handoff: WP00 confirm real checkout, reproduce signed-peak and loading-window defects if present; coordinate contract freeze and isolated branches.

### DEC-20261130-review-001 — Source precedence (proposed)

Use the full preserved dossier and its source register as research authority; use the full review as a correction and prioritization overlay. The condensed dossier is a navigation aid. The official assignment governs school requirements, and actual verified repository/test evidence governs implementation status. Do not erase the historical source or silently correct old entries. Owner/integrator to confirm in repository.

### TEST-20261130-review-001 — Document archive integrity

- Scope: supplied Markdown archive only, not software tests.
- Procedure: Python zipfile.testzip(), UTF-8 decode, ordered concatenation, exact byte/line count, original section sequence, SHA-256 manifest, final archive CRC and exact original entry byte comparison.
- Observed: eight original research files and index readable; sections 1–27 in order; original bytes preserved in deliverable. PASS for document integrity, not scientific validity or fresh external-source verification.
- Evidence: `MANIFEST.sha256`; `Research_Dossier/09_Full_Dossier_Review.md`.

### ISS-20261130-review-001 — Documentation correction register

- Status: open for integration into future source revisions; findings DR-12, DR-13, DR-15, DR-18.
- C01 is fenics-constitutive; C02 is dolfinx_materials. Verify actual verification module paths before citing. Do not claim cryptographic signing without evidence. Use the split index/combined file for navigation.
- Owner: integrator. Review against original source and actual repository; close individually with evidence.

### EVT-20261130-docs-001 — Repository reconciliation and documentation revision D

- Actor: documentation assistant. Date: 2026-11-30, exact time not recorded.
- Remote main readback: `512a9130e66db0d55cd6c12a38194b8b0ed1d972`; GitHub Actions 37127467518 completed successfully at feature head `ad6e2e5fad6ed812d662f6786a14319777f82bc7`. No local checkout or new test execution.
- DR-12: corrected C01 vs C02. DR-13: both paths verified; generator `isotropic_fem_verification.py`, gate assessment `verification.py`. DR-15: replaced unsupported signed-provenance wording; hashing alone is not a signature. DR-18: repaired split TOC, retained self-contained combined navigation. DR-05/16: explicit parallel plan and durability caveats.
- Documentation disposition: closed as text corrections for DR-12/13/15/18; implementation and scientific issues stay open. See full review correction disposition.
- Source inspection: `gui_analysis.py` lines 120–128 still uses absolute magnitudes; `replicates.py` rejects non-monotonic corrected strain; `run_jobs.py` has `fail_interrupted`; stage registry still limits isotropic jobs to 600 s, 2 CPUs and 4 GiB. These are source observations, not new reproductions.
- Next: use current actual checkout and execute recorded regression fixtures; avoid overwriting inherited FAIL entries.

### DEC-20261130-docs-001 — Corrected working edition, preserved history

- Revision D supersedes revision C for working documentation, not historical evidence. Prior archive remains unchanged. The source correction register is the explanation of edits. Dates remain targets; no new development completion claimed.
- The user requested a separate GitHub branch; canonical active planning path is `docs/sop/` when published. Only an integrator may approve incompatible changes; agents append unique records instead of editing historical entries.

### DEC-20261130-flexure-001 — Flexure-only SOP critical path

- User authorization: merge the reviewed Revision D documentation into main and implement the attached 52 pre-implementation findings in a fresh branch.
- Base: PR #14 merged at 7045d1ba79d91765da277e9dc7b2f31b495454a8. Main and docs/sop-revision-d were checked at the same commit before implementation.
- Scope: the flexure-only SOP path takes precedence over the tensile, recorder and FEM ordering in the Revision D execution plan. The primary experiment compares dense flat and upright PLA. A pre-frozen sparse elastic holdout is conditional on available data and core leverage.
- Contract owner: implementation integrator. The neutral specimen protocol, portable CLI, browser operation and stage replay use the same versioned reduction. Separate records capture protocol and fixture approvals, evidence and per-metric eligibility.
- Status: see the [52-item disposition](Flexure_Findings_Disposition.md), [protocol](Flexure_Protocol.md) and [pilot sheet](Flexure_Pilot.md). Native exports, verified installed sensor records and the supervised pilot remain due.

### TEST-20261130-flexure-001 — Local implementation and synthetic pipeline

- Branch: feat/sop-flexure from 7045d1ba79d91765da277e9dc7b2f31b495454a8. Fixture: examples/flexure/golden.csv and golden.json. Trace includes a signed opposite-direction -900 N reading outside the loading window.
- Commands: uv run --locked pytest -q (174 passed, 1 skipped for the container-backed isotropic solver), npm test --prefix frontend (57 passed), npm run build --prefix frontend (success), Ruff on touched Python and git diff --check.
- Numerical evidence: 120 N, 1,920 N·mm and 72 MPa; chord 29.296875 N/mm, 160,000 N·mm² and 3,000 MPa. The backend integration test runs the actual experimental worker through a local harness and verifies exact source bytes and formal replay. The optional holdout and campaign tests each use marked synthetic data.
- Browser/container evidence: local system Chromium was missing its executable and the Playwright download was denied. The GitHub verification workflow includes the new browser and Docker smoke checks. Local results establish software behavior and numerical correctness on the tested synthetic inputs.

### TEST-20261130-flexure-002 — Browser replay and edge-case follow-up

- Prior record: TEST-20261130-flexure-001. The pushed implementation parent is 92af8924f2ad59d518dea0aed70f8034ae9aab0b.
- Locked Python suite: 176 passed, 1 skipped for the optional solver container. A 100,001-sample synthetic trace retained the last-row peak. Additional fixtures exercise reversals near seating, stable plateaus, nonlinearity and incomplete chord coverage.
- Browser smoke: headless Chromium via Playwright, with the GUI proxy and production experimental-reduction entry point in a local stage harness. Uploaded golden.csv and golden.json, verified 72 MPa and 3,000 MPa, downloaded the original force excursion, then reopened the result by Run ID after a page reload. This supersedes the earlier browser-binary blocker. The harness replaces the Docker transport, which is checked separately in GitHub Actions.
- CLI replay, campaign CSV/JSON/SVG export and sparse freeze commands ran on the golden fixture. The public Revision D ZIP passed ZIP integrity checks. No physical test or installed calibration data were supplied.

### EVT-20261130-flexreview-001 — Flexure eligibility and portable evidence

- Date: 2026-11-30T15:18:30+01:00. Base: `0afad123afa25649e149abb3ade76df3a44b686b`. The [Verify run on that base](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/actions/runs/46433462170) completed successfully, including browser and isolated stage checks.
- Reducer 1.2 bounds material properties at the documented break, tests sampled chord support inside calibration range, requires an independently sampled interior chord point and qualifies the actual peak only with adequate displacement and peak-capture evidence. Observed force and documented break remain distinct metrics.
- Campaign reporting requires a declared orientation pair with a matching measurement setup and packages replayable inputs. Sparse freezes record and enforce the corresponding dense measurement setup. Protocol, pilot instructions and live planning entry points reflect these rules.
- Pending physical evidence: native flat and upright files, installed calibration and sampling checks, lab approval, hand checks against the pilot results and any optional physical holdout. The standalone replay and CI checks are software evidence.

### TEST-20261130-flexreview-001 — Local regression and export verification

- Implementation verified locally at commit `a0704feef01eaaeadd1d2cc6523854f751b7c41a`, tree `7d8e3cbc772d0a9bcb18cdf1dedb5bc0ee9b485a`. The fixture `examples/flexure/golden.csv` has SHA-256 `bc16d9483d04b899c015f9f542cd82f0a0bbfba2315e97648099a0e7e64bbc5a`.
- PASS: `uv run --frozen pytest -q` (183 passed). SKIP: one solver-backed case that requires the configured isotropic solver image. PASS: Ruff check and format check for the changed Python files, `git diff --check`, `npm test --prefix frontend` (57 passed), and `npm run build --prefix frontend`.
- PASS: `fdm-strength flexure`, `flexure-campaign --comparisons`, `flexure-replay` and `flexure-freeze` on the golden trace and a synthetic upright copy with the peak changed from 120 to 110 N. The portable bundle replay gave 72 MPa and 3,000 MPa. The declared orientation contrast gave −10 N. Campaign JSON SHA-256: `45b42dd286c20c2b872b2772b823d6a2f7db08ec6493ae69407185963ad98b32`. Archived Revision D manifest passed all 19 checks.


### EVT-20261202-jobstore-001 - Permanent Windows JobStore synchronization fix

- Branch: `fix/reconcile-prehardware-r4-diagnostics`. The implementation is at `447b530eed77ffdda6cdc95c84366f0962c666c3`; final tested code HEAD is `db4be8f6a03bb6f90cc53d72dedbe3ea46925129` (format-only follow-up included).
- Cause: `JobStore.get` read the job JSON without the lock already used by `put` for temporary-file replacement. On Windows a concurrent read handle could make `os.replace` fail with access denied. `get` now reads under that same in-process lock and parses after releasing it. A deterministic test verifies that replacement waits for the read to finish.
- Clean raw Windows verification at final HEAD: `uv run --frozen pytest -q`, 10 runs on a CRLF checkout and 10 on an LF checkout; every run exited 0 with 232 passed and no skips. Solver-backed M4 test was enabled in every run.
- Diagnostics: Windows, CPython 3.12.12, pytest 8.4.2, Docker 29.9.2; targeted regression 1 passed / 26 deselected; Ruff check and format check passed. No diagnostic hooks or polling-helper modifications.
- Evidence: [2026-12-02 final-commit raw Windows matrix](../../evidence/test-diagnostics/2026-12-02_1303-1308_CET_db4be8f6a03bb6f90cc53d72dedbe3ea46925129/README.md), including individual logs, exit codes and SHA-256 manifest. Earlier 447b530 matrix is archived separately under `evidence/test-diagnostics/2026-12-02_1252-1258_CET_447b530eed77ffdda6cdc95c84366f0962c666c3/`.
- Scope limit: synchronization is established for readers and writers sharing one in-process `JobStore` instance; separate processes or separate instances sharing a directory were not tested. The branch is not merged to main.

### TEST-20261202-jobstore-001 - Targeted concurrency regression

- At `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`: `uv run --frozen pytest -q tests/test_run_system.py -k job_store_get_serializes_with_atomic_replace` - PASS, 1 passed, 26 deselected.

### TEST-20261202-jobstore-002 - Clean raw Windows full-suite matrix

- At `db4be8f6a03bb6f90cc53d72dedbe3ea46925129`: 20 raw runs of `uv run --frozen pytest -q`, 10 clean CRLF and 10 clean LF worktrees. All 20 returned exit code 0; each reported 232 passed, zero skipped. M4 image `styrkeanalyse-fdm:reconciliation-a0727b0-isotropic-fem` was configured for each run. Run window: 2026-12-02 13:03:41-13:08:49 Europe/Copenhagen.
- Full logs, individual exit codes, runner and SHA-256 manifest: `evidence/test-diagnostics/2026-12-02_1303-1308_CET_db4be8f6a03bb6f90cc53d72dedbe3ea46925129/`.

### TEST-20261202-jobstore-003 - Ruff checks

- At final tested code HEAD, Ruff check and Ruff format check passed for `src/fdm_strength/run_jobs.py` and `tests/test_run_system.py`. Output and exit codes are in the final evidence folder.


### EVT-20261202-live-source-container-001 - Live-source Docker preparation

- On Marcus's Windows 11 machine, stopped the two running StyrkeAnalyse-FDM reconciliation containers from image revision `d35cdd0fb68f5ca95661809d01743071995c3d76`. The separate CASES containers were not touched. The existing named data volume was preserved.
- Corrected `.env.example` so `FDM_DEPENDENCY_LOCK_SHA256` matches the current `uv.lock` SHA-256 `08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd`.
- Added `.env` patterns and non-build inputs to `.dockerignore` so local Jupyter credentials and documentation/evidence are excluded from Docker build contexts.
- A live-source GUI/runner stack is being prepared from the `reconciliation-code` checkout. Runtime paths, image labels, health checks and the source bind mount will be recorded in the accompanying configuration report after startup verification.


### EVT-20261202-live-source-container-002 - Current-source GUI and runner started

- Source checkout: `D:\projects\StyrkeAnalyse-FDM-worktrees\reconciliation-code`, branch `fix/reconcile-prehardware-r4-diagnostics`, source/image commit `ae671ebc6d71f9778c99bee2664eb8209dbeda3d`. The Python fix remains the tested `db4be8f6a03bb6f90cc53d72dedbe3ea46925129` code; later commits change evidence/config only.
- Stopped the two old running `d35cdd0` FDM containers. Started `recon-r4fix-ae671eb-gui` and `recon-r4fix-ae671eb-runner`. Both mount the Windows checkout read-only at `/workspace`; `PYTHONPATH=/workspace/src` makes the current checkout the imported Python source. GUI port is loopback-only `127.0.0.1:18522`; runner port 8020 is internal.
- Built GUI, runner, `exp-reduction`, and `isotropic-fem` images from the current checkout. Stage image lock SHA-256 matches `uv.lock`: `08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd`. Reused the prior named data volume without deleting data; the runner retains Docker socket access for allowlisted stages.
- The full configuration, image/container IDs, mount paths, environment settings, health checks, and Jupyter `.env` instructions are in `R4_Live_Source_Docker_Configuration_2026-12-02.md`.
- No real measurement, calibration, physical validation, or new full-suite result is claimed by this container startup.

### TEST-20261202-live-source-smoke-001 - Container build and mounted-source health

- Four image builds completed successfully at source commit `ae671ebc6d71f9778c99bee2664eb8209dbeda3d`. Both GUI and runner report healthy. GUI root and `/api/health` returned HTTP 200; runner `/api/health` returned HTTP 200.
- `docker exec` confirmed imports from `/workspace/src/fdm_strength/web.py` and `/workspace/src/fdm_strength/run_jobs.py`; inspected `JobStore.get` in the runner and confirmed it contains the shared-lock read fix. This is a runtime smoke check, not a full test suite.


### EVT-20261202-r4-release-review-001 — Release-readiness review and Compose lock defaults

- Actor: review/integration assistant. Date: 2026-12-02T15:05:02+01:00 (Europe/Copenhagen). Branch baseline: fad275ac8c570265df462119df74d362c1c4240c; requested reference: d45a5e7c2c305d38e3408e3f80ee548d57aa9e7b.
- Reviewed the branch history, R4 test evidence, live-source runtime record, active flexure workflow and pilot gate, findings disposition, reducer schema, GitHub verification workflow, and the datasets available in the user’s Drive SOP folders.
- Corrected the stale FDM_DEPENDENCY_LOCK_SHA256 fallback in Compose for fenicsx, exp-reduction, and isotropic-fem. The new value is the current uv.lock SHA-256: 08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd.
- Added a CI configuration check that removes the optional lock override from a temporary copy of .env.example, renders Compose with stage-build enabled, and verifies all three resolved defaults against uv.lock.
- Added docs/sop/R4_Release_Readiness_Review_2026-12-02.md. The branch is classified as a software prehardware release candidate; supervised pilot, installed calibration, actual native export mapping, and physical validation remain open.
- Review status is not a new test-suite result. Baseline GitHub Verify run 46893581879 passed at fad275a. New review-commit CI is pending.

### TEST-20261202-compose-defaults-001 — Compose fallback configuration render

- On Marcus’s Windows host, rendered docker compose config --format json with the stage-build profile and a temporary env file derived from .env.example with FDM_DEPENDENCY_LOCK_SHA256 removed.
- PASS: fenicsx, exp-reduction, and isotropic-fem all resolved to 08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd, matching the actual uv.lock SHA-256.
- No Docker images were built and no application tests were run for this configuration check. The new GitHub workflow step repeats the default-path assertion in CI.

### ISS-20261202-published-source-001 — Published dataset provenance is not modeled

- Status: open. FlexureParameters.source_origin permits only synthetic or laboratory, and orientation permits only flat or upright. The Drive Best5 and Dataverse files are published measurements with inferred geometry and unresolved exact orientation; assigning either current origin would be inaccurate.
- Before using these inputs as formal application fixtures, add a published provenance path and preserve DOI/license/source and geometry evidence. Represent unresolved orientation without allowing the records into flat-versus-upright contrasts. Keep source licensing review open before redistribution.

### ISS-20261202-jobstore-scope-001 — JobStore and concurrency-test boundary

- Status: open as a documented scope and test-quality follow-up. JobStore’s RLock belongs to one instance; separate processes or instances that share a directory were not tested.
- The regression pauses a read and waits one second for replacement to remain unset, but it does not explicitly signal that the writer reached the lock attempt before the negative assertion. The 20-run clean Windows matrix is strong evidence for the tested implementation; improve the test handshake before describing the negative wait as fully scheduler-independent.


### EVT-20261202-lockhash-eol-001 — Correct cross-platform lockfile hash diagnosis

- Actor: review/integration assistant. Date: 2026-12-02T15:22:50+01:00 (Europe/Copenhagen). Branch baseline: 81a58979c003378e2749acd70aa1a63d1e1d48cc. CI diagnostic: Verify run 46899464345.
- Correction to EVT-20261202-r4-release-review-001 and TEST-20261202-compose-defaults-001: the prior conclusion that the Compose fallback was stale was incorrect. SHA-256 3f0a1a642abc5033dc132098cfbe78e315231b9ed0ff3a3a344cd9522ee5bf3c is the canonical Git blob/Linux checkout hash for uv.lock; 08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd was the CRLF hash in Marcus’s Windows working tree. Verify run 46899464345 caught this mismatch on Ubuntu; both Windows line-ending suite jobs passed.
- Standardized uv.lock checkout line endings with .gitattributes (LF), aligned .env.example and all three Compose stage-build defaults to the canonical 3f0a... hash, and added a Windows verification step that checks the lockfile digest against .env.example under both autocrlf=false and autocrlf=true worktrees. The Linux Compose guard continues to compare all resolved defaults to uv.lock.
- This supersedes the earlier log entries’ stale-fallback diagnosis and 0815 expected hash. The running Docker stack and dependency versions were not changed by this correction.

### TEST-20261202-lockhash-windows-001 — Windows lockfile and Compose fallback consistency

- On Marcus’s Windows host, verified uv.lock is checked out as LF and hashes to 3f0a1a642abc5033dc132098cfbe78e315231b9ed0ff3a3a344cd9522ee5bf3c. Verified .env.example carries the same value and rendered stage-build Compose configuration with the optional override removed.
- PASS: fenicsx, exp-reduction, and isotropic-fem all resolve to the canonical 3f0a... lock hash; git diff --check passes.
- This was a static configuration check only. No image builds or application tests were run. Follow-up GitHub CI for the correction is not yet available at log-entry time.


### TEST-20261202-lockhash-ci-001 — Cross-platform release-candidate verification

- Date: 2026-12-02T15:34:45+01:00 (Europe/Copenhagen). Branch: fix/reconcile-prehardware-r4-diagnostics. Tested code/config commit: 739677f3cf32e7e00dd933573d9d90968c009e4b. GitHub Verify run: 46902123726.
- PASS: all three workflow jobs completed successfully. Linux checks passed, including Compose lockfile defaults, Python tests, lint/format, frontend tests/build, pinned experimental-reduction/isotropic-FEM/CalculiX image builds, four-gate FEM verification, retained M4 evidence, browser/mobile/accessibility checks, runner and GUI image builds, and isolated-stage exercise.
- PASS: Windows full-package and line-ending regression jobs passed under both core.autocrlf=false and core.autocrlf=true. Each confirmed uv.lock hash consistency with .env.example after applying the repository line-ending attributes.
- This confirms software/configuration behavior on the tested commit. It does not provide physical flexure data, installed calibration evidence, apparatus qualification, or pilot acceptance. The following commit updates only the review and evidence log to record this result.


### EVT-20261202-lan-gui-001 — GUI published on the Ethernet LAN

- Date: 2026-12-02T16:24:13+01:00 (Europe/Copenhagen). Device: Marcus's Windows 11 PC. Branch: `fix/reconcile-prehardware-r4-diagnostics`; pre-change checkout HEAD: `703c29a6b2e5a138bd16f0d4cff0cf667c6e8e4c`, clean. Container image source label remains `ae671ebc6d71f9778c99bee2664eb8209dbeda3d`; no application code changed.
- Recreated only the GUI container with host bind `192.168.1.29:18522 -> 8000/tcp`. The current checkout remains mounted read-only at `/workspace`; existing data volume `recon-r4-d35cdd0-data` and private network `recon-r4fix-ae671eb-net` are reused. The runner is unchanged and remains without a host-published port.
- Previous loopback GUI is retained stopped as `recon-r4fix-ae671eb-gui-loopback-backup-20261202`. Ethernet is DHCP-enabled; reserve the current address in the router for a stable URL.
- Existing Docker Desktop Backend firewall rules allow inbound TCP/UDP on any port for Private and Public profiles; no additional firewall rule was created. GUI has no authentication route identified, so this is for a trusted private LAN only.
- Scope note: the GUI has CSV import and analysis APIs, but no live ESP32 acquisition endpoint/firmware. Same-LAN routing is configured; direct sensor logging remains a recorder implementation task. No physical rig or samples were present.

### TEST-20261202-lan-gui-001 — LAN binding and GUI health smoke check

- At 2026-12-02 16:24 CET, Docker reported `192.168.1.29:18522 -> 8000/tcp`; GUI container state was running/healthy; Windows-host requests to `http://192.168.1.29:18522/api/health` and `http://192.168.1.29:18522/` returned HTTP 200. The runner's host port bindings were empty. Mount inspection confirmed the data volume and read-only Windows checkout mount.
- A disposable container first verified that Docker Desktop honors a host-IP-specific bind; it was stopped and removed. No application test suite was run. A separate Wi-Fi device was unavailable, so end-to-end client connectivity remains unverified.


### EVT-20261202-lan-blank-fix-001 — Corrected blank GUI on plain-HTTP LAN origin

- Date: 2026-12-02T16:42:25+01:00 (Europe/Copenhagen). Branch: `fix/reconcile-prehardware-r4-diagnostics`. Frontend fix commit: `8001477cadbc8d03402944769ac3eded15601523`.
- Browser investigation of `http://192.168.1.29:18522/` found a blank React page and console error `TypeError: crypto.randomUUID is not a function`. The app depended on an API unavailable on this non-secure HTTP origin; the Ethernet interface and Docker port binding were functioning.
- Updated `frontend/src/App.tsx` so ID generation uses `crypto.randomUUID()` when present and falls back to UUID v4 bytes from `crypto.getRandomValues()`. This retains the HTTP LAN workflow without weakening browser security settings.
- `npm run build --prefix frontend`: PASS, exit 0; TypeScript build and Vite production bundle completed (Vite 6.4.3). Existing large-chunk warnings remain. No test suite was run.
- Docker GUI image build: PASS, `styrkeanalyse-fdm:lanfix-8001477-gui`, image ID `sha256:59149c85e546ca113fe019dd2eb29f10a2171d454df17e0ce0b5c534d09d7979`, built with clean source label `8001477cadbc8d03402944769ac3eded15601523`.
- Recreated active GUI container ID `f806530e19e3e58c52167c98cccd034e55a5891be62e7a6dfd1453e694c352f1`; state running/healthy, host binding `192.168.1.29:18522 -> 8000/tcp). Host `GET /` and `GET /api/health` returned HTTP 200. Chrome rendered the overview page after reload with no fresh console warning/error entries. Two pre-fix console errors remain in browser history.
- Runner is unchanged, healthy and still has no host-published port. Existing data volume and read-only source mount were preserved. Previous blank LAN container and loopback container remain stopped for rollback. Separate-client Wi-Fi validation remains open.


### EVT-20261203-published-reference-path-001 - Published reference-data mapping path

- Date: 2026-12-03T00:52:22+01:00 (Europe/Copenhagen). Branch: `feat/published-data-provenance`. Base: `origin/main` at `1e1948db51f65f099456e17c823bae0c80b66d59`. Implementation commit: `271f7b125d15fd2fe6b9a626d464aff9a7a48e97`.
- Added an opt-in `source_origin=published` path to the existing flexure workflow. It records the paper, dataset URI, source record, license status, and geometry basis/evidence. Unknown orientation/profile remain explicit and are permitted only for published records.
- Added optional validation and skipping of a declared units row immediately after the CSV header, while keeping original source row numbers. Published displacement is labelled `published_export`; the generic column mapper and reducer are used.
- Published runs carry external-reference flags. Their flexural-strength metric remains unavailable even if endpoint deflection is marked verified. Published records are not accepted by the project holdout model. The Best5-specific importer was not restored.
- The commit contains only 11 workflow, UI, reducer, and test files. No raw dataset, dataset archive, temporary pytest archive, generated report, or frontend build output was added.

### TEST-20261203-published-reference-path-001 - Published mapping and regression verification

- Date: 2026-12-03 (Europe/Copenhagen). Tested implementation commit: `271f7b125d15fd2fe6b9a626d464aff9a7a48e97`.
- PASS: `uv run --locked ruff check src tests`; output log SHA-256 `AF352A86840AD0AF3D37EA0D9197F868363A6DAC6B1C2EF5D2722F6B41D2D9AF`.
- PASS: `uv run --locked ruff format --check src tests`; output log SHA-256 `6644B767E94214FB0351748A9F444FD7BEEC231F2FE54E4B45CF6E715DD8B87D`.
- PASS: `uv run --locked pytest -q`; 236 passed, 1 skipped in 10.60 s. The skipped solver-backed FEM test requires `FDM_ISOTROPIC_FEM_IMAGE`. Output log SHA-256 `B2F77240733BF0798E127D063AF215068B367E4BFB314D35D7CD4A7C30A0EFB1`.
- PASS: `npm test --prefix frontend`; 67 passed across 8 files. Output log SHA-256 `3FF8DE40983EFD6D8835FF10C3B6C76154FBC39523412AB4C23D7F9C43955669`.
- PASS: `npm run build --prefix frontend`; TypeScript and Vite production build succeeded. Existing large-chunk warnings remain. Output log SHA-256 `7DAF31A294230EEEB82B97FE73975ED80A8AAE85E437A852135CD70BA2B07AED`.
- PASS: exercised the current parser and reducer on the untouched published file `3-Pt-Bending_PLA_02mm_(10).TXT` using its tab-separated header, units row, Windows-1252 encoding, and German source column names. Input SHA-256: `AB8BDD297C9BA29467D54893B0A061B87875D33BDC0CB96AAECFAEA1844C0568`. Parsed and reduced 2,273 rows (source rows 11-2283); peak force was 188.479 N at row 1968 and maximum exported displacement was 10.0245 mm at row 2282. The reducer withheld project flexural strength as designed.
- This was a software mapping/reduction exercise using an explicit provisional row window. It does not validate the source dataset's license, displacement reference/calibration, contact/tare interpretation, project material, machine, or physical pilot. The dataset license remains unverified; its raw file and archive stayed outside Git.


### TEST-20261203-published-reference-gui-001 - Published reference-data GUI flow

- Date: 2026-12-03 (Europe/Copenhagen). Feature implementation tested: `123945a956cf6ee6b8e69e5795c85fa60bd81b9e`. Marcus's Windows 11 PC; Playwright desktop Chromium. GUI and runner used the isolated loopback test stack. The reduction stage used a separately tagged PR image, `styrkeanalyse-fdm:published-pr17-exp-reduction`, so the active LAN containers and shared data volume were not changed.
- PASS: exercised the untouched `3-Pt-Bending_PLA_02mm_(10).TXT` (SHA-256 `AB8BDD297C9BA29467D54893B0A061B87875D33BDC0CB96AAECFAEA1844C0568`). Selected Published, recorded the paper citation and dataset DOI, left license status unverified, entered geometry span 68 mm × width 4 mm × depth 8 mm and its publication-section reference.
- PASS: mapped tab-separated Windows-1252 data using header row 9, units row 10, and `Zeit` (s), `Standardkraft` (N), and `Verformung` (mm). Preflight recognized 2,273 loading samples while preserving source rows 11–2283. The published record, citation, geometry evidence, and dimensions remained visible in the reviewed result.
- PASS: reduction completed and the result was labelled `Published reference data`; qualified project flexural strength was unavailable with the published-data eligibility reason. After attaching the run to the isolated test study, comparison origins offered only Laboratory data and Synthetic test data, with no published campaign option.
- PASS: targeted E2E test `published flexure flow records source, maps a units row, and stays out of project comparisons` passed (1/1). A first run against the stale default local stage image rejected the new schema; rerunning the isolated runner against the separately built PR image passed. The local image override was temporary and test-only.
- Scope: confirms the published import/reduction and project-comparison separation in software. The source license remains unverified; the geometry reference was recorded but not independently audited here. This does not validate project material, machine calibration, or a physical experiment. The dataset file and test output remain outside Git.


### EVT-20261203-gui-review-baseline-001 — Initial review setup before GUI correction

- Date: 2026-12-03 (Europe/Copenhagen). Review branch: `codex/flexure-gui-review-20261203`; base: `daba3de8921f2c49cabd66a7f087cfce115bf64f` (`main`). The canonical Windows checkout was clean and aligned with `origin/main` before review work.
- Added `docs/sop/Current_Runtime_Baseline_2026-12-03.md`; updated the README and historical snapshot links, and marked the 2 December R4 baseline as historical. The dated configuration details remain intact.
- Docker reported the GUI and runner healthy. Both image labels identify the same `daba3de` source and `fdm.git.dirty=false`; the GUI is host-LAN-bound on port 18522 and the runner is internal-only.
- The cloud-hosted browser could not route to Marcus's private LAN endpoint and returned `ERR_CERT_COMMON_NAME_INVALID`. On Marcus's PC, GET requests to `http://192.168.1.29:18522/` and `/api/health` returned HTTP 200, and host-side Playwright reached the live GUI over HTTP with no browser errors. The service was healthy; the cloud browser was outside the private LAN. Cross-device Wi-Fi remains unverified.

### TEST-20261203-review-branch-001 — Current-main software checks

- Revision: review branch `cc4aa68b22d5baa52458a0df299f44739d2c77c0` based on `daba3de8921f2c49cabd66a7f087cfce115bf64f`; the application change is frontend-only. Commands run on Marcus's Windows PC.
- PASS: `uv run --locked ruff check src tests`.
- PASS: `uv run --locked ruff format --check src tests`.
- PASS: `uv run --locked pytest -q`; 236 passed, 1 skipped. The skip requires `FDM_ISOTROPIC_FEM_IMAGE`.
- Initial `npm test --prefix frontend` attempt failed because the new worktree did not yet contain `node_modules` (`vitest` not recognized). After `npm ci --prefix frontend` (112 packages, zero reported vulnerabilities), PASS: `npm test --prefix frontend`; 67 passed across 8 files.
- PASS: `npm run build --prefix frontend`. Vite reports two lazy chunks above 500 kB (`FemWebGLScene` and `ResultsChart`); build completed successfully. Treat this as a performance follow-up, not a failed build.
- PASS: focused Playwright selection (5 desktop/mobile tests) covered synthetic reduction, published-data separation, mobile navigation/storage, and narrow-screen result inspection.
- PASS: host-side Playwright against the deployed LAN GUI loaded the overview and flexure preflight, measured the fixed layout, and recorded no page, console, or HTTP errors. The live walkthrough stopped at preflight; analysis was performed only on the isolated E2E stack.
- Scope: software and GUI behavior only. The visual walkthrough is complete, but physical calibration, a native test-stand export, acquisition firmware, laboratory validation, and separate Wi-Fi-client access remain unverified.

### EVT-20261203-host-gui-walkthrough-001 — Host-side GUI review and live correction

- Date: 2026-12-03 (Europe/Copenhagen). Reviewed the active GUI from Marcus's Windows PC with Playwright, using the exact private LAN URL and then a loopback-only candidate before rollout.
- Access diagnosis: Docker binds the GUI to `192.168.1.29:18522`, not `127.0.0.1:18522`. GET on the host returned HTTP 200 for `/` and `/api/health`; the loopback address refused connection. The cloud browser is outside this private LAN; its certificate-name error was not an application outage. A second Wi-Fi client was not available.
- Before the fix, the flexure setup fieldset measured 307 px in a 1,118 px panel because `.flexure-panel form` used `justify-items: start`; the channel grid overflowed and the form left most of the panel empty.
- Fixed in `frontend/src/styles.css` by changing that grid alignment to `stretch`; added a Playwright regression check in `frontend/e2e/gui.spec.ts`. On the deployed fixed GUI, fieldset width is 1,064 px in the 1,118 px panel.
- Playwright visited the live overview and three-point-bending screen, loaded the synthetic fixture, and completed preflight without page errors, browser console errors, or HTTP failures. The live walkthrough did not submit a run.
- The full synthetic reduction/results screen was exercised in the isolated E2E stack: 120 N observed peak, 72 MPa synthetic rule outcome, 3,000 MPa apparent modulus, force trace, calculation details, and export controls. Axe found no serious or critical violations. Desktop/mobile workflows passed.
- Rollout: GUI image `styrkeanalyse-fdm:gui-review-cc4aa68`, built from review commit `cc4aa68b22d5baa52458a0df299f44739d2c77c0`; runner remained on main and the existing shared data volume was preserved. The prior GUI container remains stopped as a rollback backup.
- Scope: confirms software behavior only. It does not validate the physical stand, calibration, machine export, direct acquisition, or cross-device Wi-Fi reachability.



### EVT-20261203-health-capability-fix-001 — Correct health metadata and update live GUI

- Date: 2026-12-03 (Europe/Copenhagen). Review branch commit: `94ad6688cf7471f17fa81027655f3f0dfb736d11`.
- Found that `GET /api/health` listed only `tensile-baseline`, despite the supported flexural workflow. Added `flexural` to the health capability list and a server regression test.
- PASS: `uv run --locked ruff check src tests`; `uv run --locked ruff format --check src tests`; full `uv run --locked pytest -q`: 237 passed, 1 skipped (solver-backed isotropic FEM image unavailable).
- PASS: rebuilt GUI image `styrkeanalyse-fdm:gui-review-94ad668`; candidate root and health both returned HTTP 200. The live GUI health payload now advertises `tensile-baseline` and `flexural`.
- PASS: Playwright against the deployed LAN URL loaded the three-point-bending view, selected the synthetic example, completed preflight, and measured the fixed fieldset at 1,064 px in a 1,118 px panel. No page, console, or request errors occurred. No analysis was submitted to the live data volume.
- Rollout preserved `recon-r4-d35cdd0-data`; runner remains on the main image and healthy. The previous layout-fixed GUI image is stopped as `recon-r4fix-ae671eb-gui-layout-backup-20261203`; the previous main GUI backup remains available.
- Scope: corrects a software capability label and verifies GUI preflight. It does not validate test-stand output, physical calibration, laboratory measurements, direct sensor acquisition, or cross-device Wi-Fi.

### EVT-20261203-flexure-gui-ux-review-001 - End-to-end GUI flow review and usability corrections

- Recorded: 2026-12-03 21:07:01 +01:00 (Europe/Copenhagen).
- Scope: visually reviewed the overview, three-point-bending setup, source-file import, channel and metadata mapping, preflight, validation recovery, synthetic analysis results, loading-window and full-trace views, provenance and exports, saved runs, study attachment, comparison setup, and narrow-screen layout. Live host walkthrough used the LAN GUI; analysis and saved-run behavior used an isolated E2E stack.
- Findings corrected:
  - Imported metadata left encoding and header-row inputs looking unset even though the reducer applies defaults. The draft now displays the actual parser defaults (UTF-8 with BOM handling and source header row 1) when omitted, preserves explicit values and nulls, and does not invent experimental origin, orientation, or specimen profile.
  - Successful save, restore, trash, copy, permanent-delete, and attach messages used error styling/semantics. They now use a green success status; errors remain alerts. Save text now tells the user how to reopen the host-saved study.
  - The file picker and result export used "Native CSV" even though the accepted source includes delimited TXT/TSV. Labels now say "Raw data file" and "Download original data file".
  - Preflight now says "File checks passed" and explains that readable-file checks do not validate the machine or its calibration.
  - Comparison now explains the reason its action is unavailable (choose a campaign, attach eligible runs, or provide both flat and upright configurations) and gives an example of pair evidence.
- Workflow assessment: the path from a raw file through preflight, reduction, result inspection, export, and study save is understandable with the added cues. A first real import still requires deliberate column/unit mapping, specimen geometry, test identity, and evidence for machine, displacement, sampling, and calibration. This is appropriate for traceability but remains the largest manual setup burden. The full-trace view preserves all rows; a point outside the loading window can stretch its y-axis, so the loading-window view is the clearer default for reading the active test.
- PASS: git diff --check (only Git line-ending warnings on two files).
- PASS: npm test --prefix frontend - 69 tests passed across 8 files.
- PASS: npm run build --prefix frontend; Vite reports the existing two lazy chunks above 500 kB, but the build completes.
- PASS: focused desktop Playwright run npm run test:e2e -- --project=desktop-chromium --grep 'save conflicts|trash, retention|analyze, inspect, recover|published flexure flow' - 4 tests passed, including default visibility, saved-run flow, comparison guidance, and published-reference separation. Axe reported no serious or critical violations.
- During test authoring, two early runs exposed stale test assumptions about the newly visible default and about opening a saved study before expecting attached runs; those assertions/steps were corrected. One later run had a stale success-toast role expectation; corrected. The final focused run passed.
- Scope limit: this verifies software behavior on synthetic/reference data only; it is not evidence of a real rig export, physical calibration, sensor acquisition, material behavior, or laboratory validity.

### EVT-20261203-flexure-gui-rollout-002 - Final GUI flow corrections and live verification

- Recorded: 2026-12-03 21:26:31 +01:00 (Europe/Copenhagen).
- Final source commit used for the live GUI: cf08aed871d7450ffeda03b204ae35bae9a91b8c on codex/flexure-gui-review-20261203, based on main. This review branch remains unmerged and unpushed; GitHub main is unchanged.
- Final copy corrections use source-neutral wording for the flexure workflow so lab exports and published reference files are both described accurately. The overview now promises traceable bending results from source data. The synthetic input helper distinguishes its built-in file from a file selected in the browser. Non-laboratory strength cards say "Nominal flexural strength"; "Qualified flexural strength" remains reserved for laboratory-origin runs.
- PASS: final focused desktop Playwright suite at this source state - 4 passed (study conflict/copy, retention and restore, synthetic analyze/reopen/compare guidance, published file mapping and comparison separation). The synthetic result screenshot covers the complete results page. Axe reported no serious or critical violations.
- One intermediate published-flow run failed because its assertion still expected the former "Qualified flexural strength (nominal)" heading. The UI was intentionally changed to "Nominal flexural strength" for published data; the assertion was updated, and the final four-test run passed.
- PASS: frontend unit suite earlier in this review - 69 tests across 8 files. The final image build also ran the TypeScript/Vite production build successfully; Vite continues to warn about the existing FemWebGLScene and ResultsChart chunks above 500 kB.
- PASS: final host-side Playwright walkthrough against http://192.168.1.29:18522 returned HTTP 200, showed the revised overview and built-in-source helper, exposed parser defaults utf-8-sig and header row 1, and reached "File checks passed". At desktop 1280 px and mobile 390 px, document width matched the viewport; there were no page errors, console errors, or failed requests. No analysis was submitted against live study data.
- Rollout: GUI image styrkeanalyse-fdm:gui-review-cf08aed is healthy on 192.168.1.29:18522. /api/health returns status ok and advertises flexural support. The runner remains on the main image; the existing recon-r4-d35cdd0-data volume is still mounted. Previous GUI containers remain stopped as rollback backups.
- Access diagnosis: the cloud browser is outside Marcus's private LAN. The GUI is published on the host's private address; host-side Playwright on Marcus's PC reaches it successfully. Cross-device Wi-Fi access was not tested from a second client.
- Scope limit: this is GUI/software verification with synthetic and published-reference examples only. Real test-stand export, physical calibration, ESP32-family acquisition, and laboratory validation remain pending. The first real dataset still needs deliberate channel/unit mapping and specimen/test/evidence metadata; this is the main remaining manual setup burden.

### EVT-20261204-flexure-headline-durable-attempts-001

- Base: the Windows GUI revision `4073c75`, recovered from the local review branch and tested in a separate Linux checkout. Neither the live deployment nor the render queue was modified.
- Published results headline the observed peak nominal stress. The result details retain a distinct, unavailable project-qualified strength metric. Synthetic strength is labelled as a reducer-rule outcome; laboratory labels and calculation rules are unchanged.
- The runner seals source inputs and records a private attempt intent before acknowledging new jobs. A restart picks up not-yet-started jobs under their existing IDs and links already-committed results without recomputing. An interrupted active job is recorded as failed with its inputs preserved, making it eligible for **Retry saved inputs** without claiming that the old stage finished. Wait for any old stage to stop before retrying. Older jobs that had no saved intent are not recoverable. One runner per data volume remains the supported configuration; there is no solver checkpoint recovery.
- PASS: `ruff check src tests`, `ruff format --check src tests`, and `pytest -q`: 241 passed, 1 skipped (requires the solver-backed M4 image). Frontend: 72 unit tests and the production TypeScript/Vite build passed.
- PASS: two targeted Chromium workflows (published-reference and synthetic flexure) used the real API and experimental reducer through an isolated host executor. In a separate HTTP test, the runner process was killed with one job active and one queued, then restarted on its temporary data directory. The queued ID finished, and the active job could be retried without reupload. Both recovered calculations preserved the CSV digest and returned the expected synthetic 120 N peak.
- Not verified: Docker restart with an actual detached solver container, redeployment on Marcus Computer, and acquisition from the physical rig. The first native export is still needed to establish a reusable machine mapping.

### TEST-20261204-so3a-dataset-audit-001 - Published dataset import

- Ran the audit on Marcus Laptop in an isolated checkout of main `daba3de`; the original archive stayed unchanged. Verified all 247 listed SHA-256 checksums.
- All 179 Harvard and 30 DTU native records passed the reducer. Peak forces matched an independent parse; DTU group means and sample SDs matched the bundle arithmetic with per-specimen geometry and the spans in paper Table 5. Harvard geometry is not a specimen-level strength oracle. Through an explicitly labelled workbook-to-CSV adapter, all 35 kaolin peak nominal stresses matched the workbook formula fields.
- All 419 GLARE curves passed CSV parsing. Eighteen of twenty rammed-earth files initially failed at one duplicated timestamp each. Verified all 18 repeated data rows were exact matches across every column. Added a published-only, opt-in mode that retains those rows and shows the count/data-quality notice. All 20 then passed the parser with no source edits. Conflicting repeats and backwards timestamps still fail; laboratory and synthetic files cannot opt in. Notched and CMOD channels were never treated as measured midspan deflection.
- Full regression: 239 Python tests passed (one solver-image test skipped), Ruff clean, 67 frontend tests and Vite build passed. Two Chromium flows exercised the generated duplicate-row case and an authentic Harvard import through real local APIs and the experimental reducer. The browser test substituted a host executor for Docker; it did not test deployment, calibration, or the real rig.

### EVT-20261204-so3a-live-deploy-001 - Deploy and rerun published reference

- Rolled out the GUI, runner and reduction stage from clean source revision `a400d612d2e587b0d31177099cfca167b30ba226` on Marcus Computer. Existing saved data remain in the same volume; a pre-deploy data archive and the previous containers were retained for rollback. The optional isotropic FEM stage and separate Blender queue were unchanged.
- The candidate Docker runner and reduction stage reproduced the Harvard TXT peak in isolated storage before cutover. The live GUI and runner then reported healthy.
- PASS: Chromium submitted the original `3-Pt-Bending_PLA_02mm_(10).TXT` through the live GUI with a Windows-1252 tab-delimited mapping and explicit units row. 2,273 loading samples, observed peak **188.479 N** at source row 1968, observed peak nominal stress **75.097 MPa** with reported geometry, and qualified project strength unavailable. Source SHA-256 `AB8BDD297C9BA29467D54893B0A061B87875D33BDC0CB96AAECFAEA1844C0568`.
- Published reference run: `122c4a5f-d8f1-5ac0-beb5-52a9d68f8f5a`. It was not attached to any study or qualified as project laboratory data. This verifies import and reduction, not specimen-level geometry, rig calibration, or material behavior.

### EVT-20261204-overnight-flexure-gui-001 - First review round on the overnight branch

- Branch `feat/overnight-flexure-gui-20261204`; base `7b6e267`. The branch is separate from main and the deployed `a400d61` software. No live study data or render settings are part of the checkout.
- Put bending first in navigation and retained the overview and tensile deep links. Added a versioned, allowlisted CSV mapping preset. The preset does not carry specimen IDs, dimensions, origin, calibration, source rows, or raw data. Replacing a source with existing metadata requires a conscious decision; a fresh-acquisition path keeps the mapping and resets the evidence.
- Added a capped original-line viewer and normalized loading-window check. The largest mapped force shown before analysis is explicitly not an eligible or qualified peak. The result graph can switch between force–deflection and force–time; short reports include data origin, provenance, units, and withheld metrics.
- Added signed loading-window net work with force/displacement and continuity gates. Do not call it fracture energy. The synthetic golden check gives 0.26675 J; external published displacement is not used to qualify work. The reducer is v1.5.0. Orientation comparisons do not pool differing reducer versions, and the GUI detects duplicate specimen IDs before submitting a pair.
- First-pass verification: Ruff and format clean, 253 backend tests passed and one solver-image case skipped; 83 frontend tests and production build passed. Isolated Chromium exercised source/row preview, synthetic and published reduction, HTTP-LAN hashing, storage/navigation on a narrow viewport, both chart axes, report download, and a matched synthetic flat/upright comparison with a correct −10 N observed-peak contrast and evidence export. The first-pass browser harness used a real reducer through a host executor; Docker candidate testing is separate.
- Remaining gate: first real rig file with current calibration, channel/unit evidence, trace/row verification, and physical instrument acceptance. The synthetic and Harvard checks do not replace it.

### EVT-20261204-overnight-flexure-gui-002 - Enforce source separation in comparison API

- The GUI already omitted published reference runs from project-comparison selection; the server now enforces the same rule and rejects mixing synthetic and laboratory origins in one request. The offline reporting function can still summarize published groups, but cannot emit them as project contrasts.
- Focused synthetic matched-pair and published-reference browser checks pass, including the published-run refusal at the underlying API. The full backend suite remains 253 passed, one solver-image case skipped.

### DEC-20261203-calculix-orientation-001 - Optional directional coupon simulation and replay

- Based on published-provenance `main` at `daba3de8921f2c49cabd66a7f087cfce115bf64f`. Reviewed the older simulation-roadmap branch and MIT-licensed PLA FEA Autoresearch's CalculiX deck and toolpath driver. Reused the workflow pattern, not its fixed dimensions, material card, campaign driver or archived evidence. The closed-form reference did not require Wolfram.
- New standalone `flexure-calculix` case pair rotates one explicit orthotropic card on one rectangular mesh and writes reactions, complete displacement and longitudinal stress fields, VTU, replay JSON and artifact hashes. It does not modify the stable flexural reducer or runner allowlist.
- The initial C3D8 verification case was 11.2% stiffer than Euler–Bernoulli on the coarse mesh. A same-mesh C3D8I probe reduced this to 0.16% for the synthetic isotropic reference. C3D8I is used in the branch; this is a numerical verification of that fixture, not a claim for arbitrary meshes or real material.
- CalculiX 2.23 (Debian sandbox binary): isotropic stiffness 34.124 N/mm versus 34.180 analytical; flat/upright isotropic ratio 1.0; directional upright/flat ratio 0.50201 at 32 span cells and 0.50225 at 48. Vertical reactions balanced within the checked tolerance. Constants are illustrative, not laboratory PLA values.
- PASS: Python Ruff lint and format checks; 252 pytest passes with actual CCX and Blender available. One existing Docker-backed isotropic container test skipped because its image was not configured in the cloud. CI now runs the new real-CCX test if the Ubuntu package installs.
- PASS: 70 frontend unit tests and production build. Real CCX pair imported in secured local Chromium/Three.js test with both orientations, orbit/reset, predicted forces and synchronized scrubbing. Targeted checked-in Playwright non-WebGL test passed against the built GUI; the production LAN stack was not changed.
- PASS: Blender 4.3.2 saved and reopened both real solver replays; the sealed synthetic reduction also drove a cached flat replay's eligible chord without a new solve. The scene uses named CAD anchors and placeholder supports/nose. No finished rig CAD, fracture, voxelized toolpath, physical calibration or automatic GUI-to-solver job submission is included.

### TEST-20261203-calculix-animation-002 - Paired film, layer visibility and display controls

- Based on branch commit `73373c88c1fb31b259e12e74bf61fe296f813667`. The two films use a fresh CalculiX 2.23 solve and Blender 4.3.2 plus FFmpeg. Reviewed the first true-scale cut from decoded frames: deformation was difficult to see and the camera obscured the tensile face. Revised the camera, added a declared 4× display-only deformation option, fixed signed MPa legend and synchronized force/deflection readouts. The equal-deflection and equal-force modes use the same validated linear reference and never scale beyond it.
- Reworked after viewing the first paired layer cut: 0.2 mm layer lines were too small in the full shot. Final export includes a 2.5× layer detail from each actual rendered frame, with horizontal flat lines and vertical upright lines. Decoded and visually checked unloaded, equal-displacement hold, equal-force hold, and return-to-zero frames. Final H.264 exports: 242 frames / 10.08 s and 61 frames / 5.08 s, 1280 × 720. The film geometry, layer pitch and material remain illustrative; no physical sample validation.
- Blender's packed layer texture follows the undeformed coordinates of each print axis. Verified both real solver .blend files reopen and disabling the stress display keeps their deformation. Also verified commanded-layer extraction and a stress-off .blend using synthetic G-code: 19 flat and 399 upright internal planes. User's actual G-code was not supplied, and this feature does not reconstruct bead-by-bead geometry.
- Browser adds independent stress-map and illustrative layer-guide toggles plus playback speed and pause/resume; actual solver output verified in Chromium with WebGL and fallback was exercised. PASS: 70 frontend tests, production build and targeted Playwright. PASS: Ruff plus 257 pytest tests with real CalculiX and Blender installed; the existing Docker-backed M4 test remains skipped in this cloud environment. No LAN deployment.

### TEST-20261204-overnight-002 — Submit the real Orca pair from the replay page

On an isolated Chromium → GUI → runner stack, submitted the original 20-layer flat
and 400-layer upright Orca files with the illustrative material card. The stage
ran the pinned VOLCO reconstruction and actual CalculiX locally through a test
executor (not Docker). The browser opened the digest-verified replay in two WebGL
panes and recovered the same saved attempt after a page reload. At 0.35 mm the
readouts were 11.598 N flat and 5.446 N upright. Tests: 284 Python passed, including
two physical-solver numerical checks; 1 optional isotropic Docker verification
skipped; 86 frontend tests and the production build passed. A separate unit test
confirmed the normal measurement worker remains available during a research job.
The optional image recipe and resource limits are present; Docker execution of
this new stage still needs verification. No physical calibration, crack or
failure load is inferred, and the live lab workflow was not changed.

### TEST-20261204-comparison-export-001 — Export the sealed orientation comparison

From the bending run library, generated a Markdown report from the captured
submission and the server's matched groups. The export does not recalculate
group statistics or replace the JSON audit. It preserves metric-specific valid
and withheld counts, distinct recorded measurement setups, signed contrasts,
supporting Run/processing IDs and raw checksums, and a synthetic-only warning.

PASS: `npm --prefix frontend test` (88 tests, including two new formatter
regressions) and `npm --prefix frontend run build`. The extended comparison
Playwright test passed in isolated Chromium against the actual GUI and native
runner APIs running the real reduction stage with temporary data, not Docker.
It used two synthetic runs derived from `examples/flexure/golden.csv`
(SHA-256 bc16d9483d04b899c015f9f542cd82f0a0bbfba2315e97648099a0e7e64bbc5a)
with an observed force contrast of −10 N. It downloaded both formats, checked
the original evidence reference and both saved Run IDs, copied through the
clipboard-unavailable fallback, and confirmed that changing the evidence
clears both export buttons. This does not establish laboratory calibration,
repeatability, or causal attribution of orientation effects.

### TEST-20261204-overnight-005 — Separate material and geometry choices in the replay

Added two explicitly unmeasured material cards and independent voxel and FE
resolution selectors. New replays carry the entered material constants, solver
version, fit geometry and original G-code hashes, and the runner checks their
binding to the sealed inputs. Older replays remain readable. An isolated Chromium
submission of the real pair with the isotropic card reached the actual CalculiX
stage and returned 11.632 N flat, 10.857 N upright at 0.35 mm, with both material
axes displayed as 3.5 GPa. Observed the correct sources and discretization
controls and re-opened the saved attempt after a browser reload. This reproduces
the previous geometry-only same-material check, not an experiment. 89 frontend
tests, production build and 18 focused Python checks passed.

### TEST-20261204-overnight-004 — Add a data-independent container canary

The simulated straight-road fixtures were run with the pinned VOLCO and actual
CalculiX through the native solver CLI: at 0.35 mm, flat 11.07546 N and upright
4.999225 N. This only tests synthetic plumbing. The opt-in automated check
submits the same generated pair via the real Docker stage, verifies each G-code
digest, verifies the replay artifact, and asserts the run has no fracture result.
Cloud Docker was not available locally; exercise the container in hosted CI.

### TEST-20261204-overnight-006 — Integrate the paired-solver canary and record Windows Docker evidence

Integrated the separate Docker canary from `679d1500ccb172f32eed37a68c6728a921d9f59f`
into the material-evidence checkpoint `e94746b443140b93857b7440f78f51073aada44e`.
The historical development log and the material-card, grid and provenance
documentation are retained. The canary tests the production Docker executor
with temporary test storage and two generated straight-road coupons. It checks
the paired G-code digests, the returned replay and its provenance, and that the
result does not claim a fracture prediction.

- **Windows Docker, passed 1/1 in 39.19 s** on Marcus Computer at the separate
  canary checkpoint `73afe60`.
- **Windows Docker, passed 1/1 in 36.51 s** on Marcus Computer for the
  material-evidence source (`e94746b`, published as `fe45ba6`) plus the same
  separate test. Both runs used `DockerStageExecutor` and isolated storage.
- **Cloud focused check, passed:** Ruff lint and format checks on
  `tests/test_{toolpath_flexure_container,toolpath_job,toolpath_flexure,calculix_flexure}.py`;
  pytest on those four files passed 18 tests with the available CalculiX binary.
  The opt-in Docker canary was skipped on cloud because no test image was specified.

These are isolated test results, not a hosted CI result and not a test of the
live GUI, a real rig, measured material constants or fracture. Record the
separate Windows GUI acceptance results against the exact tested source and
container revisions, exercised browser flows, and their evidence location when
verified. Do not infer the browser results from this container canary.

### TEST-20261204-overnight-007 — Windows Docker browser acceptance

On Marcus Computer, built the GUI, runner and experimental reduction images from
the exact published source revision `fe45ba6`. The candidate used a test-only
Docker network and an independent data volume. The old live GUI and its storage
were never targeted. This integrated checkpoint has the same application source;
only the build workflow, canary test and documentation differ.

- **10/10 Chromium desktop/mobile candidate regressions passed**, including the
  Danish-locale CSV workflow and both matched-report exports (Markdown and JSON).
- **1/1 additional genuine Harvard browser rerun passed.** The result kept its
  published-reference origin and was excluded from project comparisons.

This is isolated browser acceptance, not live deployment or physical-rig
validation. The native browser-to-CalculiX test with the actual Orca pair and
the synthetic Docker executor canary remain separate evidence.

### TEST-20261204-overnight-007 — Windows browser to Docker solver and verified download

In a fresh test-only study volume on Marcus Computer, Chrome submitted two
generated G-codes through the containerized GUI and runner at fe45ba6. A separate
Docker stage reconstructed and solved the pair; both WebGL views displayed
11.075 N flat and 4.999 N upright at 0.35 mm with the illustrative card
(0.10 mm voxel pitch; 0.50 mm FE cell edges). The downloaded replay retained both
original digests and the research-only material evidence. Reloading the browser
and following the saved attempt worked. Visually inspected the completed view.
This verifies installed software on synthetic inputs, not measured PLA or
fracture. The live GUI, existing study data and Blender queue were not changed.

### UI-20261204-overnight-008 — Export a portable bending-trace figure

A finished run can export a vector report figure from its selected axis and
loading/full-trace window without inheriting browser width or zoom. The figure
retains source origin, units, evidence markers and key, exclusions, display row
count, Run ID and source SHA-256. The on-screen PNG and authoritative trace and
metadata downloads remain unchanged. No reducer or solver changes.

- The frontend suite passed 89/89 and the TypeScript/Vite build succeeded.
- A separate localhost stack with fresh temporary storage ran the mobile
  Playwright group against the native experimental reducer, 3/3 passed. The
  report test downloaded both views, checked the time-axis export as valid SVG
  with fixed width, labels, origin and a full digest, and retained both exports.
- Opened both downloaded SVGs in Chromium and visually checked axes, evidence
  key, labels and provenance; the full-trace branch correctly shows the
  deliberately large synthetic outside-window outlier. These are synthetic
  software checks, not a physical test-stand result.

### UI-20261204-overnight-009 — Plot specimen spread within matched setups

The campaign results now plot eligible individual values by orientation, their
recorded means, counts and the signed descriptive contrast. Each plot and SVG
shows one setup, with the same setup ID as the Markdown report. No averaging
across test setups, no mixing reference or withheld rows, and no implication of
uncertainty or significance from the mean marker. The specimen table remains
available as the exact-value view. No reducer or solver changes.

- 92/92 frontend tests and the production TypeScript/Vite build passed.
- Isolated native reduction plus two Chromium scenarios passed: synthetic
  120 N / 110 N pair, both specimen markers, −10 N contrast, valid SVG and
  390-pixel no-page-overflow check; published-reference flow still cannot enter
  the matched comparison. Selection edits removed the previous figure/export.
- Manually inspected the exported synthetic SVG. No live deployment,
  field measurements or material validation.

### UI-20261204-overnight-010 — Show the replay's nominal chord coverage

The old 0.35 mm replay cannot display the full nominal 0.08533–0.42667 mm
SOP chord for the 64 mm span and 4 mm loaded depth. The viewer now states the
nominal endpoints and whether the solved range reaches them. The protocol guide
separates this geometric check from qualification of measured data or calibration.

- 93 frontend tests, the production build and the no-WebGL Chromium replay
  regression passed. In a separate WebGL check, both results from the actual
  flat/upright Orca pair showed the correct partial and full coverage messages.
- Independently reran CalculiX 2.23 at 0.45 mm on the same hashed 0.05 mm occupancy
  and 0.40 mm FE mesh with the illustrative card: 14.91144 N flat and 7.001688 N
  upright. Each stiffness matched its 0.35 mm counterpart within 0.0001%.
  This confirms numerical scaling in this linear model, not material behavior.
- Visually inspected the 0.45 mm browser replay. The actual rig, active Blender
  queue and live application were not used or changed.

### TEST-20261204-overnight-011 — Complete the real-Orca grid and material matrix

Reconstructed both original inputs anew using the pinned adapter at both
available voxel pitches; ran eight paired CalculiX 2.23 jobs with two FE edge
lengths and two material cards. Verified original and occupancy digests,
reaction balance, source/replay forces, reference displacement and reported
stiffness calculation. The audited CSV and reproduction recipe are in
`evidence/toolpath-grid`. Across settings the isotropic orientation gap was
5.56–6.66%, versus 52.50–53.04% for the illustrative card. Coarse versus fine
grids change numerical stiffness little here, not necessarily stress extrema.
No software, deployment, actual materials or fracture data changed.

### UI-20261204-overnight-012 — Include worked substitutions in the individual report

The individual Markdown report now includes available, internally consistent
bending moment and nominal stress equations with the actual sealed force,
dimensions and source rows. It includes the chord endpoints, evidence rows,
stiffness, rigidity and apparent modulus when present. Worked examples never
replace withheld values or reclassify observed peak stress as material strength.
The metric table continues to carry the canonical values and qualification.

- Production build and 94 frontend tests passed; the complete Python run passed
  284 tests with two optional Docker guests skipped in this cloud environment.
  Earlier tests exercised the toolpath Docker guest separately on Windows.
- 11/11 selected desktop/mobile bending and navigation scenarios ran against
  the isolated native reducer. Verified exact worked numbers in the downloaded
  synthetic report, chart and matched figure exports, Danish CSV/presets,
  published-reference segregation, storage navigation and fallback replay.
- Test data and figures are software evidence only. No live deployment,
  fixture measurements or PLA calibration.

### TEST-20261204-overnight-013 — Rehearse CLI fallback for the lab day

On the isolated worked-report source checkout (remote 38a1c2b, local db516de),
used the installed locked Python environment with this checkout's `src` on
`PYTHONPATH` to invoke `python -m fdm_strength.cli`: `inspect` on
`examples/flexure/golden.csv`; `flexure` with its corresponding JSON sidecar;
`flexure-replay` on the generated bundle; and `flexure-campaign` on that
bundle with `--depth-step-mm 0.05`. The golden source digest was
`bc16d9483d04b899c015f9f542cd82f0a0bbfba2315e97648099a0e7e64bbc5a`.
All four commands succeeded; replay reported 120 N, 1,920 N·mm, 72 MPa,
29.296875 N/mm and 3,000 MPa, with no observed break endpoint. The campaign
produced specimen/group CSVs, a trace SVG and its copied evidence bundle.
An appended newline in a separate copy of the source caused replay to
reject the bundle (nonzero exit, SHA-256 or size mismatch), as intended.

The lab-day quickstart links the physically supervised pilot, GUI report
outputs and the CLI rescue route. Documentation only; no new application
code, physical validation, or changes to the live service.
