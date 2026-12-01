# Published flexure dataset import — implementation record

**Date:** 2026-12-01  
**Repository:** [MarcusFunt/StyrkeAnalyse-FDM](https://github.com/MarcusFunt/StyrkeAnalyse-FDM)  
**Branch:** `feat/published-flexure-data-import`  
**Implementation code commit:** `476246b56f6e3c3845eb8b1e25842538a6689b96`  
**Base:** main at `b550adfe77f5e68a20c2c5bed5bc9bf620184a9d`

## Plan applied

I interpreted the requested implementation as adding a reproducible route for the usable external bending curves found in the Google Drive comparison, integrated with the existing flexure bundle and replay pipeline. The adapter is deliberately limited to the five curated Harvard Dataverse PLA curves. It preserves their published provenance and uses them only to exercise software calculations.

## Dataset review

The Drive folder reviewed was [the supplied dataset folder](https://drive.google.com/drive/folders/15ozMFGk5OoLbvpNN__UJruD7fdOY_nPb?usp=drive_link).

| Archive | SHA-256 | Finding and disposition |
|---|---|---|
| `yxz2w7ctnh-1.zip` | `c378927f2fa807d2fd6c991a82e42d67b3d36d7151576db3913f58c84162c76e` | Ryan workbook set. The PLA bending workbook contains summary tables, not raw per-specimen force-time traces, so it was not passed to the raw flexure reducer. |
| `dataverse_files.zip` | `52ba6bb39eca635c618d0e12c3fed7d64be45ccc6d479ec1ef9fe1e9c7ed7260` | Harvard source archive. It contains 359 members, including 45 PLA bending TXT records. |
| `SOP_PLA_Dataverse_Best5_Reconstructed.zip` | `f1887cef0e472be018d84122c0461a66f41bf756945190ac588d9eb639b93e18` | Curated package selected for this adapter. It contains five normalized PLA curves and their original TXT files and metadata; the package documents software-verification-only use. |

The five selected records are all source group III at 0.2 mm layer height. Together they contain 11,339 rows.

| Specimen | Rows | First peak index (zero based) | Observed peak force (N) | Inferred width × depth (mm) | Inferred span (mm) |
|---|---:|---:|---:|---:|---:|
| PLA_0,2_III_1 | 2,273 | 1,957 | 188.479 | 10.12 × 4.086 | 64 |
| PLA_0,2_III_2 | 2,269 | 1,978 | 189.758 | 10.10 × 4.103 | 64 |
| PLA_0,2_III_3 | 2,255 | 1,927 | 187.837 | 10.10 × 4.090 | 64 |
| PLA_0,2_III_4 | 2,263 | 1,978 | 186.739 | 10.13 × 4.115 | 64 |
| PLA_0,2_III_5 | 2,279 | 2,014 | 187.821 | 10.18 × 4.085 | 64 |

The package reports inferred calculation geometry, not individually measured geometry. It records 100 × 8 × 4 mm and 68 mm support span as the paper's nominal geometry, while the selected defaults use an inferred 64 mm span and specimen-specific inferred width and depth. The actual fixture, exact flat/upright build orientation, wall assignment, filtering, certified calibration, acquisition frequency, and fracture events remain unresolved. Its three exported displacement channels are numerically identical, so none is treated as independent midspan displacement.

The primary repository licence was not independently verified. A CC0 claim is attributed to a secondary catalogue. The import therefore records this caveat and does not add the dataset archives or curves to the GitHub repository.

## Implementation completed

### Reducer and provenance

- Added `published` as a flexure source origin and `unclassified` as a flexure orientation. The holdout plan continues to accept only synthetic or laboratory origins.
- Added a typed published-source provenance record containing distribution, upstream archive, original TXT, normalized CSV, and metadata hashes; DOIs; license caveat; intended use; geometry/orientation/displacement/failure status; observed peak source row and force; and the parsed source metadata.
- Required published records to carry provenance, use force-only displacement, retain unclassified orientation, and omit undocumented peak and break events.
- Bumped the reducer version from 1.2.0 to 1.3.0 for the changed input and eligibility contract.
- Kept numerical outputs visible for pipeline inspection, but set the reason on every populated published metric to `published_software_verification_only`. Campaign reporting consequently counts them as ineligible. Quality flags identify the published-only, inferred-geometry, and unclassified-orientation status.

### Importer and CLI

Added `src/fdm_strength/flexure_published.py` and the command:

~~~sh
uv run --locked fdm-strength flexure-import-dataverse-best5 \
  SOP_PLA_Dataverse_Best5_Reconstructed.zip data/published-dataverse-best5
~~~

The importer verifies the exact curated archive hash, ZIP CRC, safe member paths, complete `SHA256SUMS.txt` coverage, the upstream source archive digest, expected specimen set, original TXT and normalized CSV hashes, metadata hashes, row counts, header mapping, finite values, increasing timestamps, equality of all three displacement columns, and observed peak index/force against the package metadata. It builds five ordinary replayable flexure bundles and writes `published-import-index.json`.

Each bundle maps only `time_s` and `force_N`; it does not treat the duplicated displacement columns as verified deflection. It records the acquisition as ended, with no verified break or peak event and no calibration record. The source group is represented as one print-run identifier, so these five coupons are not presented as five independent manufacturing batches.

### Documentation

- Added [Flexure_Published_Data.md](https://github.com/MarcusFunt/StyrkeAnalyse-FDM/blob/feat/published-flexure-data-import/docs/sop/Flexure_Published_Data.md) with import instructions, data scope, mapping, provenance, and limitations.
- Linked that guide from `Flexure_Workflow.md`.
- Appended an implementation event to the development log. Prior log evidence was retained.

## Verification and limits

The exact committed importer function at code commit `476246b56f6e3c3845eb8b1e25842538a6689b96` was invoked with the downloaded curated ZIP. It created five bundles and an index in a temporary directory. Each `create_bundle` call completed the normal hash and reducer replay path. The temporary outputs were removed after inspection and were not committed.

| Specimen | Processing ID | Observed peak force (N) | Inferred-geometry peak stress (MPa) |
|---|---|---:|---:|
| PLA_0,2_III_1 | `973d595881ff7884c480cb2e7eb8b963074ccc0fcb49e267ff39761ff9be35e3` | 188.479 | 107.091984 |
| PLA_0,2_III_2 | `de25aadb08555a89f0e118ecd292092d7cde760522d34979610de96a6a47729e` | 189.758 | 107.138835 |
| PLA_0,2_III_3 | `1e90457b3470b96757598897514cdc003873831174a40fc74ffc87f13c9ac06d` | 187.837 | 106.729478 |
| PLA_0,2_III_4 | `18daeba10fa46abb3597046b17e9e454ed80b2026c7282167544483bd6720761` | 186.739 | 104.509830 |
| PLA_0,2_III_5 | `f85422858a57d14f72a6eba2c84af82475f1273650d4427d82b3f550e8630787` | 187.821 | 106.141075 |

The five observed force peaks match the package's declared values and first-peak rows. The derived stresses above use inferred geometry and remain ineligible with reason `published_software_verification_only`. Flexural strength stays unavailable with reason `force_only`. This is software execution evidence only.

The full installed CLI wrapper and project test suite were not run; no tests were added or run. The project checkout was unavailable locally, so the committed source modules were assembled in a temporary scratch runtime to execute the importer function. The pinned archive hash intentionally rejects repacked or changed distributions until their provenance is reviewed and the adapter is updated. No physical validation is claimed.

## Resulting changes

- Reducer schema and eligibility update, version 1.3.0.
- Five-record, hash-checked Harvard Dataverse adapter.
- CLI import command.
- Published-data guide and workflow link.
- This implementation record and append-only development-log entry.
- No external dataset bytes committed, no merge to main, and no new physical evidence.
