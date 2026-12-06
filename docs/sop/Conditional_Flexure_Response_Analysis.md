# Conditional flexure response analysis

## Purpose

This optional analysis estimates how a selected factor's association with a three-point-bending outcome changes across a second factor. A typical question is: for each extra 1 mm of specimen depth, how does the fitted outcome change at low versus high infill?

The unit of analysis is one physical specimen. A test curve is reduced to specimen-level metrics before it can enter the model. Thousands of sampled points in one curve and pixels digitized from one curve are never counted as thousands of specimens.

This is an exploratory within-cohort interaction model. It is not a study-level meta-analysis, a per-specimen causal attribution method, or a prediction model for an untested coupon.

## Analysis unit and cohort boundaries

The new runner operation is flexure-trends. It accepts completed, immutable flexural specimen Runs and links each result back to its source Run, raw input digest, reduced result digest, and processing ID.

A model request selects one:

- data origin: laboratory, published, or synthetic;
- campaign;
- material or structure form: solid FDM, modified PLA, injection-moulded polymer, lattice, or other;
- evidence class: raw measurement or digitized specimen trace;
- outcome, focal factor, moderator, and any declared covariates.

The backend independently checks each selected Run against that cohort. It excludes rows from a different cohort, rows whose outcome is ineligible, non-positive outcomes, and rows with missing or invalid selected factors. The same physical specimen may have only one primary reduction in one analysis.

The existing flexure Run schema is the canonical interface. Dataset-agnostic means that the model does not name Harvard, Kaolin, A01, or A02 and can operate on any dataset normalized to this schema. It does not mean that arbitrary spreadsheet formats are parsed automatically. A source-specific importer must still map its raw file and study conventions into specimen Runs with explicit provenance.

Keep the specialized source roles separate when adding those adapters: Harvard is a raw-record parsing source; Kaolin's formula arithmetic belongs in the formula/reduction stage; A01 and A02 are separate, close PLA comparison cohorts. Record study, group, specimen, source location, evidence class, geometry, span, orientation, rate, conditioning, material form, and units on each normalized observation. Do not collapse source-specific parsing or formula assumptions into the common response model.

Group means and standard deviations are a separate evidence class and are not accepted as specimen rows here. Derived geometry is recorded as geometry evidence and is not treated as an independently measured specimen. Literature group summaries require a distinct study-level effect-size workflow.

## Model

For positive outcome Y, numeric focal factor x, numeric moderator z, numeric adjustment covariates W, and optional batch indicators, the current model is:

$$
\log(Y_i) = \beta_0 + \beta_1 x_i^* + \beta_2 z_i^* +
\beta_3 (x_i^* z_i^*) + \gamma^T W_i^* + \delta_{b(i)} + \epsilon_i
$$

Numeric terms are centered and scaled for numerical stability. Categorical adjustment covariates use reference-level indicator columns. Production-batch fixed effects are optional and default on when the design can identify them. The entered outcome remains in its recorded units; logarithms are used for estimation.

The interaction is reported as a finite contrast: the estimated percent change in the outcome for the declared focal-factor step, evaluated across moderator values that are supported by the observed data. For depth 1 mm and infill 10 percentage points, the result answers that specific contrast within this fitted cohort.

The interface also displays a fitted geometric-mean response surface over a small grid. Grid cells outside the convex hull of observed focal-factor and moderator-factor values are omitted. Missing covariates, exact unit mismatches, rank deficiency, inadequate residual degrees of freedom, insufficient specimen counts, and factors without variation stop the run with an actionable error.

## Uncertainty and interpretation

The charts show 95% confidence intervals for fitted mean contrasts, not prediction intervals for future specimens.

- With at least 10 independent production-batch IDs, uncertainty uses a CR1 cluster-robust covariance and t critical values with batch_count minus one degrees of freedom.
- With fewer than 10 batches, uncertainty uses HC3 heteroskedasticity-robust specimen-level covariance and the result warns that between-batch uncertainty is not estimated.
- The model requires at least the declared specimen minimum, at least eight specimens, and five more observations than fitted coefficients.
- A rank-deficient model is rejected; a design-matrix condition number above 1000 is flagged.

The moderator-specific percent changes are model associations conditional on the selected covariates and cohort. They do not prove that changing a factor causes the outcome to change. A poorly balanced or confounded dataset can still produce a mathematically estimable but scientifically weak model. Check the printed included-specimen list, exclusions, factors, study and group identities, and uncertainty method before interpreting the curve.

For causal or engineering-design conclusions, prefer randomized or deliberately balanced experiments, predeclare factor ranges and outcomes, retain independent manufacturing batches, and verify model assumptions using residual plots and holdout specimens. Those design and diagnostic steps are not implemented as an automatic claim of validity here.

## Data Browser and saved outputs

The GUI adds an Analysis catalogue with three views:

- Analysis runs: searchable and paginated specimen, trend, campaign, tensile, and FEM runs, with operation, cohort and status filters.
- Saved studies: searchable desktop study workspaces.
- Attempts: queued, running, failed, cancelled and completed execution attempts.

Run details show linked source Run IDs and allow immutable input, output, result and specification artifacts to be downloaded. Historical conditional-response runs reopen with the conditional-effect plot and fitted response surface. The trend analysis itself is saved as a formal runner Run, so it remains visible after leaving the flexure page.

A completed trend result contains the model terms and robust intervals, conditional-effect grid, supported response-surface points and confidence limits, diagnostics, warnings, excluded rows, included specimen rows, metadata, units, source references and artifact hashes. The UI can export the result JSON, conditional-effects CSV and included-specimens CSV.

## Current limits and planned separate analyses

The current operation permits at most 250 linked specimen Runs and analyzes one campaign, one origin, one material form and one evidence class at a time. This protects cohort separation but means the model does not pool independent studies or multiple campaigns.

For published studies, a later meta-regression should use one study-level effect estimate and its sampling variance per independent contrast, account for dependence among contrasts, and keep group-summary data distinct from specimen-level traces. Do not feed multiple digitized curve points or multiple correlated contrasts to this specimen model as if they were independent samples.

The selected model is deliberately modest: a first-order log-linear interaction. It does not automatically search all variables, choose a nonlinear response surface, estimate Shapley values, or rank causal importance. Fit one scientific contrast at a time, and only add covariates justified by the design and available sample size.

## Implementation and verification state

The feature is on branch codex/flexure-conditional-trends-browser-20261206, based on main at daba3de8921f2c49cabd66a7f087cfce115bf64f. It updates the formal runner pipeline, experimental-reduction image, API, GUI cohort metadata, saved-analysis catalogue and documentation.

Static verification on the branch: Ruff checks and formatting checks pass; the frontend TypeScript and production build pass; git diff --check passes. Isolated runner, exp-reduction and GUI images were built under codex-flexure-trends tags, with the edited working tree marked dirty; none was started or deployed. The full test suites were not run. No current dataset was fitted in this implementation pass, no experimental trend values are claimed, and no live deployment was changed. Statistical behavior still needs review with eligible specimen records and synthetic numerical benchmarks before scientific use.
