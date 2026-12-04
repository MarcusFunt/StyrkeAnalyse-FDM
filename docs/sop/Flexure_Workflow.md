# Flexure workflow

The active SOP path is [three-point bending](Flexure_Protocol.md). The [pilot checklist](Flexure_Pilot.md) is the physical acceptance gate. The Revision D archive and its milestone PDF describe the earlier tensile-first ordering. Current sequencing is in the append-only [development log](04_Development_Log.md).

## Synthetic replay

~~~sh
uv run --locked fdm-strength flexure examples/flexure/golden.csv examples/flexure/golden.json /tmp/flexure-bundles
uv run --locked fdm-strength flexure-replay /tmp/flexure-bundles/PROCESSING_ID
uv run --locked fdm-strength flexure-campaign /tmp/flexure-summary /tmp/flexure-bundles/PROCESSING_ID --depth-step-mm 0.05
~~~

Use the actual directory printed by the first command in place of PROCESSING_ID. The bundle contains the exact CSV and sidecar, derived trace and metrics, and checksum manifest. The synthetic reference gives 120 N, 1,920 N·mm and 72 MPa. The elastic chord gives 29.296875 N/mm, 160,000 N·mm² and 3,000 MPa.

The processing ID depends on raw data SHA-256, reducer version and validated parameters. The bundle manifest records the reducer and analytical source fingerprints. Keep the source revision with CLI output. The formal runner records its exact Git commit and dependency lock with the stage inputs. Use the original reducer revision to replay older bundles. To apply current eligibility rules to old data, create a new bundle from the archived CSV and sidecar. Preserve both processing IDs.

Open **Three-point bending** in the GUI, choose the same native CSV and sidecar, and reopen finished analyses by Run ID. Download the original CSV and the full result trace with its evidence rows. Use the [pilot mapping procedure](Flexure_Pilot.md#map-the-native-export) to prepare a real sidecar. Each acquisition has its own raw-run ID, repeat analyses keep the same physical specimen ID, and the print batch has its own ID.

### Reuse a checked laboratory mapping

Once the first real test-stand export passes preflight and its units and channels
are checked, save a copy of the canonical metadata as the starting point for the
next import from the same machine and export format. Reuse the encoding,
delimiter, header/units rows, channel names and units only while the export format
is unchanged. For each new CSV, update specimen/run IDs, measured dimensions,
tare/loading/break rows, and any evidence or settings that changed. Run preflight
again and verify the loading window against the trace. Keep the original file and
the sidecar for each test. A published or synthetic mapping is not a validated
template for the rig.

### Figures for the report

In the completed run, select **Loading window** or **Full trace** and choose
**Force vs deflection** or **Force vs time**. Under **Export run evidence**,
**Download report figure (SVG)** produces a scalable, white-background figure
at the full extent of that selection, independent of screen size and zoom.
It carries its data origin, axis units, evidence markers and key, display row
count, Run ID and raw data SHA-256. An excluded run stays marked in the figure.
The existing **Export chart PNG** captures the on-screen view, including zoom.
Keep the normalized CSV and summary with the figure: plotted points can be
sampled for readability, and the figure is not the complete acquisition.

**Download report summary** produces a Markdown document with the sealed values
and source rows plus worked substitutions for available bending moment, nominal
stress, stiffness, rigidity and apparent modulus. It uses the geometry and
forces from that run, does not fill withheld values, and keeps origin and
eligibility warnings in the report. The worked peak-stress equation is not a
claim that the peak qualifies as material strength. Keep the canonical JSON
and raw CSV for reproduction.


## Published reference data

Use source_origin="published" when checking the workflow on external experimental files. Record the paper citation, dataset DOI or URL, exact file/record ID, license status, and the basis and evidence for specimen geometry. The license belongs to the dataset file and must be checked separately from the article's license; if it is unverified, keep the source file out of public repository artifacts. Leave orientation or specimen profile as "unknown" when the source does not establish a project-compatible classification.

For delimited exports with a separate units line immediately after the headings, declare csv.unit_row. The parser checks each mapped time, force and displacement unit against the sidecar, skips that line, and retains the original source row numbers. Use machine.displacement_method="published_export" for a source displacement column. This labels the channel as an external export; it does not assert a calibrated midspan sensor or project calibration.

Some published instrument files repeat an otherwise identical data row with the
same timestamp. If confirmed in the source, enable **Allow exact repeated rows
at the same timestamp** in the channel mapping. The opt-in keeps all source rows
and is reported in the preview and result. Differing rows that share a
timestamp, time reversals, and repeated timestamps in laboratory or synthetic
files still fail validation. Do not edit the source CSV to make it pass.

The reducer may report observed force, nominal section calculations and chord values to exercise the software. The GUI headlines the observed peak nominal stress, if available, and shows the separate project-qualified strength as unavailable in the calculation details. Published runs carry external-reference quality flags and cannot produce a qualified project flexural-strength result. The holdout model accepts only synthetic or laboratory records. Keep published records in their own campaign and cite their source in reports. This path uses the generic delimited-file mapping; it does not restore the retired Best5-specific importer.

## Campaign reporting

Campaign reports take flexural bundles and reject repeat analyses of one physical specimen. They contain metric-specific counts, spread, trace figures, optional geometry perturbations, and copies of each verified bundle under `evidence/`. Keep external evidence such as calibration observations and photographs alongside the report with the IDs named in the metadata. Geometry perturbation and specimen scatter are independent outputs. Installed uncertainty also depends on the lab's force and displacement evidence.

In the GUI, open **Saved bending runs → Compare flat and upright configurations**,
choose the campaign and one primary Run per specimen, and give the declared pair
its evidence reference. **Download comparison report** or **Copy report Markdown**
gives a report-ready table with metric-specific means, sample SDs, valid and
withheld counts, signed contrasts, recorded setups and the contributing Run and
processing IDs. On HTTP LAN or if browser clipboard access is unavailable, the
copy action selects the report text for manual copying. Download the comparison
JSON alongside the Markdown to keep the exact returned values. Compare again
after changing the selection. Synthetic exports are labelled as software checks,
not laboratory results.

When a metric has an eligible matched contrast, the **Matched specimen plot**
shows the individual flat and upright values and their group means on the same
axis. Each plot covers exactly one recorded setup (the **S** number in the
report). Switch setups when more than one has a matched contrast. Withheld
values stay in the individual specimen table but not in the plot. A diamond
shows a mean, not uncertainty; nearby specimen dots may overlap. Download the
matched figure as SVG and keep its corresponding Markdown or JSON report for
the full setup and specimen provenance.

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

Use `fdm-strength flexure-campaign OUTPUT FLAT_BUNDLE UPRIGHT_BUNDLE --comparisons comparisons.json`. Individual specimen and group outputs remain available for unmatched pairs.

## Optional holdout

Start from the [synthetic holdout plan](../../examples/flexure/holdout.json) and replace dimensions, core, batch IDs and evidence with your pre-test declarations.

~~~sh
uv run --locked fdm-strength flexure-freeze holdout.json frozen.json DENSE_BUNDLE_1 DENSE_BUNDLE_2
uv run --locked fdm-strength flexure-score frozen.json RECORDED_SHA256 errors.json SPARSE_BUNDLE_1
~~~

Keep the printed freeze digest with a timestamped record before observing holdout deflections. The freeze carries the matched dense setup for each sparse coupon. The scorer checks the digest, IDs, geometry, protocol and matched setup, then exports per-specimen errors, orientation summaries and matched-force deflections. Re-freeze older manifests that lack setup evidence before collecting or opening holdout measurements. Predict within the measured chord and comparable conditions.
