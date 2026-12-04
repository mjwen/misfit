# Error Correlates With Reference Outlier Tags

## Hypothesis

Prediction errors may be driven by records already identifiable from
reference-only data-quality tags, such as high-force tails, symmetry-label
artifacts, geometry problems, or missing auxiliary labels.

## Method

Use reference data with predictions.

1. Join predictions with reference-only problem tags.
2. Compute metrics separately for clean records and each tag.
3. Compute binned metrics by reference magnitude, provenance, species, structure
   size, and geometry diagnostics.
4. Check whether top outliers are enriched for specific tags.
5. Repeat after excluding or downweighting the tagged records.

## Observations From The Test

Typical observations that support this hypothesis:

- Tagged records have much worse MAE or RMSE than clean records.
- Top outliers are dominated by one or two reference-data tags.
- Removing a small tagged subset dramatically changes global metrics.
- A tag affects only one target, such as magnetic labels, while energy/force
  metrics remain normal.

## Actions To Take

If the hypothesis is supported:

- Keep the reference-only tag in the dataset manifest.
- Decide whether the tag means exclusion, downweighting, masking, or separate
  stress-test reporting.
- Report standard metrics on the intended clean subset and separate metrics on
  the tagged subset.

If the hypothesis is not supported:

- Keep the records and focus on training settings or model limitations.
