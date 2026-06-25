# Prediction-Based Training Diagnostics For Heavy-Tailed MLIP Targets

Use these checks after predictions are available, or when comparing training
runs. These methods may use reference values, predictions, residuals, model
metadata, and loss settings. Each section is framed as a testable hypothesis,
with methods, observations, and actions. The examples describe common MLIP
training failure modes rather than a specific dataset.

## Huber Delta Too Small

### Hypothesis

The Huber loss delta is so small that most force residuals are in the linear
MAE-like regime. This protects against outliers, but can weaken the gradient
signal for genuinely large forces and lead to compressed force predictions.

### Method

Use reference data with predictions.

1. For each force component, compute residual `r = F_pred - F_ref`.
2. Count the fraction of residuals with `|r| > delta`.
3. Plot residual magnitude versus reference force magnitude.
4. Plot `F_pred` versus `F_ref` for components and `||F_pred||` versus
   `||F_ref||` for force norms.
5. Fit calibration slopes globally and in bins of `|F_ref|`.
6. Repeat for several Huber deltas, such as `0.02`, `0.05`, `0.1`, `0.2`, and
   `0.5 eV/A`.

### Observations From The Test

Typical observations that support this hypothesis:

- Most residuals are outside the Huber delta.
- The loss is intended to be Huber, but the gradients are effectively MAE-like
  for most force components.
- Large reference forces are systematically underpredicted.
- Small reference forces are systematically overpredicted.
- Increasing delta improves calibration slopes in medium- and high-force bins.

### Actions To Take

If the hypothesis is supported:

- Sweep larger Huber deltas.
- Prefer choosing delta from calibration plots and binned MAE, not only global
  MAE.
- Consider stepped or adaptive delta based on `|F_ref|`.

If the hypothesis is not supported:

- Keep the current delta and investigate data imbalance, model capacity, target
  scaling, or optimizer settings.

## Stepped Huber Delta By Reference Force Magnitude

### Hypothesis

A single Huber delta is too restrictive for large forces and too permissive for
small forces. A stepped delta can preserve robust behavior for outliers while
giving larger real forces more quadratic training signal.

### Method

Use reference data with predictions.

1. Define bins of `|F_ref|` or structure-level `max_force`.
2. Assign larger Huber deltas to larger reference-force bins.
3. Cap the largest delta so extreme records do not dominate training.
4. Compare against fixed-delta Huber using:
   - global force MAE,
   - binned force MAE by `|F_ref|`,
   - force calibration slopes,
   - energy and stress metrics,
   - MD stability if relevant.
5. Track how many residuals are in the quadratic versus linear region for each
   bin.

### Observations From The Test

A useful starting schedule for force components is:

| Reference force magnitude | Huber delta |
| ---: | ---: |
| `< 0.5 eV/A` | `0.03 eV/A` |
| `0.5-2 eV/A` | `0.08 eV/A` |
| `2-5 eV/A` | `0.15 eV/A` |
| `5-10 eV/A` | `0.30 eV/A` |
| `> 10 eV/A` | `0.50 eV/A`, or downweight/filter |

These values are starting points, not universal constants. Choose them from the
dataset's force scale, residual histograms, and the target application.

### Actions To Take

If the hypothesis is supported:

- Use the stepped schedule that improves high-force calibration without
  materially harming low-force MAE.
- Keep an explicit cap for very high-force records.
- Report metrics by force-magnitude bin.

If the hypothesis is not supported:

- Return to a fixed Huber delta or use force-norm weighting instead.

## MAE Objective Causes Force-Scale Compression

### Hypothesis

MAE-like training is aligned with global MAE but may learn conditional medians.
For heavy-tailed force distributions, this can compress prediction magnitudes:
large forces are underpredicted and small forces are overpredicted.

### Method

Use reference data with predictions.

