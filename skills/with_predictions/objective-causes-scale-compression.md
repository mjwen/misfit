# Objective Causes Scale Compression

## Hypothesis

An MAE-like objective is aligned with global MAE but learns conditional medians.
For a heavy-tailed target, this compresses prediction magnitudes: large values
are underpredicted and small values overpredicted. Forces are the usual case,
but the same holds for any heavy-tailed target (stress components, per-atom
magnetic forces).

## Method

Use reference data with predictions.

1. Plot `pred` versus `ref` for the target's components.
2. Plot `||pred||` versus `||ref||` for vector targets.
3. Fit slopes in bins of reference magnitude.
4. Compare global MAE with binned MAE.
5. Check whether high-magnitude bins have systematic negative bias in the norm.
6. Repeat after changing the loss from MAE-like to larger-delta Huber, MSE-like
   near zero, or stepped Huber.

## Observations From The Test

Typical observations that support this hypothesis:

- Global MAE looks acceptable, but the `pred` versus `ref` slope is below one.
- Predictions are compressed toward the middle of the distribution.
- Binned MAE reveals much worse performance in high-magnitude bins than the
  global metric suggests.
- Changing from very-small-delta Huber to larger or stepped Huber improves slope
  calibration.

Statistical reason: for a constant prediction, MSE is minimized by the
conditional mean, while MAE is minimized by the conditional median. The median is
robust to tails but gives less incentive to chase rare large magnitudes.
Very-small-delta Huber behaves similarly outside delta because the gradient
magnitude is nearly constant.

## Actions To Take

If the hypothesis is supported:

- Use binned metrics rather than global MAE alone.
- Increase or step the Huber delta (see
  [Huber Transition Scale](huber-transition-scale.md)).
- Consider mild magnitude weighting with caps (see
  [Magnitude Weighting With Caps](magnitude-weighting-with-caps.md)).
- Keep robust filtering for extreme corrupted or nonrepresentative records.

If the hypothesis is not supported:

- Keep the MAE-like objective and focus on model architecture, feature coverage,
  or data labels.
