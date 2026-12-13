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


### EVT-20261206-flexure-conditional-response-001 - Conditional flexure response and analysis catalogue

- Date: 2026-12-06 (Europe/Copenhagen). Branch: codex/flexure-conditional-trends-browser-20261206. Base: origin/main at daba3de8921f2c49cabd66a7f087cfce115bf64f. The working tree is isolated on Marcus_Computer; the live deployment and main branch were not changed.
- Added a formal flexure-trends runner operation. It consumes completed immutable specimen Runs, fits a first-order log-linear focal-factor × moderator interaction, estimates a finite percent-change contrast over observed support, and writes model terms, robust confidence intervals, supported response-grid points, inclusion/exclusion records, warnings and provenance to a formal result artifact.
- Cohort gates keep origin, campaign, material form and evidence type separate. Only one primary reduction per specimen is accepted. Group summaries, digitized curve points and derived geometry are not treated as specimen replicates. The conditional model is separate from study-level meta-regression.
- Added specimen metadata controls for evidence, study/group, material form, material and manufacturing batches, geometry evidence, process settings, conditioning and source location. The existing required print_run_id field is presented as a production / print batch ID for use with non-FDM cohorts.
- Added the GUI analysis controls, conditional-effect and fitted-response charts, model-term/diagnostic tables, and JSON/CSV downloads. Added a catalogue for analysis Runs, saved study workspaces and execution attempts, with search, filters, pagination, artifact downloads, linked upstream Runs, JSON inspection and historical trend charts.
- Added the response-analysis design and usage note at docs/sop/Conditional_Flexure_Response_Analysis.md and linked it from the SOP index and active workflow. Harvard raw parsing, Kaolin formula arithmetic and A01/A02 comparison remain distinct source-adapter roles; this branch's generic model does not itself implement those dataset-specific importers.
- Added NumPy and SciPy to the exp-reduction dependency group and lock. Updated .env.example and all three Compose lock-hash defaults to the LF-working-tree SHA-256 3d5cabab80993dae8a24840d265d967aa4de52ef53c64dc76adc4df864038fb0.

### CHECK-20261206-flexure-conditional-response-001 - Static verification on the branch

- Revision context: branch codex/flexure-conditional-trends-browser-20261206, based on main daba3de8921f2c49cabd66a7f087cfce115bf64f; checks were run against the edited working tree before commit.
- PASS: uv run --locked ruff check src.
- PASS: uv run --locked ruff format --check src (36 files already formatted).
- PASS: npm ci --prefix frontend (112 packages installed; 113 audited; 0 vulnerabilities reported).
- PASS: npm run build --prefix frontend (TypeScript compile and Vite production build; Vite reported existing large-chunk warnings for the FEM/results chunks).
- PASS: git diff --check. Git emitted a non-fatal LF-to-CRLF working-tree warning for frontend/src/workbench.css.
- The first static pass surfaced Python formatting/lint issues and three frontend type mismatches; these were corrected before the final passes above. The first frontend build could not start before npm ci installed the lockfile-pinned packages.
- No Python or frontend test suites were run. No Docker image was built, no live deployment was changed, and no experimental or published dataset was fitted in this pass. Consequently there are no measured trend estimates yet; model behavior still requires numerical validation and review against eligible specimen records before scientific interpretation.


### CHECK-20261206-flexure-trends-container-builds-001 - Isolated image build verification

- Revision context: branch codex/flexure-conditional-trends-browser-20261206, based on main daba3de8921f2c49cabd66a7f087cfce115bf64f. Builds used GIT_COMMIT=daba3de8921f2c49cabd66a7f087cfce115bf64f and GIT_DIRTY=true, then received unique codex-flexure-trends tags. No container was started and no active image tag was replaced.
- PASS: built docker/runner.Dockerfile as styrkeanalyse-fdm:codex-flexure-trends-runner, image sha256:24ec2e37eb670ad80e1c489555c63f59fb9171ac21bef81c5c7b6aebb9b50d0b. The runner receives the lightweight flexure_trend_models schema without importing NumPy or SciPy.
- PASS: built docker/exp-reduction.Dockerfile as styrkeanalyse-fdm:codex-flexure-trends-exp-reduction, image sha256:4fe0f1d513ebc1af260cd0896e42dfac56cefa6301f4be6d11e83e3aa7b503ac. The build installed pinned NumPy/SciPy and verified uv.lock SHA-256 3d5cabab80993dae8a24840d265d967aa4de52ef53c64dc76adc4df864038fb0; it copied both trend modules.
- PASS: built docker/gui.Dockerfile as styrkeanalyse-fdm:codex-flexure-trends-gui, image sha256:9594efe800300b6efb9f8aa64f388056c32d3a6d6b80921e13d627147754f714. The in-image TypeScript/Vite production build succeeded; existing FEM/results large-chunk warnings remain.
- PASS: final uv run --locked ruff check src; final uv run --locked ruff format --check src (37 files already formatted); git diff --check.
- Correction to CHECK-20261206-flexure-conditional-response-001: its statement that no Docker image was built was true when first recorded, but is superseded by these isolated build results. The new image tags are local build artifacts only; this is not a runtime or end-to-end execution check.
- No test suites were run and no analysis was fitted to a dataset. Statistical behavior and source-specific importer mappings remain unvalidated.

