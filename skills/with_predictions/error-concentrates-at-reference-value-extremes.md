# Error Concentrates At Reference-Value Extremes

## Hypothesis

Large errors may be driven by records whose *reference value* is extreme rather
than by corrupted labels. This covers two regimes of the same idea — residual
tracks a reference covariate — that differ in how the error scales with it:

- **Smooth magnitude trend.** A high-force or high-stress (or high-energy,
  high-moment) record can be valid but outside the model's well-trained region,
  so error grows smoothly with the reference magnitude.
- **Discrete out-of-distribution spike.** A single record dominates the error of
  every target at once because it contains a configuration the model never saw —
  most notably an atom whose magnetic moment is an out-of-distribution extreme,
  or a rare collective spin arrangement. Geometry, composition, and force/stress
  magnitudes look ordinary; the moment is the only outlier.

Distinguishing the two matters: the smooth case calls for magnitude-aware loss
and reporting; the discrete case is one record to verify and quarantine. The
predictions-free detector for the reference extreme itself is
[Distributional Outlier Records](../reference_only/distributional-outlier-records.md)
(global and per-element tails) — start there to obtain the flag; this playbook is
the *association* half that tests whether the flagged extreme actually drives the
residual. It is distinct from
[Symmetry Consistency Of Equivariant Labels](../reference_only/symmetry-consistency-of-labels.md)
(symmetry-equivalent disagreement, not a rare value).

## Method

Use reference data with predictions.

**Smooth magnitude trend (any target):**

1. Plot absolute error versus reference magnitude for each target.
2. Compute binned MAE by `|F_ref|`, force norm, stress magnitude, energy per
   atom, or relevant auxiliary-label magnitude.
3. Check whether relative error or absolute error is more informative for the
   target.
4. Compare the same bins across validation and test splits.
5. Inspect representative records from each high-error, high-reference-magnitude
   bin.

**Discrete out-of-distribution spike (e.g. magnetic moment):**

6. Obtain the moment-outlier flag from the reference-only
   [Distributional Outlier Records](../reference_only/distributional-outlier-records.md)
   check, or compute it here with `moment_error_table` in
   [`../scripts/error_diagnostics.py`](../scripts/error_diagnostics.py), which
   returns per atom the moment, per-element `moment_z`, and force-error magnitude.
7. Rank atoms by `moment_z` **and** by `force_error`, and require the culprit to
   be an outlier on both. This is what the reference-only check cannot do: an
   element with tiny, tightly-clustered moments (e.g. Pd here) can post a large
   `moment_z` with negligible error, and only the residual distinguishes it from
   a genuine high-spin culprit.
8. Rank structures by their most extreme atomic moment and, separately, by
   per-structure energy MAE, force MAE, and stress MAE. Check whether one record
   tops several lists at once — being #1 in energy, force, and stress
   simultaneously points to one shared cause, not independent failures.
9. Localize the error: rank that structure's atoms by force-error magnitude and
   check whether the worst atoms are the high-moment site and its near
   neighbors. Confirm geometry is otherwise normal (min interatomic distance in
   the bulk of `numerical_health.min_distance_buckets`) and the force/stress
   *labels* are not themselves outliers.
10. Test smooth-versus-discrete: a low rank correlation (Spearman) across the
    whole set combined with one catastrophic record means an isolated
    out-of-distribution case, not a systematic weakness in that target.

## Observations From The Test

Smooth-trend observations:

- High-error records are also high-reference-magnitude records.
- The label is internally consistent, but the model underpredicts the magnitude.
- Errors grow smoothly with reference magnitude rather than spiking on corrupted
  records.

Discrete-spike observations:

- One structure is the top outlier in energy, forces, and stress at the same
  time, by a wide margin over the next record.
- That structure contains an atom whose moment is the dataset extreme (e.g. the
  only atom above some threshold), while its geometry and force/stress labels are
  unremarkable.
- The largest force errors are on the high-moment atom and its nearest
  neighbors, and are directional (wrong force orientation) rather than a uniform
  magnitude shrinkage.
- The structure sits in the high-energy tail (a rare, likely metastable state).
- Moment magnitude does not correlate smoothly with error across the dataset;
  only the extreme record fails badly.

## Actions To Take

If the smooth-trend hypothesis is supported:

- Treat the records as difficult but potentially valid; do not remove them
  solely because the model error is large.
- Use binned metrics, magnitude-aware loss settings (see
  [Huber Transition Scale](huber-transition-scale.md) and
  [Magnitude Weighting With Caps](magnitude-weighting-with-caps.md)), or
  stress-test reporting.

If the discrete-spike hypothesis is supported:

- Verify the reference label. An extreme moment at ordinary coordination can be a
  DFT calculation that converged to a spurious or metastable spin state rather
  than the ground state; escalate for manual inspection before trusting it.
- If the label is valid but rare, move the record to a stress-test subset and
  report metrics with and without it (an off-scale energy error can move global
  energy MAE by double-digit percent even when force MAE barely changes).
- If adding training data, treat this as evidence of undersampled high-spin or
  rare-spin configurations rather than a model-architecture fault.

If neither is supported:

- Investigate label corruption, atom-order mismatch, missing descriptors, or
  chemistry extrapolation.
