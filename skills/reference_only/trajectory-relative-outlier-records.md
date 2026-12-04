# Trajectory-Relative Outlier Records

## Hypothesis

A record may not look extreme against a global cutoff yet still be an outlier
relative to other frames from the *same* peer group — an MD trajectory, a
relaxation path, or any set of frames sharing provenance. Conversely, a record
with a globally large value may be perfectly normal for a high-energy trajectory
and should not be treated as bad solely because the absolute value is large.
Trajectory-relative analysis separates local spikes from consistently
high-magnitude regimes.

The check is the same for any per-structure scalar and should be run on each
target the dataset carries — energy per atom, `max_i ||F_i||`, stress-tensor
norm, or (when present) the per-structure magnetic-force magnitude. It is the
*relative-baseline* counterpart to
[Distributional Outlier Records](distributional-outlier-records.md), which uses
a global (dataset-wide) baseline instead of a per-trajectory one.

## Method

Use reference data only. Pick the target scalar(s) of interest and repeat the
scan for each.

1. Group records into peer groups using explicit provenance fields such as
   original structure ID, ensemble, temperature, pressure, model/source name,
   and trajectory or relaxation identity.
2. Use explicit step metadata for ordering when available. Do not assume a
   filename or ID suffix is the physical step.
3. For each record compute the target scalar (e.g. `max_force = max_i ||F_i||`;
   energy per atom; stress norm; max per-site magnetic-force magnitude).
4. For each group with enough frames, compute the median and MAD of that scalar.
5. Convert MAD to a robust sigma with `robust_sigma = 1.4826 * MAD`.
6. Compute `robust_z = (value - group_median) / robust_sigma`. For a two-tailed
   target such as energy per atom, test both signs.
7. Flag a record only when all guards are satisfied:
   - robust z-score is large,
   - the absolute value is physically meaningful for that target,
   - the ratio to the group median is large.
8. Write an appendix with group ID, step, the scalar value, group median, upper
   threshold, robust z-score, ratio, and frame count.

## Observations From The Test

Typical observations that support this hypothesis:

- A record is far above its group median even though it is below a global hard
  cutoff.
- A record has a large absolute value but is close to the group median, so it is
  not a local spike.
- The same group has many ordinary frames and one or a few spikes.
- A high-energy trajectory has many consistently large-magnitude frames,
  suggesting a distinct in-domain regime rather than isolated bad records.
- The spike occurs on specific atoms or components and dominates model errors.
- Neighboring sampled frames from the same source structure are much less
  extreme.
- A global outlier category misses some group-local spikes, while a
  group-relative robust z-score catches them.

Example pattern: a trajectory has median `max_force` near `1 eV/A`, but one frame
has `max_force` above `10 eV/A`. A global `20 eV/A` cutoff would keep it, but a
trajectory-relative robust z-score plus absolute and ratio guards would flag it
as a local spike.

Opposite example pattern: a trajectory has median `max_force` near `12 eV/A`, and
a frame has `max_force` near `14 eV/A`. A global cutoff or global outlier score
may call it large, but trajectory-relative diagnostics indicate that it is
typical for that trajectory.

## Actions To Take

If the hypothesis is supported:

- Add a distinct category or tag for trajectory-relative outliers, per target.
- Report standard metrics with and without this tag.
- For ordinary near-equilibrium training, remove or downweight these local
  spikes.
- Do not automatically remove globally large values that are typical within
  their own high-energy trajectory; treat them as a separate regime or
  stress-test subset.
- For robust MD training, keep them only with explicit sampling or loss policy.
- Inspect whether spikes cluster by source structure, species, MD step, or
  simulation settings.

If the hypothesis is not supported:

- Keep global thresholds and reference-only integrity checks as the main
  data-cleaning tools.
- Investigate model-specific issues using prediction-aware diagnostics.