### FIX-20261206-flexure-trends-review-001 - PR 18 evidence and catalogue corrections

- Follow-up to the independent review of origin head `3fcdf8b467ace9fe40150bb5e4f704c73e2d063c`. Changes are on the PR branch only; main, deployed services, and laboratory data were not changed.
- Distinct real acquisitions require known native identity and one specimen per source trace. The model now refuses duplicate stable/native/original IDs or real source content, and enforces a single comparable study, material and measurement protocol. Unmodeled variation, missing metadata and batch limitations are reported.
- Predictions are gated inside the actual joint reference stratum and labeled observed or interpolated. The report retains the reference settings, observed cells, design encoding and exact contrast endpoints. Peak force is the default; geometry-normalized outcomes show the geometry-only baseline and the corresponding direct response. The SOP's own orientation comparison and pilot are unchanged.
- Trend selections persist across the specimen library; digitized-only cohorts resolve correctly. The catalogue applies filters before cursor paging. Fresh and historical trend Runs share the evidence/report display and exports. A stale experimental-reduction image no longer advertises trends without contract 2.
- Verification in an isolated cloud checkout: 262 Python tests passed with one optional container FEM test skipped; all 67 frontend unit tests passed; the production build and scoped Ruff checks passed. Twenty-one focused model cases passed; ten targeted negative cases detected the original defects when run against the original branch. The branch does not claim any new measurements, calibration, or material-effect estimate.

### FIX-20261206-flexure-trends-rereview-002 - Independent re-review follow-up

- Three independent read-only passes checked the published first follow-up, including 21 focused model tests, four browser probes, 31 runner/catalogue tests and a local formal replay. The runner probe confirmed preserved parent IDs, refusal before execution for the unlabeled stage, and unchanged original artifacts.
- The model re-review reproduced two additional cases. Real observed-peak cohorts with mixed loading stops now fail with a counts-by-reason error. Used peak observations carry their stop reason and an explicit recorded-window/failure caveat. Count-factor contrasts search the nearest interval with actual joint support, retaining observed moderator settings omitted by a uniform grid.
- A new GUI now also checks the contract version advertised by the runner, rather than trusting a stale runner's readiness claim. Observed-only charts distinguish deliberately hidden interpolation from absent support.
- Local software verification: 265 Python passed (one optional solver-container test skipped), 69 frontend unit tests passed, TypeScript/Vite and scoped Ruff passed. The added negative cases are software regressions; no material, rig or production validation is claimed.


### EVT-20261210-blackpill-usb-acquisition-001 - Black Pill USB acquisition draft

- Revision context: isolated branch `feat/blackpill-live-usb-rig-20261210`, based on main `44f424cccbdd5e849adf2ba91affbabc3e2abb5f`. Main and the active deployment were not modified.
- Added a PlatformIO target for the STM32F401CCU6 using the STM32 Arduino core, native USB CDC, two HX711 inputs, AS5600 over I2C, STEP/DIR/active-low EN control, PB12 software stop, and newline-delimited JSON protocol v1. USB ROM DFU is the default upload path; an ST-Link environment is included.
- Added a flexure-page panel that reads the USB protocol through Web Serial, displays raw and provisional force/travel estimates, keeps one-point channel calibration drafts in browser local storage, exports a JSON profile and CSV/raw JSONL capture, and sends supervised bounded jog commands. Draft calibrations are not added as accepted experiment metadata.
- Jog commands are firmware-limited to 2,000 steps, 300 steps/s and five seconds per command. Current remains configured at the TMC2209 RP1 potentiometer. No limit switch or hardware emergency stop is claimed.
- The GUI requires a desktop browser exposing Web Serial and a secure origin (localhost or HTTPS) on the computer connected to the USB cable. The device does not use Wi-Fi.
- Source-review evidence only: PlatformIO's official board page lists `blackpill_f401cc` and DFU/ST-Link upload options; PlatformIO documents `PIO_FRAMEWORK_ARDUINO_ENABLE_CDC` for CDC on generic `Serial`; ST AN2606 lists USB DFU for STM32F401xB(C). These support the selected configuration but do not validate this specific clone's crystal, wiring or firmware image.
- Verification status: this scratch environment has no PlatformIO executable and no physical Black Pill/load rig attached; no firmware build, flash, live USB, calibration, load check or motion check was performed. No automated test suites were run. The downloaded CSV is not automatically accepted as a scientific Flexure Run or sidecar; raw capture and calibration evidence still require review.


### FIX-20261210-blackpill-usb-cdc-001 - CDC framing, liveness and build corrections

