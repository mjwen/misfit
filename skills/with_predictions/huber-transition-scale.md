# Huber Transition Scale

## Hypothesis

The Huber loss transition scale (delta) can be misplaced relative to the
residual distribution. Two related failure modes:

- **Delta too small.** Most residuals fall outside delta, in the linear
  MAE-like regime. This protects against outliers but weakens the gradient
  signal for genuinely large values and can compress predictions.
- **A single delta cannot fit a heavy-tailed target.** One delta is too
  restrictive for large values and too permissive for small ones. A *stepped*
  delta — larger delta for larger reference magnitude, with a cap — preserves
  robust behavior on outliers while giving large real values more quadratic
  signal.

Although stated for forces (the usual heavy-tailed target), the same reasoning
applies to any target trained under Huber. This check both diagnoses a
misplaced delta and evaluates the stepped remedy.

## Method

Use reference data with predictions.

**Diagnose the current delta:**

1. For each component (e.g. force component), compute residual `r = pred - ref`.
2. Count the fraction of residuals with `|r| > delta`.
3. Plot residual magnitude versus reference magnitude.
4. Plot `pred` versus `ref` for components and `||pred||` versus `||ref||` for
   norms.
5. Fit calibration slopes globally and in bins of reference magnitude.
6. Repeat for several deltas, such as `0.02`, `0.05`, `0.1`, `0.2`, `0.5 eV/A`
   for forces (scale the sweep to the target).

**Evaluate a stepped delta:**

7. Define bins of `|ref|` or structure-level `max` magnitude.
8. Assign larger deltas to larger-magnitude bins; cap the largest delta so
   extreme records do not dominate training.
9. Compare stepped against fixed delta using global MAE, binned MAE by reference
   magnitude, calibration slopes, energy/stress metrics, and MD stability if
   relevant.
10. Track how many residuals are in the quadratic versus linear region per bin.

## Observations From The Test

Typical observations that support this hypothesis:

- Most residuals are outside the Huber delta; gradients are effectively MAE-like
  for most components.
- Large reference values are systematically underpredicted; small ones
  overpredicted.
- Increasing delta improves calibration slopes in medium- and high-magnitude
  bins.

A useful starting schedule for force components is:

| Reference force magnitude | Huber delta |
| ---: | ---: |
| `< 0.5 eV/A` | `0.03 eV/A` |
| `0.5-2 eV/A` | `0.08 eV/A` |
| `2-5 eV/A` | `0.15 eV/A` |
| `5-10 eV/A` | `0.30 eV/A` |
| `> 10 eV/A` | `0.50 eV/A`, or downweight/filter |

These values are starting points, not universal constants. Choose them from the
dataset's target scale, residual histograms, and the intended application.

## Actions To Take

If the hypothesis is supported:

- Sweep larger deltas; choose delta from calibration plots and binned MAE, not
  global MAE alone.
- Use a stepped schedule that improves high-magnitude calibration without
  materially harming low-magnitude MAE, and keep an explicit cap for the most
  extreme records.
- Report metrics by reference-magnitude bin.

If the hypothesis is not supported:

- Keep the current fixed delta and investigate data imbalance, model capacity,
  target scaling, or optimizer settings; or consider
  [Magnitude Weighting With Caps](magnitude-weighting-with-caps.md) instead.
