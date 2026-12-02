# R4 release-development review

| Field | Value |
| --- | --- |
| Prepared | 2 December 2026, Europe/Copenhagen |
| Repository | MarcusFunt/StyrkeAnalyse-FDM |
| Branch | fix/reconcile-prehardware-r4-diagnostics |
| CI-verified code/config snapshot | 739677f3cf32e7e00dd933573d9d90968c009e4b | Full Verify run 46902123726 passed on this snapshot; the following commit records the result and updates review status. |
| Requested reference commit | d45a5e7c2c305d38e3408e3f80ee548d57aa9e7b |

## Executive disposition

The branch has strong software evidence for the Windows job-store race fix and for the synthetic flexure workflow. Its current classification is **software prehardware release candidate**. The cross-platform lockfile correction passed GitHub Verify run 46902123726 on code/config commit 739677f3cf32e7e00dd933573d9d90968c009e4b. It is **not an experimentally validated or SOP-results release**: the project still lacks an accepted native machine export, installed calibration evidence, supervised pilot results, and physical review.

The review traced the lock digest mismatch to line endings, not to an incorrect Linux fallback. The Windows worktree originally checked out uv.lock as CRLF and hashed it to 08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd, while the committed LF blob hashes to 3f0a1a642abc5033dc132098cfbe78e315231b9ed0ff3a3a344cd9522ee5bf3c. CI on 81a5897 caught that a Windows-specific Compose default fails on Linux. The follow-up pins uv.lock to LF in .gitattributes, sets .env.example and all three Compose defaults to the canonical 3f0a1a642abc5033dc132098cfbe78e315231b9ed0ff3a3a344cd9522ee5bf3c digest, and adds Linux and Windows checks.

The external datasets in Drive are useful as software fixtures, with a clear qualification: the five-record Best5 bundle and the larger Dataverse archive come from the same publication and must not be presented as independent validation. The current flexure parameter schema also cannot honestly identify a published record: source_origin accepts only synthetic or laboratory, and orientation accepts only flat or upright. The recommended next software change is a provenance-aware published-data path with unresolved orientation retained explicitly.

## Branch and code identity

The branch now extends beyond the commit supplied in the request:

| Role | Revision | Meaning |
| --- | --- | --- |
| User-supplied reference | d45a5e7c2c305d38e3408e3f80ee548d57aa9e7b | Records the Windows job-store fix verification. |
| Current review base | fad275ac8c570265df462119df74d362c1c4240c | Adds the live-source runtime preparation and its configuration record. |
| Cross-platform lockfile verification | 739677f3cf32e7e00dd933573d9d90968c009e4b | Canonical LF digest and corrected Compose defaults; complete Verify workflow passed. |
| Previous runtime-preparation commit | ae671ebc6d71f9778c99bee2664eb8209dbeda3d | Builds and starts the live-source GUI and runner stack. |
| Final Python code covered by the 20-run Windows matrix | db4be8f6a03bb6f90cc53d72dedbe3ea46925129 | Includes the synchronized JobStore read and its regression test. |
| Main comparison point | b550adfe77f5e68a20c2c5bed5bc9bf620184a9d | GitHub main at the time of review. |

At the CI-verified snapshot 739677f, GitHub compared this branch as 25 commits ahead of main (b550adfe77f5e68a20c2c5bed5bc9bf620184a9d) and zero behind. The following evidence-recording change is documentation-only. No pull request is open, and GitHub reports no branch protection or required status checks. The main checkout at D:\projects\StyrkeAnalyse-FDM is not the active reconciliation worktree; the branch worktree is D:\projects\StyrkeAnalyse-FDM-worktrees\reconciliation-code.

The key R4 sequence is coherent: diagnose the Windows failure, fix the shared-process locking, format the focused regression, record repeatable clean Windows evidence, then document and start a live-source GUI/runner stack. The commits after db4be are configuration, diagnostics, evidence, and documentation work; the tested Python implementation identity remains db4be.

## Implementation progress

### Flexure measurement and reduction path

The active SOP path is three-point bending. The project has a versioned reducer, standalone CLI, browser workflow, formal runner operation, portable evidence bundles, replay, campaign summaries, and an optional frozen sparse holdout path. The current workflow separates observed peak, eligible flexural strength, documented break, conventional-deflection endpoint, and test stop reason. It also distinguishes direct displacement, corrected crosshead, and force-only results.