- Source review of STM32duino's USB CDC implementation showed `availableForWrite()` reports the free CDC transmit queue, which is smaller than one full JSON sample frame on USB full speed. The initial whole-frame capacity check could therefore suppress every sample. Replaced it with a bounded 2 KiB application queue that sends only as many bytes as CDC currently accepts and does not block the sensor/motion loop. The browser asserts DTR when it opens the port; the firmware discards unsent data while DTR is low. Sample sequence gaps expose dropped frames during host stalls. Reference: [USBSerial.cpp](https://github.com/stm32duino/Arduino_Core_STM32/blob/b3d1085f2575150246ccfe5641d209620f0e5e94/libraries/USBDevice/src/USBSerial.cpp) and [cdc_queue.h](https://github.com/stm32duino/Arduino_Core_STM32/blob/b3d1085f2575150246ccfe5641d209620f0e5e94/libraries/USBDevice/inc/cdc_queue.h).
- Added 100 ms sample heartbeats when neither HX711 has produced a new conversion. The per-channel `*_new` fields remain the calibration freshness gate, while reported ages continue to advance and the UI stops presenting an old force as live.
- The first PR verification run completed with the existing 69 frontend tests passing, but the frontend build failed on missing imports and a TypeScript `TextDecoderStream` generic mismatch. Added the imports and switched to incremental `TextDecoder` decoding over the byte stream. The workflow is expected to rerun on this follow-up commit; its outcome is not yet known.
- No firmware build, flash or physical sample/motion validation was performed. These changes are based on code and upstream source inspection only.


### FIX-20261210-blackpill-capture-context-001 - Export acquisition context and add firmware build gate

- The capture CSV now carries the active session-zero values, draft calibration zero/loaded/reference values, calibration IDs/timestamps, screw pitch and encoder sign alongside raw frames. Downloaded profile JSON also includes the current session zero, so the estimates can be traced back to the settings used.
- Added a path-filtered GitHub Actions job to compile the PlatformIO Black Pill target on pull requests and main-branch changes. This checks compilation; it does not flash or physically validate hardware.
- The current scratch environment still has no PlatformIO installation or connected board. The new firmware build workflow is expected to run for this PR revision; its result is pending.


### CHECK-20261210-blackpill-build-and-frontend-001 - GitHub Actions software verification

- Revision context: PR #19 code head `43d2ee9b691c5a8275ca8227a07c943329f31bd1`.
- PASS: the new **Black Pill firmware** job ran `pio run -d firmware/blackpill_f401cc -e blackpill_f401cc` and compiled the USB firmware.
- PASS: in the **Verify** workflow, the Python package tests, 69 existing frontend tests, TypeScript/Vite frontend build, both Windows LF/CRLF verification jobs, and the pinned experimental-reduction image build completed successfully.
- The remaining FEM/runner image and broader verification steps were still running when this entry was added. This CI does not flash a board or exercise Web Serial with hardware.
- No physical load-cell calibration, force check, TMC motion check or endstop/emergency-stop validation is claimed. The 69 frontend tests are existing project tests; no new tests were added for the device panel.

### EVT-20261210-blackpill-sensor-only-002 - review corrections

- Supersedes the original draft's jog and PA6 EN claims. EN is PB0 in the new application and stays inactive; PA6 must be disconnected from ENN on previously wired kits. No powered move commands remain. Do not supply motor VM during bring-up. External ENN pull-up and physical reset/power-off checks are still required.
- Protocol 2 gates the client on a strict sensor-only hello and correlates encoder-zero acknowledgments and reference IDs. Adds per-channel converter timing/fault status, bounded HX711 clock highs and conservative settling, AS5600 field/read checks and invalidation on gaps or improbable changes, explicit device/wire loss evidence, and no display of frozen readings as fresh.
- Capture export pairs only within an explicit time-skew rule, distinguishes resets from clock rollover, and keeps append-only batches with raw JSONL, checksum and calibration snapshots. No readiness or approved laboratory calibration inferred from the draft profile. Each physical channel mapping must be confirmed.
- Added host firmware and frontend protocol checks, pinned the firmware platform/core, and added both firmware environments to CI. Validation below remains software-only; no flash, physical calibration, sensor timing under real USB load, nor powered rig tests.

### EVT-20261210-blackpill-lower-endstop-dryrun-003

- Added diagnostic lower switch input on PB1 (normally closed to ground, open means trip or wiring fault) and preserved PB0 ENN and the sensor-only output policy. Optional v2 switch telemetry includes state, stability and edge count; the separate PB12 flag is unchanged.
- Added a no-USB simulation: startup and independent calibration check, lower endstop approach/stop, release and repeated slow latch, park at user-set insertion clearance, then an operator-triggered simulated specimen contact check. Checks stop on wrong direction, open/stuck switch, invalid sensor or timing, force and travel limits. Virtual values are not real operating limits or evidence.
- A powered implementation still requires MCU-owned motion/interlocks, an independent stop strategy, verified switch geometry and tool clearance, calibrated sensors and a supervised bench test. No real movement or wiring was tested.
### EVT-20261210-blackpill-rig-pages-004

