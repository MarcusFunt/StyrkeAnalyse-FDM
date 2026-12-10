# Flexure workflow

The active SOP path is [three-point bending](Flexure_Protocol.md). The [pilot checklist](Flexure_Pilot.md) is the physical acceptance gate. The Revision D archive and its milestone PDF describe the earlier tensile-first ordering. Current sequencing is in the append-only [development log](04_Development_Log.md).

## Live hardware capture

Peak metrics retain the observed sampled maximum and source rows, but are withheld
from qualified comparisons and response models when peak capture is unverified.
A sampling reference alone is not validation. To declare an independent dynamic
comparison, enter its SHA-256 and reference, reference instrument, tested setup
scope, reviewer, number of trials, accepted peak error and observed maximum error.
The software checks that these fields are complete and the declared error meets
the declared limit; it does not fetch or authenticate the report, assess whether
its setup matches the real test, or physically verify any instrument. Treat an
accepted record as operator-attested and independently review the underlying
report. A verified rig capture itself remains a force-only acquisition and does
not automatically establish peak fidelity. Existing unverified Runs are screened
again when building comparisons; synthetic non-rig examples remain synthetic.
Reducer version 1.4.0 changes the eligibility rules: preserve older results and
their original reducer for replay; create a separately identified new analysis
to apply the current rules.

The first-pass Black Pill USB bridge, setup notes and draft sensor calibration controls are described in [Black Pill USB load-rig quickstart](BlackPill_USB_LoadRig.md). Captured CSV/JSONL remains raw acquisition output until calibration, geometry and source evidence have been reviewed.

Use **Prepare capture for analysis** on the saved capture, or import its JSON
bundle in the flexure editor. The original bundle and its raw JSONL checksums
are retained with submitted rig runs. The editor rebuilds the strict paired
force CSV, leaves missing forces blank, and requires a review of specimen,
geometry, calibration and source classification before analysis. Rig-bundle
import is force only, not a way to turn shaft position into specimen deflection.
Incomplete or insufficiently paired recordings remain diagnostic; the aligned
trend is never substituted for measured force.

The compact analysis CSV retains each sample in acquisition order. Its
`raw_frame_index` is the zero-based position in retained JSONL; when storage
has holes, the separately retained committed indices map it back to the
capture store. Distinct samples can share a millisecond: both rows retain that
timestamp, including across uint32 clock wrap. The verified rig-only force
path accepts equal times without adding fractions of a millisecond. Ordinary
native CSVs still require strictly increasing timestamps. Backward, reset, or
interrupted rig clocks are not normalized into plausible-looking data.

New v3 capture bundles store JSONL once and provide the compact strict CSV as
a separate download. The recorder warns at 80% of either its 50,000-frame or
31 MiB JSON-escaped raw-data budget and stops incomplete at its limit without
discarding stored data. The editor and runner accept original bundles up to
40 MiB plus a compact trace up to 6 MiB, within the 64 MiB request envelope
after base64 expansion. This applies to compact preparation, not unlimited
import of older duplicate-CSV bundles; older files over 40 MiB remain usable
as original archival evidence. A failed replacement clears the pending input
and its review. Native CSVs, saved studies and prior runs are not changed.

Every new bundle declares five loss counters explicitly. Missing counters
in legacy v2 are unknown, not zero: the bundle is diagnostic only, and the
runner enforces exclusion before reduction. Explicit recorded zeros alone
are not proof of no loss; the retained frames and sequence/counters are also
checked.

## Synthetic replay

~~~sh
uv run --locked fdm-strength flexure examples/flexure/golden.csv examples/flexure/golden.json /tmp/flexure-bundles
uv run --locked fdm-strength flexure-replay /tmp/flexure-bundles/PROCESSING_ID
uv run --locked fdm-strength flexure-campaign /tmp/flexure-summary /tmp/flexure-bundles/PROCESSING_ID --depth-step-mm 0.05
~~~

Use the actual directory printed by the first command in place of PROCESSING_ID. The bundle contains the exact CSV and sidecar, derived trace and metrics, and checksum manifest. The synthetic reference gives 120 N, 1,920 N·mm and 72 MPa. The elastic chord gives 29.296875 N/mm, 160,000 N·mm² and 3,000 MPa.

The processing ID depends on raw data SHA-256, reducer version and validated parameters. The bundle manifest records the reducer and analytical source fingerprints. Keep the source revision with CLI output. The formal runner records its exact Git commit and dependency lock with the stage inputs. Use the original reducer revision to replay older bundles. To apply current eligibility rules to old data, create a new bundle from the archived CSV and sidecar. Preserve both processing IDs.

