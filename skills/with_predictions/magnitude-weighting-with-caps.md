# Magnitude Weighting With Caps

## Hypothesis

Large reference values are underrepresented in the loss relative to their
importance for the target application. Mild magnitude weighting can improve
large-value calibration without letting extreme outliers dominate. Forces are the
common case (force-norm weighting), but the same applies to any target where the
large-magnitude regime matters (stress, per-atom magnetic forces).

## Method

Use reference data with predictions.

1. Compute per-structure `max` magnitude and per-component `|ref|` for the
   target.
2. Define a capped weight, for example `weight = clip(|ref| / R0, min_w, max_w)`.
3. Try component-level and structure-level weighting separately.
4. Compare global MAE, binned MAE, calibration slopes, and training stability.
5. Inspect whether very high-magnitude records dominate batches or gradients.

## Observations From The Test

Typical observations that support this hypothesis:

- High-magnitude bins have high MAE and low calibration slope.
- High-magnitude structures are valid for the target domain, so removing them is
  not appropriate.
- Unweighted training improves common low-magnitude cases but neglects rare
  high-magnitude cases.
- A small number of extremely large-magnitude records exists, making uncapped
  weighting risky.

## Actions To Take

If the hypothesis is supported:

- Use capped weights only.
- Combine weighting with hard filters for extreme records using thresholds
  appropriate to the dataset and target application.
- Monitor gradient norms and per-bin metrics.

If the hypothesis is not supported:

- Do not add weighting complexity; prefer data cleaning or Huber tuning (see
  [Huber Transition Scale](huber-transition-scale.md)).
