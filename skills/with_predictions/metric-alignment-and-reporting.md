# Metric Alignment And Reporting

## Hypothesis

A single global metric, such as global force MAE, hides important behavior across
reference magnitude, chemistry, or data-quality categories. Optimizing only the
global metric may select a model that is poorly calibrated for important subsets.
This applies to every target — energy, forces, stress, magnetic quantities — and
to every axis along which performance can vary.

## Method

Use reference data with predictions.

1. Report the global metric for each target (energy, force, stress, and any
   magnetic target).
2. Report each target's MAE binned by reference magnitude (e.g. `|F_ref|` and
   structure-level `max_force`) and by species.
3. Report metrics with and without known high-risk categories, such as
   distributional or trajectory-relative outliers, out-of-distribution magnetic
   moments, or symmetry-label artifacts.
4. Report calibration slope and bias for components and norms.
5. Track energy, force, stress, and magnetic metrics together to avoid improving
   one target by damaging another.

## Observations From The Test

Typical observations that support this hypothesis:

- A global metric improves while high-magnitude calibration worsens.
- A model looks good overall but fails specific species, magnitude bins, or
  data-quality subsets.
- Outlier tables are dominated by records from known high-risk categories.

## Actions To Take

If the hypothesis is supported:

- Use model-selection criteria that include binned MAE and calibration, not only
  the global metric.
- Maintain separate "standard" and "stress-test" evaluation subsets (the latter
  built from the reference-only outlier tags).
- Decide explicitly whether high-magnitude or otherwise difficult records are
  in-domain.

If the hypothesis is not supported:

- The global metric may be adequate for model selection, but still keep basic
  diagnostic plots for regression testing.
