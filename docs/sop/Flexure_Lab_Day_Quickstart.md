# Three-point bending: lab-day quickstart

**Ready to rehearse, not physically validated.** Get two original machine exports
and enough evidence to tell what each result means. The platen, fixture, force
range and stopping procedure are the supervisor's call. You do not need the
simulation, Blender, or the full repeat program to verify the first two files.

## Before the slot

- Rehearse on the software candidate in a separate workspace, not the live store.
  Import the synthetic sample in **Three-point bending → New or current test**.
  Check **Download report summary** and **Download report figure (SVG)**. For the
  checked-in golden fixture, expect 120 N, 1,920 N·mm, 72 MPa and about
  29.30 N/mm. These numbers are software checks, not expected PLA properties.
- Make a local directory for the original exports, calibration references,
  specimen notes and result bundles. Keep a second copy of the originals.
  Have the [CLI fallback](#if-the-gui-is-unavailable) ready before the slot.

## First two files: one flat, one upright

1. Give each coupon its own ID. Record orientation, loading face, width,
   depth, mass and actual support span. Record the fixture and installed
   force-calibration ID and range. Identify the displacement channel: direct
   support-referenced measurement or independently corrected crosshead. Keep
   the evidence, not just the channel label.
2. Copy the native export as-is before opening it in Excel. Record units, signs,
   sampling, tare/contact, the valid loading interval and, if observed, the
   pre-drop break event and failure mode. If the machine misses the transient
   peak, document that instead of assigning the nearest sample as break force.
3. Set source origin to **Laboratory**. Map the exact CSV headers, units row,
   decimal mark and sign. In **Check the mapped loading window**, compare
   the first, last and largest mapped loads with the source or instrument.
   Save the mapping preset only after checking it. It is not a geometry,
   calibration or loading-window preset.
4. Save the Run ID. Download the original file, canonical metadata and result
   JSON. For the report, download the summary with worked substitutions and
   the SVG. Check one endpoint against the actual dimensions with
   `M = F L / 4` and `σ = 6 M / (b h²)`. If stiffness is available, check
   its chord and source rows. Peak load, recorded break load and qualified
   material strength are not interchangeable.

## What to do when something is missing

| Situation | What to keep or report |
| --- | --- |
| Valid force, but displacement is unqualified | Keep the force trace and eligible force-derived endpoint values once reviewed. Withhold displacement-based stiffness, modulus and work. |
| Force calibration or peak capture is missing | Preserve the originals and notes. Do not present an unqualified peak as break strength. Check calibration/range and sampling with the supervisor. |
| Flat and upright used different setups | Keep both individually; do not force a matched comparison. |
| Only one coupon per orientation | Treat the difference as a pilot observation. A between-specimen sample SD requires repeats. |
| Published curves or FEM results are available | Use them as separate reference or prediction evidence, never as own measured replicates. |

After the pilot is accepted, **Open a saved run** provides the matched
comparison controls. Export the comparison Markdown and matched SVG, and
keep the JSON for the audit record. Follow the [full pilot gate](Flexure_Pilot.md)
before calling a result reportable. Optional [toolpath FEM](Toolpath_Flexure_Research_Mode.md)
is elastic-only; it must not delay the experiment or stand in for break tests.

## If the GUI is unavailable

Use the checkout and environment you already rehearsed. From the repository
root, start with the checked-in sample. The reducer prints the path it created:

```sh
uv run --locked fdm-strength inspect examples/flexure/golden.csv
uv run --locked fdm-strength flexure examples/flexure/golden.csv examples/flexure/golden.json pilot-bundles
uv run --locked fdm-strength flexure-replay pilot-bundles/PROCESSING_ID
```

Replace `PROCESSING_ID` with that path's final directory name, or pass its full
path. For a real run, use the native CSV and a laboratory sidecar prepared by the
[documented mapping procedure](Flexure_Pilot.md#map-the-native-export). If you
can't map it yet, finish collecting native files and evidence; don't edit the
originals. The [full workflow](Flexure_Workflow.md) documents campaign exports.
