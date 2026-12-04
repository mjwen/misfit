# Sampling Strategy For Rare Regimes

## Hypothesis

Rare but important structures may be underrepresented in random batches, while
rare but low-quality structures may destabilize training if sampled normally.

## Method

Use reference data only.

1. Define bins or tags for structure size, composition, species, provenance,
   force magnitude, stress magnitude, and data-quality categories.
2. Count records in each bin and split.
3. Identify bins that are rare, high-risk, or important for deployment.
4. Decide whether each rare bin should be oversampled, normally sampled,
   downweighted, excluded, or reserved as a stress-test subset.
5. Check that train/validation/test splits contain enough examples for each
   monitored bin.

## Observations From The Test

Typical observations that support this hypothesis:

- Important species or provenance regimes have very few records.
- High-force or high-stress records are rare but valid.
- Label-quality problem tags are sparse but severe.
- Validation or test splits contain bins that are underrepresented in training.

## Actions To Take

If the hypothesis is supported:

- Use stratified sampling or stratified reporting.
- Oversample rare valid in-domain regimes only when they matter for deployment.
- Downweight or remove rare low-quality regimes.
- Build separate stress-test subsets for difficult records.

If the hypothesis is not supported:

- Random sampling is likely sufficient, but keep split-balance checks in the data
  preparation pipeline.