1. Plot `F_pred` versus `F_ref` for force components.
2. Plot `||F_pred||` versus `||F_ref||`.
3. Fit slopes in bins of `|F_ref|`.
4. Compare global MAE with binned MAE.
5. Check whether high-force bins have systematic negative bias in force norm.
6. Repeat after changing the loss from MAE-like to larger-delta Huber, MSE-like
   near zero, or stepped Huber.

### Observations From The Test

Typical observations that support this hypothesis:

- Global MAE looks acceptable, but the `F_pred` versus `F_ref` slope is below
  one.
- Force-norm predictions are compressed toward the middle of the distribution.
- Binned MAE reveals much worse performance in high-force bins than the global
  metric suggests.
- Changing from very-small-delta Huber to larger or stepped Huber improves slope
  calibration.

Statistical reason: for a constant prediction, MSE is minimized by the
conditional mean, while MAE is minimized by the conditional median. The median is
robust to tails, but gives less incentive to chase rare large magnitudes.
Very-small-delta Huber behaves similarly outside delta because the gradient
magnitude is nearly constant.

### Actions To Take

If the hypothesis is supported:

- Use binned metrics rather than global MAE alone.
- Increase or step Huber delta.
- Consider mild force-magnitude weighting with caps.
- Keep robust filtering for extreme corrupted or nonrepresentative records.

If the hypothesis is not supported:

- Keep the MAE-like objective and focus on model architecture, feature coverage,
  or data labels.

## Force-Norm Weighting With Caps

### Hypothesis

Large reference forces are underrepresented in the loss relative to their
importance for the target application. Mild force-norm weighting can improve
large-force calibration without letting extreme outliers dominate.

### Method

Use reference data with predictions.

1. Compute per-structure `max_force` and per-component `|F_ref|`.
2. Define a capped weight, for example:
   `weight = clip(|F_ref| / F0, min_w, max_w)`.
3. Try component-level and structure-level weighting separately.
4. Compare global MAE, binned MAE, calibration slopes, and training stability.
5. Inspect whether very high-force records dominate batches or gradients.

### Observations From The Test

Typical observations that support this hypothesis:

- High-force bins have high MAE and low calibration slope.
- High-force structures are valid for the target domain, so removing them is not
  appropriate.
- Unweighted training improves common low-force cases but neglects rare
  high-force cases.
- A small number of extremely large-force records exists, making uncapped
  weighting risky.

### Actions To Take

If the hypothesis is supported:

- Use capped weights only.
- Combine weighting with hard filters for extreme records using thresholds
  appropriate to the dataset and target application.
- Monitor gradient norms and per-bin metrics.

If the hypothesis is not supported:

- Do not add weighting complexity; prefer data cleaning or Huber tuning.

## Metric Alignment And Reporting

### Hypothesis

The final metric, such as global force MAE, hides important behavior across force
magnitude, chemistry, or data-quality categories. Optimizing only global MAE may
select a model that is poorly calibrated for important subsets.

### Method

Use reference data with predictions.

1. Report global force MAE.
2. Report force MAE binned by `|F_ref|` and by structure-level `max_force`.
3. Report metrics with and without known high-risk categories, such as force
   outliers or symmetry-label artifacts.
4. Report calibration slope and bias for components and norms.
5. Track energy, force, and stress metrics together to avoid improving one target
   by damaging another.

### Observations From The Test

Typical observations that support this hypothesis:

- Global MAE improves while high-force calibration worsens.
- A model looks good overall but fails specific species, force-magnitude bins, or
  data-quality subsets.
- Outlier tables are dominated by records from known high-risk categories.

### Actions To Take

If the hypothesis is supported:

- Use model-selection criteria that include binned MAE and calibration, not only
  global MAE.
- Maintain separate "standard" and "stress-test" evaluation subsets.
- Decide explicitly whether high-force or otherwise difficult records are
  in-domain.

If the hypothesis is not supported:

- Global MAE may be adequate for model selection, but still keep basic
  diagnostic plots for regression testing.
