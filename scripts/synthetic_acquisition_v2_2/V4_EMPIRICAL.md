# V4 empirical PLA curve-shape transfer

SYNTHETIC_NOT_MEASURED. V4 is a separate optional generator; it retains V3 specimen parameter sampling and V2.2 protocol/sensor simulation. No physical test or calibration is implied.

## Inputs and run

Use the original Harvard FFF PLA TXT exports and their manifest from the SOP validation bundle. V09/V10 comparisons use the existing compatible-dataset rehearsal parquet and trace-results CSV, not newly parsed native workbooks. Do not mix other materials, compression, digitized figures, duplicate regression packs or endpoint-only records.

```powershell
python generate_empirical_scenarios_v4.py --harvard-dir <Harvard-directory> --trace-points <trace_points.parquet> --trace-results <trace_results.csv> --output-dir SYNTHETIC_V4 --replicates 5
```

All 45 Harvard PLA native files are checked against the manifest SHA-256, point counts, time ordering and displacement-channel agreement. Train on 0.1 and 0.2 mm layer heights (30), hold out 0.3 mm (15). V09 cellular PLA (18) and V10 100% grid PLA (7 usable traces from prior reduction) are external comparisons only. Sources: Harvard DOI 10.7910/DVN/1ARRM2 (CC0), V09 DOI 10.17632/dbzdkz95f8.1 and V10 DOI 10.17632/gfpmzx49mx.1. External comparisons preserve workbook hashes.

## Shape and evaluation

Fit the rising 20–40% peak-force interval and extrapolate to zero force to account for the original preload. Normalize travel by corrected travel at observed peak and force by observed peak; retain chronological new displacement maxima, interpolate 201 points and enforce a nondecreasing loading envelope for the inverse model. Score the training median against each held-out raw interpolated loading curve with normalized MAE/RMSE; compare with V3 eta=0.20 and 0.05 and linear. This assesses normalized shape only, with the held-out peak used for alignment, not absolute force or failure displacement prediction. It is not a study-level held-out validation of the Harvard family.

The 15 held-out Harvard curves have mean MAE 1.753% vs 7.304%, 12.211%, 13.520% respectively. Cellular V09: 9.184%, 12.316%, 16.808%, 18.117%. Grid V10: 10.975%, 3.734%, 1.356%, 2.585%. No universal curve is supported. The source shape is an effective travel proxy because the Harvard deformation and crosshead channels are identical; rescaling the slope to V3's assumed beam stiffness and then adding modeled frame compliance does not identify a true constitutive law.

For each synthetic specimen select a seeded training trace, retain V3 strength and modulus priors, scale peak travel to the desired initial stiffness, add assumed machine compliance and seating, and transfer chronological postpeak force and travel with a nominal rate/travel scaling. Truncate at a substantial reverse movement or source endpoint; no forced fracture beyond the observed source. Unloading is an assumed series-stiffness proxy. Load-limited cases stop at 250 N without declaring fracture. The 80% force-drop threshold is a descriptive event, not proof of fracture. 12 of 45 Harvard traces meet it; 33 do not. This does not establish a fracture probability. Source test orientation is unresolved; curve shapes are not assigned to orientations using empirical evidence. Time scaling is hypothetical, not validation of fracture kinetics.

## Outputs

Published-reference shape library, source metrics, holdout scores, normalized loading plot, synthetic truth CSVs, synthetic force/displacement plot, and protocol-shaped captures plus provenance manifest. All generated captures remain synthetic and peak-unverified. The V3/V2.2 original entry points are unchanged. Generated results and source data are not committed.

Run directory: D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic\SYNTHETIC_V4_20261213