The reducer’s format contract supports UTF-8-with-BOM or Windows-1252 input, comma/semicolon/tab delimiters, decimal marks, explicit header row, units, signal direction, and separate direct/crosshead channels. Source size is capped at 24 MiB and 500,000 samples. This is a useful base for the published exports, but adapter capability is not the same as validation against the user’s actual machine export.

The synthetic golden fixture remains the cleanest complete regression for the current formal workflow because its sidecar matches the application schema and its reference values are independently hand-checkable. Its reported reference outputs include 120 N peak force, 1,920 N·mm moment, 72 MPa nominal stress, and a 3,000 MPa elastic chord modulus.

### Windows JobStore fix

The failure mechanism was an unsynchronized read of a job JSON file while put() atomically replaced that file. On Windows, an open read handle can prevent os.replace from succeeding. JobStore.get now copies the file bytes while holding the same instance RLock used by put(), then validates the copied bytes after the lock is released. put() writes a same-directory temporary file, flushes and fsyncs it, then performs the atomic replacement.

The regression uses events to pause a read while a concurrent write attempts replacement. It checks that replacement does not occur during the paused read and that the old and new states remain readable. The implementation and test are focused and match the reported Windows failure mode.

**Scope limit:** this is an in-process, single-JobStore-instance synchronization guarantee. Separate JobStore instances or processes sharing a directory are not serialized by the instance lock. The current runner deployment uses one runner service; multi-runner/shared-volume operation remains unverified.

**Test-quality follow-up:** the regression currently waits one second for the replacement event to remain unset, but it does not explicitly signal that the writer has reached the lock attempt before that negative assertion. Under extreme scheduler delay, a broken implementation could theoretically pass before the writer runs. The 20 repeated raw Windows suite runs add substantial confidence, but the next test refinement should coordinate the writer’s lock attempt instead of relying only on a timed negative wait.

### Verification already recorded

| Evidence | Result | What it establishes |
| --- | --- | --- |
| Raw Windows full-suite matrix at db4be8f | 20 of 20 passed; 10 CRLF and 10 LF clean worktrees; each run reported 232 passed and zero skipped | Repeatability on the Windows host, including solver-backed M4. |
| Focused JobStore regression at db4be8f | 1 passed, 26 deselected | The targeted concurrent read/replace regression passes on Windows. |
| Ruff and formatting at db4be8f | Passed for the changed Python source and test | Focused static/style checks. |
| GitHub Verify run 46893581879 at fad275a | Completed successfully | Python suite, lint/format, frontend tests/build, pinned Docker builds, M4 verification, browser/mobile/accessibility checks, Windows line-ending suite, and GUI/runner stage workflow. |
| Cross-platform lockfile follow-up at 739677f | Passed; GitHub Verify run 46902123726 completed successfully across all three jobs | Linux Compose fallback check, Python suite, lint/format, frontend tests/build, pinned images, four-gate FEM, M4, browser/mobile/accessibility, GUI/runner isolated-stage, and Windows full suites under autocrlf=false and true with matching lock hashes. |
| Local live-source container check at ae671eb | GUI and runner healthy; health endpoints returned HTTP 200 | The containers import the mounted branch source and expose the expected local endpoints. |

The GitHub workflow includes a synthetic flexural request through the GUI and runner, checks the 72 MPa stress and 3,000 MPa modulus, verifies the source digest, and replays the run. The separate live-source stack on Marcus’s machine was checked for health and mounted-source imports; it was not run through a complete flexure experiment in that session. These are software checks, not physical measurements.

The raw Windows evidence and per-run logs are stored under evidence/test-diagnostics/2026-12-02_1303-1308_CET_db4be8f6a03bb6f90cc53d72dedbe3ea46925129/. The previous 447b530 matrix is archived separately.

## Runtime and release configuration

The active Windows checkout is D:\projects\StyrkeAnalyse-FDM-worktrees\reconciliation-code. The live GUI and runner use that checkout read-only at /workspace, with PYTHONPATH pointing to /workspace/src. The GUI is loopback-only at 127.0.0.1:18522; the runner listens on the internal Docker network at port 8020. Both mount the existing recon-r4-d35cdd0-data volume at /data, preserving the existing job/result store. The runtime images and stage images were built from ae671eb; the Python code is unchanged from the Windows-tested db4be8f revision.