- Separated flexure analysis from the Black Pill USB workspace. The rig has linkable Setup, Calibrate, Homing and Capture pages, with consistent connection and motor status. USB, draft calibration and recording state persist between rig pages; visiting another workspace ends an active capture as incomplete. The scope of the rig firmware is unchanged.
- Verify run 48553645985 on 249f727 found insufficient contrast in the lower-endstop help text on both desktop and mobile. The new sensor card uses darker secondary text. Added an axe check for all four rig routes and a 390 px route/history/overflow check.
- Software verification: `npm run build` and `npm test` (88 passed); four focused Chromium Playwright checks against the built UI (mock USB zero/capture and recovery across navigation, successful and failed mock homing, responsive navigation and axe). The full backend browser stack is left to CI. No hardware movement, flashing or laboratory validation was part of this change.

### EVT-20261210-mobile-flexure-overflow-005

- GitHub Verify run 48556022155 failed `narrow flexure results expose trace rows and metric evidence` at a 390 px viewport. The new analysis wrapper had an automatic grid minimum, so opening the nominally scrollable trace table let its intrinsic width expand the whole workspace.
- Made the analysis wrapper's grid column shrinkable and retained horizontal scrolling inside the trace region. The mobile browser test now also checks that the region takes focus and scrolls horizontally without expanding the viewport.
- Reproduced the exact mobile test locally before the fix (634 px for a 390 px viewport), then passed three repetitions with the same production UI and the real reducer behind a local fixture HTTP server. `npm run build` and `npm test` (88 passed) also passed. Full Docker-backed browser coverage remains with GitHub CI. No scientific or firmware change.

### EVT-20261210-blackpill-capture-integrity-006

- On a failed IndexedDB batch, keep the already committed prefix, stop the capture, skip queued writes for it, and best-effort save an incomplete marker with the failure. An operator stop cannot overwrite that failure. Keep the download gated until finalization settles.
- Separate a normal operator stop from complete transport and storage. Known sequence gaps, malformed input, device transmit losses or formatting faults mark a capture incomplete and are shown in the Capture view. Export reads the stored marker, keys and frames from the same transaction, downgrades mismatches, and preserves recoverable raw lines and their checksum.
- The GUI states that motion commands are unavailable and only reports sensor-only firmware after identifying the device. It does not claim that physical motor-driver state is verified. No changes to firmware, motion, calibration or the reviewed flexure import path.
- Reproduced false completion on fa4b56b with both an aborted middle batch and a missing stored frame. On the fix, production build, all 88 frontend unit tests and seven focused Chromium tests passed, including aborted-batch recovery, transport errors, missing key detection, and the clean capture path. These are software checks, not physical measurements or calibration.

### EVT-20261210-blackpill-live-force-plot-007

- Added a rolling 30-second draft force plot to Setup and Capture: left support, right support, and left plus right. The total reuses the CSV pairing rule (two valid calibrated channels, at most 25 ms skew, at least one new reading). Leave gaps on invalid readings or broken continuity, blank current values on lost telemetry, and clear the graph when the calibration or tare changes. No effect on raw frame acquisition or motion.
- Clarified in the GUI and quickstart how to apply the known mass to one support and how session tare differs from the signed calibration scale. The live plot is a monitor, not calibrated peak-force evidence.
- Production build, 90 frontend unit tests and eight focused Chromium tests passed. Repeated the graph browser test three times after adding a tare check: the offset changed, sensitivity did not, and asynchronous samples left a gap in the total. No physical load or travel was validated.

### EVT-20261210-blackpill-per-cell-calibration-008

- Replaced the shared known-mass input with a separate guided workflow for each load cell. Confirm physical IDs first; each support then has its own unloaded zero, entered reference mass in kg, known-load capture, and result. Session tare remains a separate action. The existing per-device profile saves each channel's signed sensitivity and reference mass; results remain draft.
- Exercised both channels with distinct known masses and opposite raw-count polarity in a mock USB browser test; the first channel's result stayed unchanged when the second finished. Build, 90 unit tests, and nine focused Chromium tests passed. Repeated the independent calibration test three times with continuous mock telemetry. No installed load cell was calibrated.

### EVT-20261210-blackpill-host-rehearsal-009

- Expanded native coverage with targeted ADC, encoder, switch and transport faults plus four seeded 12,000-iteration stress runs. The stress script verified 6,753 complete JSON records and checked safe application output writes, 25 ADC clocks, bounded USB input, and transport recovery. The same seeds passed ASan/UBSan with leak detection disabled in the executor.
- Added a test-only bridge from the GUI's mock USB port to the real firmware source compiled as a host process. The browser exercised startup, diagnostics, both known-weight calibrations, both tares, virtual home and contact, live force, clean export, firmware reboot during a second recording and local recovery. Homing remained virtual and sent no driver commands.
- Both ARM targets rebuilt reproducibly. Inspected vector placement, DFU suffix, and startup GPIO calls; checksums and limits are in firmware/blackpill_f401cc/PREFLASH_VALIDATION.md. No production firmware changes, flash, wiring, hardware calibration or powered motion.
- Production frontend build, 90 unit tests, all ten focused Chromium tests and host checks passed locally. Full GitHub CI remains a separate check.

