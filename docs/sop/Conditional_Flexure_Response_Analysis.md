# Conditional flexure response analysis

## Purpose

This optional analysis estimates how a selected factor's association with a three-point-bending outcome changes across a second factor. A typical question is: for each extra 1 mm of specimen depth, how does the fitted outcome change at low versus high infill?

The unit of analysis is one physical specimen. A test curve is reduced to specimen-level metrics before it can enter the model. Thousands of sampled points in one curve and pixels digitized from one curve are never counted as thousands of specimens.

This is an exploratory within-cohort interaction model. It is not a study-level meta-analysis, a per-specimen causal attribution method, or a prediction model for an untested coupon.

## Analysis unit and cohort boundaries

The new runner operation is flexure-trends. It accepts completed, immutable flexural specimen Runs and links each result back to its source Run, raw input digest, reduced result digest, and processing ID.

A model request selects a cohort within one study/campaign:

- data origin: laboratory, published, or synthetic;
- campaign;
- material or structure form: solid FDM, modified PLA, injection-moulded polymer, lattice, or other;
- evidence class: raw measurement or digitized specimen trace;
- outcome, focal factor, moderator, and any declared covariates.

The backend independently checks each selected Run against that cohort. It excludes rows with ineligible/non-positive outcomes or incomplete modeled factors. It enforces unique specimen and stable record identities; real specimen Runs must also have distinct source hashes. A flexure Run currently represents one native specimen trace. A multi-specimen source needs an explicit, audited extraction with distinct source records before those traces can be modeled.

For real data, record a known material grade, study, protocol/version, instrument, fixture and displacement method. Published data also need a known original citation/dataset and geometry basis. Incompatible values cannot become comparable by giving them the same campaign name. Test span, rate, orientation or comparable covariates may vary only where the model explicitly treats the variation; inspect warnings for unknown metadata and uncontrolled geometry. Record a study-level contrast elsewhere, not by pooling independent studies here.

The existing flexure Run schema is the canonical interface. Dataset-agnostic means that the model does not name Harvard, Kaolin, A01, or A02 and can operate on any dataset normalized to this schema. It does not mean that arbitrary spreadsheet formats are parsed automatically. A source-specific importer must still map its raw file and study conventions into specimen Runs with explicit provenance.

Keep the specialized source roles separate when adding those adapters: Harvard is a raw-record parsing source; Kaolin's formula arithmetic belongs in the formula/reduction stage; A01 and A02 are separate, close PLA comparison cohorts. Record study, group, specimen, source location, evidence class, geometry, span, orientation, rate, conditioning, material form, and units on each normalized observation. Do not collapse source-specific parsing or formula assumptions into the common response model.

Group means and standard deviations are a separate evidence class and are not accepted as specimen rows here. Derived geometry is recorded as geometry evidence and is not treated as an independently measured specimen. Literature group summaries require a distinct study-level effect-size workflow.

## Model

For positive outcome Y, numeric focal factor x, numeric moderator z, numeric adjustment covariates W, and optional batch indicators, the current model is:

$$
\log(Y_i) = \beta_0 + \beta_1 x_i^* + \beta_2 z_i^* +
\beta_3 (x_i^* z_i^*) + \gamma^T W_i^* + \delta_{b(i)} + \epsilon_i
$$

Numeric terms are centered and scaled for numerical stability. Categorical adjustment covariates use reference-level indicator columns. Production-batch fixed effects are optional and default on; the fit rejects a design that cannot identify them. The entered outcome remains in its recorded units; logarithms are used for estimation.

The interaction is reported as a finite contrast: the estimated percent change in the outcome for the declared focal-factor step, evaluated across moderator values that are supported by the observed data. For depth 1 mm and infill 10 percentage points, the result answers that specific contrast within this fitted cohort.

The interface also displays a fitted geometric-mean surface. It selects a joint observed combination of categorical adjustments (and a batch when fitting batch fixed effects). It then holds numeric adjustments at that reference stratum's means. A grid cell or contrast endpoint is shown only if it can be formed from the joint numeric support of that same stratum. Measured settings and in-support interpolation are labeled separately. Discrete factor levels are not presented as observed intermediate values. The saved results include the chosen reference, observed-cell counts, support class, scaling and the exact contrast interval. Complete cases can still identify a fitted association without proving causality or enough replication.

