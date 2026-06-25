# Reference-Only Training Planning For MLIP Datasets

Use these checks before predictions exist to choose conservative training
settings from the reference target distribution. These playbooks do not diagnose
model residuals; they prepare loss, weighting, sampling, and reporting choices
from reference structures, labels, metadata, and splits.

## Target-Scale-Aware Loss Defaults

### Hypothesis

Training instability or poor calibration may occur because loss hyperparameters
are chosen without regard to the reference target scale and tail behavior.

### Method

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

### Observations From The Test

Typical observations that support this hypothesis:

- Target distributions are heavy-tailed.
- A small number of records have target magnitudes orders of magnitude larger
  than the median.
- Different splits or provenance groups have noticeably different target scales.
- Force, stress, or auxiliary-label tails are dominated by specific species or
  sources.

### Actions To Take

If the hypothesis is supported:

- Use robust losses for heavy-tailed targets.
- Predefine hard filters or downweighting for extreme reference magnitudes.
- Predefine binned metrics so model selection does not rely only on global MAE.
- Keep loss defaults in configuration with the reference statistics that
  motivated them.

If the hypothesis is not supported:

- Simpler fixed loss settings are probably adequate; still keep basic target
  distribution plots as a training audit.

## Sampling Strategy For Rare Regimes

### Hypothesis

Rare but important structures may be underrepresented in random batches, while
rare but low-quality structures may destabilize training if sampled normally.

### Method

Use reference data only.

1. Define bins or tags for structure size, composition, species, provenance,
   force magnitude, stress magnitude, and data-quality categories.
2. Count records in each bin and split.
3. Identify bins that are rare, high-risk, or important for deployment.
4. Decide whether each rare bin should be oversampled, normally sampled,
   downweighted, excluded, or reserved as a stress-test subset.
5. Check that train/validation/test splits contain enough examples for each
   monitored bin.

### Observations From The Test

Typical observations that support this hypothesis:

- Important species or provenance regimes have very few records.
- High-force or high-stress records are rare but valid.
- Label-quality problem tags are sparse but severe.
- Validation or test splits contain bins that are underrepresented in training.

### Actions To Take

If the hypothesis is supported:

- Use stratified sampling or stratified reporting.
- Oversample rare valid in-domain regimes only when they matter for deployment.
- Downweight or remove rare low-quality regimes.
- Build separate stress-test subsets for difficult records.

If the hypothesis is not supported:

- Random sampling is likely sufficient, but keep split-balance checks in the data
  preparation pipeline.

## Multi-Target Loss Balance

### Hypothesis

Energy, force, stress, and auxiliary labels have different scales and counts, so
one target can dominate training before any model-specific issue appears.

### Method

Use reference data only.

1. Count target terms per structure, such as one energy, `3N` force components,
   six or nine stress components, and optional auxiliary labels.
2. Estimate typical target magnitudes and intended metric scales for each target.
3. Choose initial loss weights so each target contributes deliberately rather
   than by accidental target count or unit scale.
4. Record which targets are unavailable or masked for some records.
5. Define per-target metrics and missing-label reporting before training starts.

### Observations From The Test

Typical observations that support this hypothesis:

- Force terms vastly outnumber energy and stress terms.
- Auxiliary labels are missing for a nontrivial fraction of structures.
- One target has much heavier tails than the others.
- A target's units or sign convention are uncertain.

### Actions To Take

If the hypothesis is supported:

- Normalize or weight targets explicitly.
- Mask missing auxiliary labels rather than filling them silently when the model
  should not learn from missing values.
- Report per-target metrics separately and avoid judging unavailable targets as
  zero error.

If the hypothesis is not supported:

- Use simpler target weights, but document the assumed units and term counts.