Open **Three-point bending** in the GUI, choose the same native CSV and sidecar, and reopen finished analyses by Run ID. Download the original CSV and the full result trace with its evidence rows. Use the [pilot mapping procedure](Flexure_Pilot.md#map-the-native-export) to prepare a real sidecar. Each acquisition has its own raw-run ID, repeat analyses keep the same physical specimen ID, and the print batch has its own ID.

## Published reference data

Use source_origin="published" when checking the workflow on external experimental files. Record the paper citation, dataset DOI or URL, exact file/record ID, license status, and the basis and evidence for specimen geometry. The license belongs to the dataset file and must be checked separately from the article's license; if it is unverified, keep the source file out of public repository artifacts. Leave orientation or specimen profile as "unknown" when the source does not establish a project-compatible classification.

For delimited exports with a separate units line immediately after the headings, declare csv.unit_row. The parser checks each mapped time, force and displacement unit against the sidecar, skips that line, and retains the original source row numbers. Use machine.displacement_method="published_export" for a source displacement column. This labels the channel as an external export; it does not assert a calibrated midspan sensor or project calibration.

The reducer may report observed force, nominal section calculations and chord values to exercise the software. Published runs carry external-reference quality flags and cannot produce a qualified project flexural-strength result. The holdout model accepts only synthetic or laboratory records. Keep published records in their own campaign and cite their source in reports. This path uses the generic delimited-file mapping; it does not restore the retired Best5-specific importer.

## Campaign reporting

Campaign reports take flexural bundles and reject repeat analyses of one physical specimen. They contain metric-specific counts, spread, trace figures, optional geometry perturbations, and copies of each verified bundle under `evidence/`. Keep external evidence such as calibration observations and photographs alongside the report with the IDs named in the metadata. Geometry perturbation and specimen scatter are independent outputs. Installed uncertainty also depends on the lab's force and displacement evidence.

The report produces orientation contrasts only for declared pairs within the same campaign, acquisition origin, protocol, profile, rate and measurement setup. Span, instrument, fixture, displacement method and displacement reference must match. Record recipe comparability and deviations in the evidence record. For example, save this list as `comparisons.json` with the actual IDs:

```json
[
  {
    "campaign_id": "SYN-BEND",
    "flat_configuration_id": "SYN-DENSE-FLAT",
    "upright_configuration_id": "SYN-DENSE-UP",
    "evidence_id": "record-of-matched-recipes"
  }
]
```

Use `fdm-strength flexure-campaign OUTPUT FLAT_BUNDLE UPRIGHT_BUNDLE --comparisons comparisons.json`. Individual specimen and group outputs remain available for unmatched pairs. In the GUI, a reviewed orientation comparison can be downloaded as a report with a figure and a separate JSON evidence manifest. The export identifies the declared conditions, included and omitted runs, eligibility and sample sizes, and the immutable result hashes when available. It is an analysis aid, not a significance test.

## Conditional factor influence

The optional specimen-level interaction analysis and its limits are documented in [Conditional flexure response analysis](Conditional_Flexure_Response_Analysis.md). Open **Three-point bending → Run library → Conditional response and factor influence**. Select one origin, campaign, material form and evidence class; choose one completed primary Run per physical specimen; then declare a focal-factor step and moderator. Results are saved as immutable formal Runs and can be reopened in the Analysis catalogue. This analysis does not pool studies or treat samples from a curve as independent specimens.

## Optional holdout

Start from the [synthetic holdout plan](../../examples/flexure/holdout.json) and replace dimensions, core, batch IDs and evidence with your pre-test declarations.

~~~sh
uv run --locked fdm-strength flexure-freeze holdout.json frozen.json DENSE_BUNDLE_1 DENSE_BUNDLE_2
uv run --locked fdm-strength flexure-score frozen.json RECORDED_SHA256 errors.json SPARSE_BUNDLE_1
~~~

Keep the printed freeze digest with a timestamped record before observing holdout deflections. The freeze carries the matched dense setup for each sparse coupon. The scorer checks the digest, IDs, geometry, protocol and matched setup, then exports per-specimen errors, orientation summaries and matched-force deflections. Re-freeze older manifests that lack setup evidence before collecting or opening holdout measurements. Predict within the measured chord and comparable conditions.



## Python 3.12 golden-run rehearsal

The project supports Python 3.10 through 3.12; the GUI, runner, and reduction
containers use Python 3.12. The SOP host walkthrough used CPython 3.12.12 on
Marcus' Windows computer. The separate Python 3.14 analysis workspace is not an
environment for this repository. Before a late data session, verify the local
environment and rehearse the shipped synthetic example, using a fresh output directory:

~~~sh
uv sync --frozen --python 3.12
uv run --frozen python --version
uv run --frozen pytest -q
uv run --frozen fdm-strength flexure examples/flexure/golden.csv examples/flexure/golden.json SOP-golden-check
~~~

A successful golden example has 120 N observed peak, 72 MPa nominal strength
and 3,000 MPa flexural modulus for that synthetic specimen. If the GUI is
unavailable, run the CLI with the reviewed native CSV and a separate reviewed
metadata sidecar in that same environment. Retain the native capture and
checksums; do not copy the synthetic specimen settings into a real run.
Hardware acceptance remains a separate supervised gate.