The default outcome is observed peak force, not qualified failure strength. Real peak-outcome cohorts with different loading stop reasons cannot be pooled; each included stop reason is preserved. Matching stop labels do not establish that an observed peak reached failure. For geometric predictors and derived responses, the result records the geometry-only change at fixed direct outcome where applicable. E.g. at fixed force, the nominal stress contains inverse depth squared; at fixed slope, apparent modulus contains inverse depth cubed. Start with directly measured/as-tested quantities, and only then compare with geometry-normalized readings.

## Uncertainty and interpretation

The charts show 95% confidence intervals for fitted mean contrasts, not prediction intervals for future specimens.

- With at least 10 independent production-batch IDs, uncertainty uses a CR1 cluster-robust covariance and t critical values with batch_count minus one degrees of freedom.
- With fewer than 10 batches, uncertainty uses HC3 heteroskedasticity-robust specimen-level covariance. That does not account for dependence across coupons from the same print batch. A nominal batch label does not prove independence, and these intervals are exploratory rather than production-population uncertainty.
- The model requires at least the declared specimen minimum, at least eight specimens, and five more observations than fitted coefficients.
- A rank-deficient model is rejected; a design-matrix condition number above 1000 is flagged.

The moderator-specific percent changes are model associations conditional on the selected covariates and cohort. They do not prove that changing a factor causes the outcome to change. A poorly balanced or confounded dataset can still produce a mathematically estimable but scientifically weak model. Check the printed included-specimen list, exclusions, factors, study and group identities, and uncertainty method before interpreting the curve.

For causal or engineering-design conclusions, prefer randomized or deliberately balanced experiments, predeclare factor ranges and outcomes, retain independent manufacturing batches, and verify model assumptions using residual plots and holdout specimens. Those design and diagnostic steps are not implemented as an automatic claim of validity here.

## Data Browser and saved outputs

The GUI adds an Analysis catalogue with three views:

- Analysis runs: searchable and paginated specimen, trend, campaign, tensile, and FEM runs, with operation, cohort and status filters.
- Saved studies: searchable desktop study workspaces.
- Attempts: queued, running, failed, cancelled and completed execution attempts.

Run details show linked source Run IDs and allow immutable input, output, result and specification artifacts to be downloaded. Historical conditional-response runs reopen in the same report as a fresh model, including diagnostics and exports. Pre-contract-2 reports display a legacy warning when support and reference metadata were not recorded. The trend analysis itself is saved as a formal runner Run, so it remains visible after leaving the flexure page.

A completed trend result contains the model terms and robust intervals, conditional-effect grid, supported response-surface points and confidence limits, diagnostics, warnings, excluded rows, included specimen rows, metadata, units, source references and artifact hashes. The UI can export the result JSON, conditional-effects CSV and included-specimens CSV.

## Current limits and planned separate analyses

The current operation permits at most 250 linked specimen Runs and analyzes one comparable study/campaign, one grade, one origin, one material form and one evidence class at a time. This protects cohort separation but means the model does not pool independent studies or multiple campaigns.

For published studies, a later meta-regression should use one study-level effect estimate and its sampling variance per independent contrast, account for dependence among contrasts, and keep group-summary data distinct from specimen-level traces. Do not feed multiple digitized curve points or multiple correlated contrasts to this specimen model as if they were independent samples.

The selected model is deliberately modest: a first-order log-linear interaction. It does not automatically search all variables, choose a nonlinear response surface, estimate Shapley values, or rank causal importance. Fit one scientific contrast at a time, and only add covariates justified by the design and available sample size.

## Deployment and verification

Conditional trends require experimental-reduction image contract 2. A previous reduction image can still be used for ordinary flexure if its existing provenance checks pass, but it does not advertise conditional trends. See [mixed-version rollout](../execution-environments.md#mixed-version-rollout-conditional-flexure-trends).

The software tests cover duplicate admissions, incompatible cohorts, conditional support, geometry arithmetic, fresh and historical reports, and catalogue paging. They do not establish calibration, material properties, or project measurements. The SOP's own matched flat/upright measurements and supervised pilot remain separate.