### EVT-20261210-blackpill-virtual-flexure-fixture-010

- Added independently timed 10/80 SPS simulated HX711 converters, phase and right-clock drift, quantization, and a selectable right-channel dropout. A test-only one-axis model adds screw reversal and play, a contact gap, frame and specimen compliance, off-centre support reactions, and a sudden irreversible load drop. Encoder counts continue to represent screw travel, not specimen deflection.
- At 10/10 SPS, the native phase sweep found zero paired totals for each tested 30–70 ms offset despite valid individual readings. The mixed-rate model yielded a 44.63 N paired peak versus a 48 N ideal modeled peak. Both are simulation-only findings, not measurements of the rig. The shipped pairing rule was not changed.
- Host checks, targeted ASan/UBSan fixture sweep (leak detection disabled), 90 frontend unit tests and all ten focused Chromium tests passed. The full browser rehearsal exercised the mechanical scenario via the host-compiled firmware and actual GUI CSV export, then reproduced a blank total with both channels reading at 40 ms phase offset. No production firmware, analysis data or deployment changes.

### EVT-20261210-blackpill-asynchronous-trend-011

- Added a delayed, explicitly interpolated force trend for asynchronous load cells. It uses measured left samples and an immediately bracketing pair of observed right samples within 125 ms. Invalid channels, missing indices, malformed input, and transport/device fault counts interrupt the estimate. No extrapolation or relaxed strict pairing.
- Raw JSONL and strict 25 ms CSV stay unchanged. Clean completed captures can export a separate aligned-trend CSV with source conversion indices and bracket width. The bundle records observed paired maximum and pair coverage/gap, with peak verification explicitly false. No live analysis treats an interpolated value as fracture-peak evidence.
- Tests: host simulator and phase sweep, production frontend build, 93 unit tests and ten focused Chromium tests passed. Host-driven browser testing at 40 ms phase verifies both valid sensors, a blank strict total, a live interpolated trend, zero paired frames in the saved capture, and a separate trend export. Real converter timing and dynamic peak capture are still unverified.

### EVT-20261210-as5600-offset-calibration-012

- Added an offline periodic angle-compensation prototype for a fixed AS5600 mount. Fit a two-harmonic residual curve against an independent shaft reference; require a full turn in both directions and separate CW/CCW held-out runs that improve beyond the reference uncertainty. Respect magnet status, raw-export integrity and explicit device/mount identity. Keep firmware, live zero, homing, displacement analysis and native exports unchanged.
- Synthetic software tests recovered a known injected 1.353° RMS periodic error to 0.025° RMS on each held-out direction, preserved turn count at wrap, and rejected direction disagreement, incomplete coverage and mismatched or damaged captures. This is not a measured error or calibration of the actual encoder. See docs/sop/AS5600_Offset_Compensation.md.

### EVT-20261210-blackpill-motor-shaft-following-013

- Marcus confirmed the AS5600 is mounted directly to the NEMA 17 motor shaft. Keep screw/nut backlash downstream, not in the relationship between emitted STEP edges and measured shaft angle.
- In the Homing preview, drop one full step from the virtual rotor while pulses and other shaft movement continue. A persistent shaft-angle discrepancy latches MOTOR_POSITION_MISMATCH with signed error and expected/measured counts; simulated command goes to zero. A one-sample spike does not latch it. These are dry-run thresholds, not settings for the assembled rig.
- On draft PR #20 base d8544cc, the new missed-step regression failed before implementation (simulation reached done). After the fix, 95 unit tests, production build, two focused Chromium tests (normal/contact and missed-step alert), and native firmware stress/virtual fixture checks passed. No live firmware, deployment, actual missed-step detection or hardware test.

### EVT-20261210-blackpill-uncoupled-motor-bench-014

- Added explicitly opt-in F401CC bench firmware based on af4c740. It can issue bounded STEP/DIR jogs, checks signed emitted pulses against the direct motor-shaft AS5600, and latches a suspected position-loss error. It stops on local inputs, link or keepalive loss, bad encoder feedback, excessive loop delay, operator stop, or deadline; watchdog reset does not resume motion.
- Default DFU and ST-Link builds remain sensor-only and matched their previous firmware hashes byte for byte. The bench build announces its own incompatible USB protocol and is restricted to supervised uncoupled commissioning. No live GUI control, physical homing/contact, force-controlled test or motor holding is enabled.
- New host regression first failed against the original sensor-only firmware. Both default sensor-only checks (48,000 stress iterations) and all 13 bench scenarios passed with `bash firmware/blackpill_f401cc/tests/run_host_checks.sh`; the bench group also passed UBSan. All three PlatformIO builds succeeded. Bench DFU SHA-256: `7a34325b7941b000d8d7190f0ac6837238eed5b1092e74c415437446d8032071`. No board flashed, driver powered, physical stop timing measured, or specimen data produced.

