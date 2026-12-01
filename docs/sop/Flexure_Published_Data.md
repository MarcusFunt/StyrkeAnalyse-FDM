# Published flexure data: Harvard Dataverse Best5

**Scope:** prehardware software verification only. These external records are not measurements from the SOP machine and are not material validation data.

## Import

Use the exact curated archive distributed with the project research materials:

~~~sh
uv run --locked fdm-strength flexure-import-dataverse-best5 \
  SOP_PLA_Dataverse_Best5_Reconstructed.zip data/published-dataverse-best5
~~~

This importer is a CLI workflow; it does not add a GUI import control. The command checks the distribution SHA-256, ZIP integrity, every entry in `SHA256SUMS.txt`, the upstream archive digest, sample and source-file digests, normalized headers, row counts, timestamps, displacement-channel identity, and the published peak values. It creates five standard flexure bundles and `published-import-index.json`. The bundles are replayable through the normal `flexure-replay` command.

No dataset archives are included in this repository. Keep the downloaded archive alongside the output; the bundles preserve its name and hash and the hashes of original TXT, normalized CSV, and metadata members.

## Dataset and mapping

The adapter imports five PLA curves from source group III at 0.2 mm layer height in the curated Harvard Dataverse package. The package identifies the dataset as [10.7910/DVN/1ARRM2](https://doi.org/10.7910/DVN/1ARRM2) and the paper as [10.3390/polym14091694](https://doi.org/10.3390/polym14091694). The original Dataverse ZIP digest recorded by the curated package is `52ba6bb39eca635c618d0e12c3fed7d64be45ccc6d479ec1ef9fe1e9c7ed7260`; the curated Best5 ZIP digest is `f1887cef0e472be018d84122c0461a66f41bf756945190ac588d9eb639b93e18`.

The adapter uses the provided normalized `source_channels.csv` bytes for replay and also verifies the corresponding original TXT file. It maps only `time_s` and `force_N`. It does not map any of the three numerically identical displacement channels to direct midspan displacement or corrected crosshead travel. Therefore, the reducer runs in `force_only` mode, with no verified break event, no documented peak-capture event, and `acquisition_ended` as the stop reason.

## Evidence limits

The curated package identifies its intended use as software verification only. The geometry is inferred for reproducing calculation settings: 100 mm nominal length, sample-specific inferred width and thickness, and 64 mm inferred span. The paper instead reports nominal 100 × 8 × 4 mm bars and a 68 mm support span. Individual measured geometry is absent. Exact build orientation, wall assignment, filtering, certified force calibration, acquisition frequency, fixture details, and fracture event are unresolved. All five samples belong to one source group and do not establish independent batches.

The package records a CC0 claim attributed to a secondary catalogue; the primary repository's license was not independently verified. The importer keeps that caveat in each sidecar. It does not redistribute the archive in this repository.

The reducer preserves observed numeric outputs to make the pipeline exerciseable, but assigns `published_software_verification_only` as the reason for every populated metric. Campaign reports therefore mark them ineligible. Published records are a separate acquisition origin, use `orientation=unclassified`, and cannot be used in the holdout schema, laboratory calibration gates, or declared flat/upright orientation contrasts.

The separate Ryan workbook contains summary tables rather than raw per-sample flexure traces. It is not imported through this raw-trace adapter.
