# Prediction-Aware Data Cleaning Diagnostics For MLIP Datasets

Use these checks after model predictions are available to decide whether large
errors point back to data-quality issues. These playbooks use reference values,
predictions, residuals, model metadata, and structure IDs. They should not
replace reference-only audits; instead, use them to prioritize which records or
data-quality hypotheses deserve deeper inspection.

## Repeated Large Errors Across Models

### Hypothesis

A record may be problematic if several independently trained models fail on the
same structure, atom, component, or target, especially when the error is much
larger than nearby records or related trajectory frames.

### Method

Use reference data with predictions from one or more models.

1. Compute per-structure and per-atom errors for each model.
2. Rank outliers by target and by model.
3. Intersect the top outlier lists across models, seeds, architectures, or loss
   settings.
4. For shared outliers, inspect reference labels, provenance, geometry,
   neighboring trajectory frames, target magnitude, and data-quality tags.
5. Compare whether models fail in the same direction and on the same atoms or
   components.

### Observations From The Test

Typical observations that support this hypothesis:

- Multiple models have large errors on the same record.
- Errors concentrate on the same atoms or vector components.
- The record is also a reference-data outlier by force, stress, geometry, or
  auxiliary-label checks.
- Related trajectory frames are much easier for the models.

### Actions To Take

If the hypothesis is supported:

- Escalate the record for manual reference-data inspection.
- Add a data-quality tag or exclusion reason if the label is suspicious.
- If the label is valid but rare, move the record to a stress-test subset or
  handle it with explicit sampling/loss policy.
- Report metrics with and without shared hard cases.

If the hypothesis is not supported:

- Treat the failure as model- or training-specific and inspect architecture,
  loss settings, or feature coverage.

## Error Correlates With Reference Outlier Tags

### Hypothesis

Prediction errors may be driven by records already identifiable from
reference-only data-quality tags, such as high-force tails, symmetry-label
artifacts, geometry problems, or missing auxiliary labels.

### Method

Use reference data with predictions.

1. Join predictions with reference-only problem tags.
2. Compute metrics separately for clean records and each tag.
3. Compute binned metrics by reference magnitude, provenance, species, structure
   size, and geometry diagnostics.
4. Check whether top outliers are enriched for specific tags.
5. Repeat after excluding or downweighting the tagged records.

### Observations From The Test

Typical observations that support this hypothesis:

- Tagged records have much worse MAE or RMSE than clean records.
- Top outliers are dominated by one or two reference-data tags.
- Removing a small tagged subset dramatically changes global metrics.
- A tag affects only one target, such as magnetic labels, while energy/force
  metrics remain normal.

### Actions To Take

If the hypothesis is supported:

- Keep the reference-only tag in the dataset manifest.
- Decide whether the tag means exclusion, downweighting, masking, or separate
  stress-test reporting.
- Report standard metrics on the intended clean subset and separate metrics on
  the tagged subset.

If the hypothesis is not supported:

- Keep the records and focus on training settings or model limitations.

## Label Magnitude Versus Error Magnitude

### Hypothesis

Large errors may be caused by unusual reference magnitudes rather than corrupted
labels. A high-force or high-stress record can be valid but outside the model's
well-trained region.

### Method

Use reference data with predictions.

1. Plot absolute error versus reference magnitude for each target.
2. Compute binned MAE by `|F_ref|`, force norm, stress magnitude, energy per
   atom, or relevant auxiliary-label magnitude.
3. Check whether relative error or absolute error is more informative for the
   target.
4. Compare the same bins across validation and test splits.
5. Inspect representative records from each high-error, high-reference-magnitude
   bin.

### Observations From The Test

Typical observations that support this hypothesis:

- High-error records are also high-reference-magnitude records.
- The label is internally consistent, but the model underpredicts the magnitude.
- Errors grow smoothly with reference magnitude rather than spiking on corrupted
  records.

### Actions To Take

If the hypothesis is supported:

- Treat the records as difficult but potentially valid.
- Do not remove them solely because the model error is large.
- Use binned metrics, force-magnitude-aware loss settings, or stress-test
  reporting.

If the hypothesis is not supported:

- Investigate label corruption, atom-order mismatch, missing descriptors, or
  chemistry extrapolation.