### EVT-20261210-blackpill-draft-integration-015

- Integration branch combines PRs #20 (simulation and force evidence), #21 (offline AS5600 compensation) and #22 (separate uncoupled motor commissioning firmware). Preserve all five original log sections in chronological order; run both the virtual HX711 phase sweep and the isolated motor scenarios from the shared host test script.
- A browser regression takes the bench-protocol hello from host-compiled firmware and tests that the sensor UI refuses it without issuing commands or enabling capture. Before the UI change the same frame showed only a generic flash prompt; now it identifies the bench firmware. The offline angle correction is not connected to the firmware, and the bench interface is intentionally not connected to the GUI.
- No changes to the existing draft heads or main; no hardware flashing, deployment, force-run evidence or physical calibration.

### EVT-20261210-blackpill-pr23-review-016

- Resolved review F01/F03/F05 in the offline AS5600 tool: independently check raw sample continuity, counters, identity and datum; bind the corrected CSV to the native capture, calibration inputs and exact analytic profile in a companion manifest. Report held-out pointwise and relative endpoint error separately. No inferred interpolation bound or live correction.
- Resolved F02 by reporting paired-force coverage over the full stored sample window, plus start/stop edges on the separate browser receipt clock where recorded. The exported observed maximum is not a verified fracture peak. Missing pairs remain blank; an entirely unpaired window is uncovered.
- Resolved F04/F06 by adding an explicit force-only capture review and preserving the original bundle alongside the derived strict CSV for reduction/replay. The 40 ms phase-offset case refuses analysis without strict force pairs; incomplete evidence is excluded from qualified results. The GUI comparison now exports a report, SVG, PNG and JSON with conditions, specimen/eligible counts, exclusions and sealed run provenance.
- Resolved F07/F08 by updating acquisition status and documenting the Python 3.12 fallback. On Marcus' computer the pre-existing GUI/runner images reported 3.12.16; the Windows fallback reported 3.12.12 and ran the golden example. The synthetic expected results are 120 N, 72 MPa and 3,000 MPa. These checks do not establish installed calibration, actual sample timing, or hardware readiness. No deployment, flashing or physical test was performed.
- Combined verification: 279 Python tests passed (container-backed FEM case reserved for CI), 107 frontend unit tests passed, and the production build and firmware host suite passed. The browser fixture now services the firmware during the virtual ADC wait, preventing test-harness-only encoder reference loss at the 100 ms continuity boundary.

### EVT-20261210-blackpill-pr23-capture-followup-017

- R1: preserve all native protocol-2 samples, same-tick order, and clock rollover. Allow nondecreasing measured milliseconds only for the verified force-only rig path. A reset/backward timeline remains an error; unrelated native CSVs still reject duplicate timestamps.
- R2: export v3 with one native JSONL copy; derive the strict force CSV with retained-frame indices. Align the recorder's frame/escaped-byte budgets and warning with browser and runner import and HTTP limits. Preserve original bytes and exclusions through reduction and replay. Legacy duplicate-CSV bundles over 40 MiB remain archival, not direct imports.
- R3/R4: requesting a replacement clears the previous source, review and preflight even if loading fails. Require all five valid v3 loss counters. Missing v2 loss counters are shown as unknown and force diagnostic-only exclusion; still check counters against native frames. No physical pilot, flash, motion or live deployment in this change.
- Verification: 288 Python tests passed (one optional Docker-backed FEM test skipped locally), 114 frontend unit tests passed, production build and firmware host checks passed, and 18 focused Chromium tests passed. Real host-compiled protocol frames with a 300 µs simulated phase offset retained both same-millisecond samples in browser and backend. A separate 50,000-frame synthetic fixture went through real GUI-to-runner HTTP preflight, queued reduction and replay in the local stage harness: 30.25 MiB original, 2.43 MiB derived CSV, 43.58 MiB request, identical retained bytes and results with unchanged peak source row. Added an exact-stage-image CI check for those cases. This is software verification only.

### EVT-20261210-blackpill-pr23-standalone-csv-018

- On PR head `8a1d2cd`, a standalone strict rig CSV could be given ordinary source metadata and pass generic preflight even when the original capture recorded a missing frame. It omitted the original integrity evidence; same-millisecond records also failed the generic timestamp rule. Synthetic v2/v3 regression tests reproduced the missing rejection before the change.
- Reject recognizable v2 and v3 strict rig CSV headers without their original rig JSON at both flexure preflight and run submission. Guide users to **Prepare capture for analysis** or the **Black Pill rig capture JSON** selector. The verified bundle path keeps loss exclusions and permits equal native millisecond timestamps. The separate CSV remains available for inspection. Header recognition prevents accidental bypass, not intentional alteration of the input or its headings; it does not prove that an arbitrary CSV has trustworthy provenance.
- Verification on the change based on `8a1d2cd`: `PYTHONPATH=src:tests .venv/bin/pytest -q` returned 293 passed and one optional container-backed FEM skip. `npm test -- --run` returned 114 passed; `npm run build`, targeted Ruff lint and format checks, and `bash firmware/blackpill_f401cc/tests/run_host_checks.sh` passed. Two initial Python failures reflected older expectations for the now-rejected standalone rig CSV and were updated while retaining ordinary-CSV duplicate-time coverage. Added a browser check for the visible instructions; the full browser/Docker checks run in GitHub CI. No hardware validation, flash or deployment was performed.

