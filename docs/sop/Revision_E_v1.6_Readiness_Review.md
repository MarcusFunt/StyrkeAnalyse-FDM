# Revision E v1.6 — post-revision readiness review

Status: documentation readiness review, not A0/D0 completion or physical/software certification. Base v1.5 5ea1ad9fe8d4f171d92ee9f1271dfec308d78755; prepared v1.6 ca6be78a5621bd012f8904cf38547534dfe86735; application baseline b550adfe77f5e68a20c2c5bed5bc9bf620184a9d. Generic civilian polymer coupon software testing only.

## Source and contract review

| Finding | Actual baseline behavior | Required disposition |
|---|---|---|
| D01 / F04 | flexure.py CsvFormat and _parse_source support CP1252, tab, header offset and exponent; units row after header is treated as null sample, both displacement channels share unit/sign | D1 explicit units row and original-row lineage, independent channel metadata only if needed and approved; A1 tests existing behavior |
| D02 / F01 | FlexureParameters restricts origin to synthetic/laboratory; _within_force_range, _displacement_status, _measure_chord, _qualify_peak, _endpoints branch on origin | D2 explicit context/eligibility; enum-only patch is unsafe, because non-laboratory may bypass checks. Verify every gate and derived output, preserve strict own rules |
| D03 | v1 requires positive width/depth/span and flat/upright, profile and rate; _normalise subtracts origin and optional tare; raw archive arithmetic uses no such adjustment | D2 separate raw preview from normalized diagnostic; missing dimensions allow raw force/curve only; geometry provenance and assumptions affect processing ID |
| D04 | flexure_campaign.py groups by orientation/config/setup and marks metrics eligible when value present and reason null; flexure_prediction.py holdout schema requires flat/upright and synthetic/laboratory | D2/D4 separate available vs physically qualified metrics, explicit source group summary; reject external inputs to own campaign/holdout; A6 synthetic oracle retained |
| D05 | v1 single rate and explicit tare/contact/origin rows; machine preload not a tare | D1/D2 retain both speeds, preload and original time; don't invent physical contact or break |
| F02/F05 | FlexurePage.tsx uploads JSON after parsing, plots individual trace and reserializes metadata; CLI bundle preserves exact sidecar bytes; runner_service.py validates/canonicalizes parameters; exp_reduction_stage.py uses same reducer | D2/D5/A5/A7 preserve original TXT and sidecar bytes separately from normalized/canonical representations, test-only marker survives export/reopen, no generic GUI capability claimed |
| Integration | CLI, formal stage, bundle replay and campaign sensitivity share reducer; schema/reducer/processing identity and consumers must evolve together | D2 shared owner and version gate, D7 legacy/regression and rollback; no duplicate scientific formulas |

No new application code is required to begin A0, D0 inventory or A1–A3 verification. D1–D7 are implementation/verification stages, not already delivered. Do not silently relax scientific qualification to make external data import.

## Documentation checks and remaining gates

- Active policy, master plan, execution contract, index, stages, status, timeline, ledger and agent instructions designate Dataverse primary, Baker secondary, synthetic independent oracles mandatory. A can proceed before D using supported paths; D2 explicitly gated; D4–D6 conditional; D7 mandatory for affected integration, not physical readiness.
- 52 findings, R01–R38, F01–F18 retained; original physical protocol, historical evidence and application source unchanged. No archive data in commit.
- Package inspection: 77/77 listed hashes, 45 unique source IDs/hashes and 102,775 rows, nine groups of five, five duplicate copies, zero invalid numeric records/non-increasing timestamps; selected replay equivalence 5/5. Not publisher authentication, installed accuracy or A/D-stage completion.
- Targeted offline regression attempt on isolated checkout: uv run --locked --offline pytest -q tests/test_flexure.py tests/test_flexure_reporting.py. BLOCKED before test collection: missing cached vtk==9.7.0 Windows CPython 3.12 wheel. No tests passed or failed; do not conflate inherited CI with fresh evidence. A0 should use the existing supported locked environment or restore its dependencies with approval, then run full baseline.
- Dataverse execution path still unconfirmed (no matching file/folder in targeted Downloads check). D0 needs owner-supplied accessible archive. Primary repository licence and physical geometry remain unresolved; local test-only use, no redistribution. B1 hardware contract, D2 owner approval, physical calibration and pilot still outstanding.

Verdict: GO for explicit A0 and subsequent bounded planning/verification stages; conditional for D implementation after prerequisites and shared contract approval. No additional broad documentation revision required to start. Protect physical experiment, report and freeze dates.

Static documentation checks: no newly broken relative Markdown file links in changed documents; all 30 distinct A/B/C/D stage IDs remain NOT_RUN; 52 original findings and 38 recommendation IDs retained; diff against main contains Markdown only. These are structural checks, not software test evidence.
