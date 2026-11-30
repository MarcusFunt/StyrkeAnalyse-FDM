# SO3A three-point bending protocol

> **Pre-hardware status:** scientific rules below are unchanged. Synthetic verification and external software-test replay do not establish installed accuracy, own material properties or standards compliance. The [test-data policy](Pre_Hardware_Test_Data_Policy.md) permits explicitly unqualified exploratory test outputs outside the actual SOP; the laboratory protocol below is unchanged. Any ambiguous eligibility rule requires explicit owner/lab review; do not change it to pass a test. See [active plan](01_Software_Development_Plan.md) and [current state](Current_Project_State.md).

**Version 1 · 30 November 2026 · Generic PLA bars**
**Status** · Replay profile implemented. Laboratory setup and instrument evidence pending.

This protocol supersedes the Revision D tensile-first critical path. The primary deliverable is a comparison of the tested flat and upright dense PLA print configurations using force, moment, gross-section nominal stress and apparent elastic stiffness where eligible. Sparse beams can provide an independent elastic prediction test. A flat-only holdout supports a flat-only prediction comparison.

| Profile | Procedure |
| --- | --- |
| sop-flexure-dense v1 | Nominal 80 × 10 × 4 mm solid-sliced bars, 64 mm span, nominal loading rate 2 mm/min. ISO 178:2019-based. The lab confirms the full applicable method and records any deviations and rate changes. |
| sop-flexure-sparse v1 | Adapted structural-beam experiment. Same outer geometry where sensitivity is adequate. Inspect the core envelope for each orientation and record the nominal infill, typically 30% for the proposed optional run. |
| sop-flexure-span v1 | Separate approved longer spare beam and low-damage procedure. At least three verified spans and an independent fixture correction for a fit that estimates both bending and shear terms. Carry contact uncertainty. |

