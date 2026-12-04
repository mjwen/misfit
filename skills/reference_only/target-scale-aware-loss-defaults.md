# Target-Scale-Aware Loss Defaults

## Hypothesis

Training instability or poor calibration may occur because loss hyperparameters
are chosen without regard to the reference target scale and tail behavior.

## Method

Use reference data only.

1. Compute distributions for energy per atom, force components, per-site force
   norms, structure-level `max_force`, stress components, and any auxiliary
   labels.
2. Report median, MAD, 90%, 95%, 99%, 99.5%, and 99.9% quantiles.
3. Separate distributions by split, source/provenance, species, structure size,
   and relevant problem tags.
4. Choose initial Huber deltas or clipping thresholds from ordinary-scale
   residual goals and reference target scale, not from extreme maxima.
5. Define high-risk subsets to monitor during training and evaluation.

## Observations From The Test

Typical observations that support this hypothesis:

- Target distributions are heavy-tailed.
- A small number of records have target magnitudes orders of magnitude larger
  than the median.
- Different splits or provenance groups have noticeably different target scales.
- Force, stress, or auxiliary-label tails are dominated by specific species or
  sources.

## Actions To Take

If the hypothesis is supported:

- Use robust losses for heavy-tailed targets.
- Predefine hard filters or downweighting for extreme reference magnitudes.
- Predefine binned metrics so model selection does not rely only on global MAE.
- Keep loss defaults in configuration with the reference statistics that
  motivated them.

If the hypothesis is not supported:

- Simpler fixed loss settings are probably adequate; still keep basic target
  distribution plots as a training audit.