### EVT-20261211-synthetic-acquisition-generator-019 — Package V2.1 synthetic generator

- Added a self-contained synthetic acquisition generator under `scripts/synthetic_acquisition_v2_1/`. Its source bundle contains the OpenModelica source, generation inputs and synthetic truth curves. The repository excludes generated capture bundles, raw JSONL, preview CSVs and plots.
- Added local usage and interpretation guidance, ignore rules for generated outputs, and a discoverable link from the root README. The generator continues to label the data synthetic, keep peak verification false, use a force-only suggested mapping, and record the reviewed firmware/importer snapshot.
- Evidence: source inspection and packaging on base commit `c9930482a7b45145693e2d264ae930295784c8b9`. Software tests, application/importer runs, code execution against the acquisition workflow, device I/O and physical validation were not performed. The pilot and installed calibration remain pending per `Flexure_Pilot.md`.
- Follow-up: realism improvements to the simulated acquisition scenarios are a separate next change; preserve the synthetic-only evidence boundary.

### EVT-20261211-synthetic-acquisition-realism-020 — V2.2 sensor-model source recovery

- Reconstructed the V2.2 generator package on the V2.1 main baseline `c185568459f33ec7678bd85f513f378b5d62c9d3`. The earlier local-only source commit recorded as `e2a6ad5` is unavailable from GitHub after workspace cleanup, so this is a new source commit rather than a push of that original object.
- Added seeded independent per-cell sensitivity, explicit per-side polarity conventions, independently signed zero balance and sensor-error realizations; load-history creep/recovery; rising/falling hysteresis; per-run and per-cycle repeatability; temperature offset/span effects; common and independent stationary AR disturbances with a rate-invariant physical time constant; ADC input noise and signed 24-bit quantization.
- Added separate synthetic per-cell calibration and session-tare observations, and a three-cycle 0–2–5–8–10–8–5–2–0 kg sensor sweep with raw, model-truth and one-point-calibrated outputs. Every capture remains labeled synthetic with peak verification false and force-only suggested metadata.
- The SOP boundary remains unchanged: synthetic fixtures exercise workflow only. The supervised flat/upright pilot, installed cell identity and polarity, traceable calibration, fixture geometry and original physical exports remain pending. Company case, injection-moulding comparison, economics and future-technology assessment remain outside this software scope.
- Validation: source review only. No software tests, application/importer run, generator execution or output regeneration, device I/O, physical calibration or laboratory experiment was performed. The previously generated V2.2 archive was not rebuilt from this reconstructed source; its hashes should not be used as evidence that this commit reproduces it byte for byte.

### EVT-20261210-peak-evidence-and-capture-rehearsal-019

- Based on merged main `c993048`, the synthetic protocol-2 rig fixture reproduced an observed maximum counted as eligible despite unverified peak sampling. Reducer 1.4.0 retains observed values and rows but marks them unverified unless reviewed dynamic validation is explicitly attested; a sampling reference alone cannot satisfy that gate. Require a report SHA-256/reference, independent reference instrument, scope, reviewer, trial count and declared error against the declared acceptance limit. The software does not read or authenticate the report or certify the rig. Non-rig synthetic examples stay synthetic.
- Apply the same assessment to campaign summaries and conditional-response inputs, including previously saved results that have no metric reason. Carry status and evidence references into specimen rows and comparison exports, and label attestation in the GUI and exports. Preserve older source/reducer evidence; a new reducer version produces a new processing identity. Regression tests cover reference-only, failed/attested evidence, old results, trend exclusion and exports.
- Verification on this branch: `PYTHONPATH=src:tests .venv/bin/pytest -q` returned 296 passed and one optional container-backed FEM skip; `npm test -- --run` returned 115 passed; `npm run build` and targeted Ruff check/format passed. The first expanded Python run failed because older tests expected reducer 1.3.0 and omitted newly required evidence; test fixtures were updated with explicitly synthetic declarations, and the full suite then passed. No physical validation is inferred from those test declarations.
- On Marcus_Computer, the running GUI, runner and the runner's configured experimental-reduction image all report commit `aab39f3c29092987a9d54b9ecacf58c1adf7872b`; the generic default reduction tag instead points to `daba3de` but is not the image selected by the live runner. No STM32/Black Pill serial or ST-Link device appeared in the read-only Windows PnP inventory, so flashed firmware could not be verified. No update, flash or motor operation was performed.
- Synthetic browser rehearsal against the existing `aab39f3` GUI used a separate headless browser profile and mocked USB, not the physical rig. A complete 8-frame capture, reload recovery, simulated USB disconnect, incomplete 8-frame recovery and another reload passed; original and same-drive backup copies matched SHA-256. Files are in `D:\SO3A_3PB_Analysis\rehearsals\SYNTHETIC_capture_20261210_211424`. Initial two download attempts failed with Windows EPERM for Playwright's default temporary path; directing the test's download/temp directory into the rehearsal folder succeeded. These copies are not independent-drive backups; the rehearsal does not validate real firmware, measurements or hardware power-failure recovery.
- The completed and interrupted synthetic bundles were subsequently copied off-device and restored into a separate workspace; both restored SHA-256 hashes matched the PC originals. GitHub Verify run 48638226607 passed 35 browser tests but failed the published-data flow because the new "Reference instrument ID" field made the existing "Instrument ID" label ambiguous. Renamed the new label to "Independent reference device" and reran verification; this was a UI/test-disambiguation correction, not evidence of physical testing.
- Legacy saved laboratory and rig results can lack both new quality flags. Show those results as unverified under current evidence rules rather than describing them as synthetic; non-rig synthetic examples remain explicitly synthetic. A frontend regression covers both old-data cases and an attested record.


