# Supervised flexure pilot and evidence sheet

**Status** · Lab access, installed calibration and physical measurements pending.

Use the [one-page lab-day quickstart](Flexure_Lab_Day_Quickstart.md) at the instrument;
this document defines the full evidence and acceptance requirements.

Target a supervised pilot or confirm fallback access by Friday 4 December. Review two pilot files before Monday 7 December where feasible. Freeze experimental evidence Thursday 10 December. The school deadline is Sunday 13 December at 14:30 Copenhagen. The laboratory owns supervision, load and travel limits and stop controls.

| Evidence | Record with the original files |
| --- | --- |
| Access | Machine, supervisor, confirmed slot and fallback machine or slot. |
| Specimen | Specimen ID, print batch, lot, recipe hash, mass, coordinate and slicer evidence, loading face, individual width/depth measurements and dimension instrument, condition and test order. |
| Fixture | Actual nose and support radii, measured centre spacing, travel, alignment, support reference and usable overhang. Nominal 80 mm length and 64 mm span leave 8 mm at each end. A 100 mm span needs a different coupon and verified fixture. |
| Force | Compression calibration ID, valid range, accuracy and repeatability with the installed indicator, drift and reference checks around 2–15 N and expected peak. |
| Displacement | Direct sensor location and surface, support reference, installed resolution and accuracy. Where corrected crosshead is used, independent compliance calibration in the same setup and its residual. |
| Data capture | Native export settings and original bytes, channel units and signs, effective per-channel acquisition rate and filtering, time alignment, missing samples and saturation. Compare the exported peak to the instrument's display or high-rate trace where available. |
| Seating and endpoints | Electronic tare, physical contact, displacement origin, documented toe treatment, inclusive valid loading interval, test stop, pre-drop break force and material failure mode indexed to source row/time and photo or operator evidence. |
| Decisions | Method edition and any deviations, actual speed, fit tolerances, calibration record, exclusions and approved fallback. |

A nominal 42–200 N range follows from assuming 25–120 MPa strength on the proposed geometry. Benwood's 103.3 MPa gives about 172 N on that geometry as a numerical illustration. Use the independently confirmed installed equipment limits. A 10 Hz ramp at 2 mm/min has about 3.3 µm crosshead travel per sample. A sudden fracture needs a separate capture check. [ISO 7500-1](https://www.iso.org/standard/72572.html) · [Benwood et al.](https://pubs.acs.org/doi/abs/10.1021/acsomega.8b00129)

## Map the native export

This is the acceptance gate for the project's own supervised pilot. Published measurements may check file mapping and reducer behavior but do not satisfy the physical pilot, calibration, or project-validation evidence requirements; see [Published reference data](Flexure_Workflow.md#published-reference-data).

1. Copy the original export byte-for-byte and hash it with `fdm-strength inspect ORIGINAL.csv`. Copy the [example sidecar](../../examples/flexure/golden.json) for that acquisition. Set `source_origin` to `laboratory` for an actual lab run. Replace the specimen, campaign, print, recipe and evidence IDs and the measured dimensions and rate.
2. Inspect the header and first samples. Set CSV encoding, one-based header line, delimiter, decimal mark, exact column names, units and directions from the export documentation. Map direct and crosshead channels individually. Compare normalized force and displacement signs and magnitudes with the machine readout.
3. Record installed instrument and fixture IDs and link the lab calibration records. Keep the channel, setup, accepted date, applicable range and change accuracy, reference observations, uncertainty and reviewer with those records. For corrected crosshead, retain the independent compliance result and residual. Leave missing or unapproved evidence fields empty. Record peak-capture evidence separately.
4. Map tare, contact, deflection origin, loading bounds and event evidence to one-based physical file rows. The break row represents the documented pre-drop force. Record any ambiguous export or operator annotations and review both reductions with the original files and evidence.

## Acceptance

1. Obtain one native export for each pilot orientation, preferably including seating and unload. Preserve the original in a separate archive with an evidence sheet and the source digest. Confirm timestamp order, force/displacement units and sign, and map event annotations to original rows. At 1 kHz a 180-second acquisition contains roughly 180,000 samples. If the native file exceeds current import limits of 24 MiB or 500,000 samples, preserve the native file and validate a separately documented view with source linkage and intact peaks and chord brackets.
2. Reduce the two files with the CLI and inspect the normalized curves alongside the original data. Check the sample count, overall and per-metric qualifications, and manually verify one force/moment/stress calculation and chord if eligible. Replay each bundle and verify hashes. Where the GUI is used, submit the same raw and metadata and compare scalar metrics.
3. If valid direct displacement is unavailable, compare corrected crosshead against the lab's reference. Use a supervised force-only procedure if displacement remains inadequate. Report documented break loads with the corresponding moment and nominal stress, and leave displacement-based results unavailable.
4. Preserve excluded runs and evidence. Assign distinct acquisition IDs and use one primary result per physical coupon. Obtain lab and operator review before promoting a pilot result into the SOP dataset.

## Short GUI acceptance check

The bending workbench's **First real rig export: what to check** panel mirrors
the import steps above. Reuse a CSV mapping preset only for the same instrument
format; it does not retain geometry, specimen IDs, calibration or loading rows.

For a new export with two preamble lines, a header, and then a units row, the
header is source row 3 and the units are row 4, even if a spreadsheet hides them.
Choose the actual text encoding, decimal mark, force/time units and loading
sign. In **Review inputs → Check the mapped loading window**, compare the first,
last and largest mapped loads with the original instrument trace before submitting.
The documented specimen and calibration decide whether results are usable for
the SOP; a successful import alone does not.

A synthetic browser regression checks a Windows-1252 Danish export with these
four initial lines, decimal commas, milliseconds, negative kN and negative
downward displacement. It verifies the unchanged download, correct source row,
and force and modulus after normalization. This is not an instrument test.