The live stack has an important operational boundary: the runner runs as root and has Docker Desktop socket access so it can start allowlisted stages. The GUI port is bound to loopback, but the runner/socket arrangement should remain a local development configuration unless the Docker control boundary, resource limits, and deployment access controls are reviewed.

### Canonical lockfile digest across Windows and Linux

The committed uv.lock blob is LF and has SHA-256 3f0a1a642abc5033dc132098cfbe78e315231b9ed0ff3a3a344cd9522ee5bf3c. Marcus’s checkout used core.autocrlf=true without a uv.lock-specific attribute, so its CRLF working copy hashed to 08150bea268920eb1ba117d8536f5a3063bc4b52d29ad467584376eae0daa9bd. The former Compose fallback matched the committed Linux bytes; .env.example had instead been set to the CRLF Windows bytes. A single fallback could not safely support both checkout forms.

The Verify run 46899464345 on 81a58979c003378e2749acd70aa1a63d1e1d48cc failed in the new Linux Compose check because Compose received 08150bea... while Linux computed 3f0a1a64... . Both Windows LF/CRLF jobs passed their full suites. The failure was a configuration-test finding, not an application test failure.

The follow-up sets uv.lock text eol=lf in .gitattributes, normalizes the current Windows working copy to LF, and sets .env.example plus the fenicsx, exp-reduction, and isotropic-fem Compose defaults to the canonical 3f0a1a642abc5033dc132098cfbe78e315231b9ed0ff3a3a344cd9522ee5bf3c digest. Linux CI renders Compose without the override and checks all three profiles. The Windows LF/CRLF matrix checks the uv.lock and .env.example hashes in both autocrlf modes. Existing live images were built before this normalization from the CRLF worktree; their original runtime record remains historical. This lockfile line-ending change does not alter dependency declarations or restart the running containers.

## Dataset inventory and software-test suitability

The Drive review covered the SOP folder, its Online Datasets subfolder, the school-reference subfolder, the three ZIP archives present there, and the attached Beníček PMMA consistency notebook. The school-reference subfolder had SOP/reference material but no additional empirical dataset. The notebook refers to the public Zenodo record 10.5281/zenodo.14005312. Two attached research files were unavailable in the workspace and are excluded from this inventory: deep-research-report (10).md and Focused Deep Research: PLA Flexural Datasets, Injection-Moulded References and ISO 178 Protocol. Re-upload them to check whether they identify additional datasets.

| Dataset | Contents and quality | Best software use | Limits |
| --- | --- | --- | --- |
| SOP_PLA_Dataverse_Best5_Reconstructed.zip | Five original PLA three-point-bend exports, 11,339 samples in total, plus normalized replay CSVs, source channels, metadata, expected arithmetic, and audit material. The raw files are preserved. | Best external end-to-end flexure regression candidate after the schema can truthfully represent published provenance. Use the five replay traces for curve reduction, path/replay, and arithmetic checks; use the raw files for parser integration. | A curated subset of the larger Dataverse source, not an independent dataset. Geometry is inferred: the paper reports nominal 100 × 8 × 4 mm bars and a 68 mm span, while the reconstructed calculation settings use approximately 10.1 × 4.1 mm and 64 mm. No measured specimen geometry, verified fracture event, or independent displacement sensor evidence is supplied. Expected values are arithmetic outputs for those assumptions, not material truth. |
| dataverse_files.zip | 359 text files: 179 three-point-bend curves and 180 compression records. Flexure spans PLA, PC, PA, and PETG at three layer heights, with one missing PC specimen in one group. All 179 flexural exports have the same five-channel layout and include Windows-1252, tab-delimited German metadata/header structure, a units row, variable trace lengths, and acquisition-time variation. Nine traces include a negative force sample; 164 include a downward displacement sample. | Best broad raw-import and parser robustness source. Use it for encoding, delimiter, preamble/header-row, units-row, chronology, variable length, unloading/reversal, and sign edge cases. Keep the 5-channel source intact. | Same publication and Dataverse record as Best5; not independent evidence. The paper’s geometry and the reconstructed defaults disagree. Exact flat/upright classification, fixture identity, calibration, and some group mapping remain unresolved. The primary repository’s redistribution licence was not independently confirmed. |
| yxz2w7ctnh-1.zip, flexure workbook | The flexure workbook has bending_PLA and bending_ABS sheets and reported results, but no raw force/displacement time series. It mixes printed and moulded rows. | Spreadsheet ingestion, units/labels validation, and negative consistency tests after exporting a clean copy. | Several cells labelled flexural strength use the beam-modulus equation; “Max stress” uses F/A rather than three-point-bend stress. Do not treat its formulas or cached values as a golden flexure result without source reconciliation. Other workbooks in this archive cover tensile, impact, and energy data, outside the active flexure reducer. |
| Beníček PMMA consistency notebook and Zenodo workbook | Specimen-level and summary PMMA bending values, with an additional PETG cross-sheet comparison. | Secondary summary consistency, replicate-spread checks, and a deliberate discrepancy-detection fixture after the notebook and workbook are run together. | Processed workbook results, not raw force–deflection traces. The notebook’s narrative indicates the selected PMMA summary values are internally consistent but flags a PETG discrepancy. This notebook was inspected but not executed during this review; treat the observation as a candidate check, not an independently verified result. |