## DEC-20261213-V41-ACQ-001 — Optional V4.1 acquisition integration

- Base revision: `c0ea38d`; branch `codex/synthetic-v41-acquisition-20261213`.
  Optional new entry points only; prior defaults and main checkout remain unchanged.
- Connected V4.1's summary-anchored pre-peak model to V2.2 protocol-shaped
  acquisition, preserving separate model truth and capture metadata. Six
  hypothetical failure/termination scenarios apply independently of orientation;
  no scenario frequencies or installed-rig validation are claimed.
- Source inspection found V4 shape scores based on peak-aligned normalized
  traces and mixed external transfer. V4.1 is not that evaluated model.
  The manifest and accompanying guide explicitly limit those comparisons.
- Generated 12 cases at 10 SPS (six scenarios, two orientations), and a
  separate flat abrupt-break case at 80 SPS in fresh directories under
  `D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic`.
  `verify_v41_captures.py <run-directory>` accepted 12/12 and 1/1 against
  the branch's force-only importer verifier, respectively.
- `python -m pytest -q tests/test_synthetic_v41_acquisition.py`:
  14 passed. Earlier invocation through the SO3A venv failed because pytest
  is not installed there; the first system-Python run had a wording assertion
  failure which was corrected before the successful rerun.
- Scope: synthetic generation, numerical invariants and branch-revision
  importer verification only. No browser end-to-end execution, firmware test,
  physical calibration, independent material validation, or safety validation.
  The inherited sensor lag/ripple and all failure-tail parameters remain
  assumed. Peak verification remains false.


## DEC-20261213-PREHARDWARE-PUBLISHED-002 — Published-shape acquisition rehearsal

- On the isolated `codex/synthetic-v41-acquisition-20261213` branch, added a
  generator reusing V4's transformed Harvard PLA loading and post-peak traces,
  with the existing V3/V2.2 acquisition simulation. The Harvard source has
  unknown orientation. No synthetic source mode is assigned a probability.
- Inspected SOP Space research pages and the newer 27-curve orientation
  digitization pack in the analysis workspace: its README identifies
  digitized figures, missing/occluded portions and sequence proxy rather than
  recorded time. These are comparison context, not fabricated raw dynamics.
- Generated six aligned 10 SPS captures, three observed-tail categories in
  each assumed orientation, and six drift-stress captures. The force-only
  capture verifier accepted both sets 6/6; app preflight and `reduce_flexure`
  completed for all 12. None used a real rig or browser.
- Aligned strict-pair availability was 99.5–99.8% of sample frames; the
  illustrative mismatch case produced 10.3–21.0%. The reducer flagged all
  selected default full-run windows as observed-only incomplete loading; its
  current gap predicate treats any missing force row in the loading window as
  a gap. For example, an aligned run had three blank paired-force frames after
  2 s, in addition to startup blanks. This does not establish a hardware defect
  or a need to relax the analysis gate; investigate window selection and real
  timing before changing qualification logic.
- The first broad pytest run lacked PYTHONPATH and stopped at collection; the
  next had 36 passes and one native-host compile failure under the system PATH.
  A rerun includes the UCRT toolchain on PATH. The test verdict is recorded in
  the final task report. No physical validation, certified peak capture, or
  specimen-deflection/modulus channel has been established.
- Rerun with `PYTHONPATH=src` and `C:\msys64\ucrt64\bin` on PATH: `python -m pytest -q tests/test_prehardware_readings.py tests/test_synthetic_v41_acquisition.py tests/test_rig_capture_import.py` — 37 passed, 4 dependency warnings.
