# Danish campaign figures and V4 elastic-anchor reconciliation

All examples below are **SYNTHETIC_NOT_MEASURED**. No actual machine operation or physical validation was performed.

## Export
The existing `flexure-campaign` command now produces individual SVGs with Danish force and deflection/time labels, gridlines and observed peak annotations when the reducer returns peak evidence. Multiple submitted bundles sharing an origin, campaign, measurement setup and coordinate are also plotted in `overlays/overlay-XX.svg`; `campaign.json` lists member processing IDs. Span differences are permitted in descriptive overlays, not in matched quantitative comparisons. Curves retain chronological ordering and gaps. Flat is blue; upright is rust. Group peak labels denote the largest observed specimen value, not the group mean or a verified fracture. To overlay a subset, pass only those sealed specimen bundles to the existing campaign command. This is the CLI/campaign file exporter, not a new interactive web-GUI feature.

## Reconciliation
For a simply supported center-loaded beam, I=bh^3/12, k=48EI/L^3 and F_peak=2bh^2*sigma_f/(3L). The prior V4 uses published effective-travel shape g from Harvard and a normalized slope from its 20–40% force interval. The application calculates elastic modulus in its much earlier nominal strain chord (0.05–0.25%). Consequently a V4 curve scaled by the former slope need not reproduce the target chord. The original app exported 10 of 21 specimens (11 with unresolved orientation rejected). Only 3 of 5 flat and 5 of 5 upright specimens returned eligible modulus. Group means: 2427.23 and 1759.32 MPa vs input 2183.06 and 1896.71 MPa (different eligible counts).

The opt-in `--elastic-anchor` flag constrains the curve to F=k*d through 0.30% nominal strain, bridges continuously to the observed normalized shape, and preserves prescribed peak force and the original source-tail transfer. This is an assumed hybrid branch; the published holdout error of 1.75% applies to the unanchored shape library, not the new hybrid. With the same seeds, all 21 generated curves applied the anchor. All ten flat/upright curves returned eligible chord modulus; means 2181.87 and 1896.49 MPa respectively, relative deviations -0.054% and -0.011%. This checks consistency, not predictive accuracy. Generation was truth-only; no new raw sensor captures were generated.

Original synthetic mean forces: flat 93.496 N, upright 37.149 N (ratio 0.3973); nominal strength ratio 0.3990, input modulus ratio 0.8688. Reverte's source orientation prior is 21.3/55.6=0.3831. The separate pooled literature ratio 0.456 gives 42.63 N from the synthetic flat mean under equal geometry; it is not an independent validation, and shouldn't silently replace the source-specific prior.

The latest corrected three-study normalized infill model is r=1-0.653(1-p/p_ref), sigma=sigma_ref*r. It was fit to normalized published group means (reported leave-one-study-out MAPE 14.6%). At 50% vs 90% reference it predicts r=0.70978. Buss cubic X: 30.71 MPa reference -> 21.80 MPa predicted vs 28.12 reported (-22.5%). Z: 12.87 -> 9.13 vs 11.12 (-17.9%). Buss 100% uses a different pattern; do not use that as a matched cubic reference. The pooled density fit is not a universal law, and Buss was part of its development data. V4 50% strengths use published priors directly, not the pooled infill formula; don't treat synthetic results as evidence of its predictive accuracy. Use reference values for the same orientation and process; applying an additional orientation multiplier to an already orientation-specific reference would double-count orientation.

## Local output
D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic\APP_FIGURES_V4_DANISH_20261213
D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic\SYNTHETIC_V4_ELASTIC_20261213
D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic\APP_FIGURES_V4_ELASTIC_20261213

Run the V4 generator with its existing Harvard directory/parquet/trace-results inputs plus `--elastic-anchor --truth-only` for the mechanical consistency experiment; omit truth-only to generate protocol captures separately. The original mode remains available.