**Recommendation:** retain examples/flexure/golden.csv and its sidecar as the primary exact regression fixture for the supported pipeline. Among the discovered files, use Best5 as the focused external regression fixture and the full Dataverse archive as a wider parser/edge-case suite. They are two views of one source, so do not count them as separate scientific validation. Use the Ryan workbook and the PMMA notebook only for spreadsheet/summary consistency checks. Do not use any of these public datasets as SOP experimental evidence.

Before sending the published records through the formal pipeline, add an explicit published origin with source DOI and license/provenance fields, allow unresolved orientation without allowing it into orientation contrasts, and preserve unknown calibration/geometry as unknown. Do not relabel published records as synthetic or laboratory merely to satisfy the current schema.

## Findings and release gates

| Priority | Finding | Status and next action |
| --- | --- | --- |
| P1 | Compose lock verification differed between Windows and Linux because the uv.lock checkout line endings differed. | Corrected with a canonical LF checkout and matching .env.example/Compose defaults. Linux and both Windows line-ending jobs passed in Verify run 46902123726 on 739677f. |
| P1 | No physical pilot/calibration evidence exists yet. | Open. Confirm supervised machine access, installed force/displacement evidence, actual fixture span/radii, native exports, stop controls, and lab acceptance. |
| P1 | Published source data cannot currently be represented truthfully in the reducer schema. | Open. Add published provenance and an unresolved-orientation state before external records become formal regression bundles. |
| P2 | Actual machine CSV mapping is unverified. | Open. The flexible adapter is implemented, but exact headers, encoding, channel signs, sampling, and units must be checked against an unmodified pilot export. |
| P2 | JobStore concurrency scope is one in-process instance. | Documented. Do not claim multi-process/shared-volume safety without a separate locking design and test. |
| P2 | The concurrency regression uses a timed negative wait without a writer-attempt handshake. | Improve the test coordination in a follow-up; current repeat matrix remains useful evidence. |
| P2 | Live runner has root and Docker socket access, without CPU/memory limits. | Keep GUI loopback-only and treat this as local development infrastructure; review before network deployment. |
| P3 | Branch protection is disabled and there is no pull request. | Open operational choice. Preserve this branch until its CI is green and the reviewer decides whether to open a PR; do not merge it as experimental validation. |

The project plan sets Friday 4 December as the supervised-pilot/access target, Monday 7 December for review of pilot files where feasible, Thursday 10 December for evidence freeze, and Sunday 13 December at 14:30 Copenhagen for the SOP deadline. Dates are targets, not proof that access or measurements have occurred.

## Release recommendation

1. Keep this branch as a software-only prehardware release candidate. The lockfile correction and full verification passed on 739677f; physical pilot and calibration gates remain open.
2. Retain the current golden synthetic fixture for exact pipeline regression.
3. Add a published-data provenance path before formally importing Best5 or Dataverse records; keep their inferred geometry and unresolved orientation explicit.
4. Use the first actual native export to validate machine adapter mapping, calibration gates, per-channel acquisition, and GUI/CLI agreement.
5. Promote no flexure value to the SOP dataset until the supervised pilot, evidence sheet, hand calculations, and lab review are complete.

The current state is materially stronger than a planning-only prototype: the core analysis path is implemented, the Windows race is reproduced and fixed, repeated Windows test evidence is retained, and synthetic formal GUI-to-runner replay is covered. The remaining release boundary is equally clear: software verification is strong; apparatus qualification and actual material evidence are still pending.