ISO 178:2019 defines conventional deflection as 1.5 times measured depth, giving 6 mm for a 4 mm bar and about 3.5% nominal strain at a span-to-depth ratio of 16. ASTM D790 has a 5% strain scope limit under its specified conditions. Record the standard edition, test speed, method and endpoint definitions before comparing results. [ISO 178:2019](https://www.iso.org/standard/70513.html) · [Public preview](https://ecommerce.sist.si/catalog/standards/cen/ad9031fb-ed5c-4782-acf1-4091a8279b7d/en-iso-178-2019) · [ASTM D790](https://store.astm.org/standards/d790)

## Specimens and test design

1. Give each bar an independent specimen ID. Record print run, campaign, configuration, filament lot, mass, conditioning time, temperature and humidity, recipe or G-code hash, and midspan slicer preview for each orientation. Record walls, skins, seam, supports, brim and finishing. Nominal 100% infill describes a slicer setting.
2. Use x along the finished coupon length, y across the width and z through the depth. The nose acts in negative z at the x midpoint. Mark the loaded positive-z face and its tensile opposite, plus the bed face. Place identification marks outside the active test zone. Record the build-Z direction relative to the coupon axes. For this design flat means build-Z along coupon depth and upright means build-Z along coupon length. Edgewise loading changes the second moment by a factor of 6.25 at nominal dimensions.
3. Measure width and depth near midspan and about 10 mm on either side. Preserve the individual values, locations, instrument ID and uncertainty. Use the averages unless the lab approves a revised protocol. Measure actual support-centre span separately. Keep nominal and measured dimensions distinct and check the actual span-to-depth ratio.
4. Aim for five dense bars per orientation across multiple print runs. Include both orientations in matched print blocks where practical, alternate or randomize test order, and retain spare bars for piloting. Report specimen counts and print-run counts and document any confounding.
5. Predeclare a lower peak moment and potentially lower stiffness for upright bars. Report the actual direction, type and location of observed failure and inspect the fracture surface. Layer separation is one hypothesis. [Chacón et al.](https://doi.org/10.1016/j.matdes.2017.03.065)

## Reduction rules

- Preserve the native CSV, exact channel mapping, units and sign, timestamps, filtering, sample rate, original physical rows and both displacement channels if available. Record specimen, recipe, instrument, fixture, calibration and photo or operator evidence IDs. Reanalysis retains the physical specimen and raw-run IDs.
- Electronic tare, contact and displacement origin are separate. Declare a tare row before contact only if a second software zero is needed. Otherwise use the exported force. Physical contact force remains in the corrected force trace. Record the displacement contact/reference procedure and the documented toe correction and offset if applied.
- Declare inclusive loading bounds in original file rows and the test stop reason. Preserve unloaded and excluded samples. Exclude rig faults such as obvious slip, twist, channel saturation or misalignment and record the reason. Observe actual support damage or shear/core crushing as a distinct physical specimen outcome.
- Record the maximum observed signed compressive force in the valid loading interval, its source row/time, moment and gross nominal stress. An early stop or rising final sample can yield an observed load. Qualify strength when the peak is within the verified conventional-deflection limit and is supported by an operator-marked decline with two confirming loading samples or a documented fracture. Distinguish the break event and its pre-drop force row. Record the first verified upward crossing of conventional deflection by interpolation across intact acquisition samples.
- Qualify laboratory peak strength only with a complete force and deflection trace through the eligible peak evidence and a reviewed peak-capture record. Keep observed force and documented break metrics separately. A post-break reading stays in the raw trace and falls outside the material property window.
- Modulus thresholds are nominal strains of 0.05% and 0.25%, converted using measured depth and span. At nominal geometry the chord covers 0.08533 to 0.42667 mm. Use the first upward brackets, with at least one independently sampled point strictly between the two thresholds. All samples used to form or check the chord must be within the verified force range. Keep the declared reversal and residual tolerances. An earlier valid chord remains eligible after unloading.
- Use a support-relative midspan displacement reference. Correct crosshead displacement with a configuration-specific independent fixture calibration, signed force change from the origin, and a known residual. Allow supervised force-only replay when the displacement channel is inadequate. A documented break can then yield force and nominal stress, with modulus and conventional deflection-related metrics unavailable.
- Compare installed displacement **change accuracy** across the 0.341 mm nominal chord with the error budget. ISO 178:2019's figures for this geometry are approximately ±3.4 µm for direct Type IV and ±6.8 µm for Type III. Check actual force accuracy, repeatability, drift and useful range with the installed indicator. Force, displacement and safety limits are determined by the lab. [ISO 178 preview](https://ecommerce.sist.si/catalog/standards/cen/ad9031fb-ed5c-4782-acf1-4091a8279b7d/en-iso-178-2019) · [ISO 7500-1](https://www.iso.org/standard/72572.html)

## Injection-moulded comparison

Benwood et al. used commercial True Red PolyLite PLA and pelletized the filament for their moulded specimens. Table 2 reports mean ± SD for five specimens per condition. Their flexural tests followed ASTM D790 at 14 mm/min after 40 hours at room temperature. Compare the published groups within that study, and use them as context beside the SOP results. The SOP's nominal 2 mm/min protocol, actual grade, conditioning and endpoint definitions can differ. A difference between those datasets does not establish a causal process effect. [Benwood et al., Table 2](https://pubs.acs.org/doi/abs/10.1021/acsomega.8b00129) · [Open article](https://pmc.ncbi.nlm.nih.gov/articles/PMC6641607/)

| Published condition | Flexural modulus, MPa | Flexural strength, MPa |
| --- | ---: | ---: |
| Injection moulded | 3,864 ± 118 | 103.3 ± 1.9 |
| Printed, bed 45 °C | 2,314 ± 78.9 | 74.4 ± 2.2 |
| Printed, bed 60 °C | 3,002 ± 157.4 | 93.6 ± 4.8 |
| Printed, bed 105 °C | 3,529 ± 236.0 | 106.7 ± 5.6 |

## Reporting and optional prediction

Report each endpoint's specimen and print-run counts, average and sample SD. Discuss measurement uncertainty separately from print scatter. The first-order signed sensitivities are dE/E = dk/k + 3 dL/L − db/b − 3 dh/h and dσ/σ = dF/F + dL/L − db/b − 2 dh/h. Rerun on the raw trace when geometry changes chord thresholds. Combined uncertainty depends on the actual instrument and correlations. Restrict elastic prediction to the initial deflection range. [NIST TN 1297](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty)

Freeze sparse specimen IDs, print runs, measured geometry, slicer evidence and matched force levels before opening holdout measurements. Use the orientation-specific dense apparent modulus for both shell and fully dense core as an explicit transfer assumption. Report predicted and measured rigidity independently. Use per-specimen signed relative and absolute relative rigidity errors against both the shell/core and uniform dense-outline baselines. An illustrative 0.8 mm shell on a 10 × 4 mm outline contributes a core inertia fraction of 18.14% and gives a 12.7% predicted decline at 30% infill. Check actual expected leverage against scatter and instrument uncertainty. If fitting two unknown coefficients, check rank, conditioning and estimates on at least two independent calibration configurations and reserve an independent third configuration. [Porter et al.](https://doi.org/10.1080/17452759.2018.1537064)
