# Repeated Large Errors Across Models

## Hypothesis

A record may be problematic if several independently trained models fail on the
same structure, atom, component, or target, especially when the error is much
larger than nearby records or related trajectory frames.

## Method

Use reference data with predictions from one or more models.

1. Compute per-structure and per-atom errors for each model.
2. Rank outliers by target and by model.
3. Intersect the top outlier lists across models, seeds, architectures, or loss
   settings.
4. For shared outliers, inspect reference labels, provenance, geometry,
   neighboring trajectory frames, target magnitude, and data-quality tags.
5. Compare whether models fail in the same direction and on the same atoms or
   components.

## Observations From The Test

Typical observations that support this hypothesis:

- Multiple models have large errors on the same record.
- Errors concentrate on the same atoms or vector components.
- The record is also a reference-data outlier by force, stress, geometry, or
  auxiliary-label checks.
- Related trajectory frames are much easier for the models.

## Actions To Take

If the hypothesis is supported:

- Escalate the record for manual reference-data inspection.
- Add a data-quality tag or exclusion reason if the label is suspicious.
- If the label is valid but rare, move the record to a stress-test subset or
  handle it with explicit sampling/loss policy.
- Report metrics with and without shared hard cases.

If the hypothesis is not supported:

- Treat the failure as model- or training-specific and inspect architecture,
  loss settings, or feature coverage.
