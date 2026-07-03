# Reference-Only Data Cleaning Diagnostics For MLIP Datasets

Use these checks before or independent of model predictions. Every method in this
file should be answerable from reference structures, labels, metadata, and splits
alone. Each section is framed as a testable hypothesis, with methods,
observations, and actions. The examples are typical MLIP failure modes and should
be adapted to the dataset being analyzed.

## High-Force Outlier Records

### Hypothesis

Some structures contain unusually large reference forces. These may be legitimate
high-energy MD frames, but they can dominate training gradients or expose
regions that are not representative of the intended application.

### Method

Use reference data only.

1. Compute the per-site force norm for every record.
2. Store `max_force = max_i ||F_i||` for each structure.
3. Plot the distribution of `max_force` on linear and log scales.
4. Report counts above fixed thresholds such as `5`, `10`, `20`, and `30 eV/A`.
5. Report robust statistical outliers, for example median/MAD bounds or high
   quantiles such as 99%, 99.5%, and 99.9%.
6. Inspect top outliers by structure ID, composition, provenance, minimum
   distances, net force, stress norm, and related trajectory or relaxation frames.
7. Compare the suspicious frame against neighboring frames from the same
   trajectory, relaxation, or source structure when provenance allows it.

### Observations From The Test

Typical observations that support this hypothesis:

- The `max_force` distribution has a long tail relative to the median.
- A small fraction of structures accounts for most of the largest reference
  force magnitudes.
- Some high-force records are internally consistent: net force is near zero,
  atom ordering is stable, and no severe short contact is visible.
- A suspicious frame is much larger in force magnitude than neighboring frames
  from the same trajectory or relaxation path.
- The same chemical species or structural motif repeatedly appears in the
  high-force tail.

Example pattern: a structure can have force-balanced labels and reasonable
nearest-neighbor distances, but still contain one or two atoms with forces above
`10 eV/A`. Such a record is not necessarily corrupted, but it is a high-force
training and evaluation stress case.

### Actions To Take

If the hypothesis is supported:

- Tag high-force records explicitly in the dataset manifest.
- Remove extreme records above a hard threshold such as `20 eV/A` or `30 eV/A`
  for ordinary near-equilibrium training.
- Define a separate high-force subset for stress testing or specialized training.
- Keep high-force records only if they are in-domain for the intended model use.
- If keeping them, pass their tags to the training pipeline so weighting or loss
  choices can handle them deliberately.

If the hypothesis is not supported:

- Keep the records and look for other causes, such as symmetry-label artifacts,
  chemistry coverage, structure-label mismatch, or target imbalance.

## Trajectory-Relative Force Outlier Records

### Hypothesis

A structure may not look extreme by a global force cutoff but can still be an
outlier relative to other frames from the same MD trajectory or relaxation path.
Conversely, a structure with a large absolute force may be normal for a
high-energy trajectory and should not be treated as bad solely because the value
is globally large. Trajectory-relative analysis separates local spikes from
consistently high-force trajectories.

### Method

Use reference data only.

1. Group records into trajectories using explicit provenance fields such as
   original structure ID, ensemble, temperature, pressure, model/source name, and
   trajectory or relaxation identity.
2. Use explicit step metadata for ordering when available. Do not assume a
   filename or ID suffix is the physical step.
3. For each record, compute `max_force = max_i ||F_i||`.
4. For each trajectory with enough frames, compute the median and MAD of
   `max_force`.
5. Convert MAD to a robust sigma with `robust_sigma = 1.4826 * MAD`.
6. Compute `robust_z = (max_force - trajectory_median) / robust_sigma`.
7. Flag a record only when all guards are satisfied:
   - robust z-score is large,
   - absolute `max_force` is physically meaningful,
   - force ratio to the trajectory median is large.
8. Write an appendix with trajectory ID, step, `max_force`, trajectory median,
   upper threshold, robust z-score, force ratio, and frame count.

### Observations From The Test

Typical observations that support this hypothesis:

- A record is far above its trajectory median even though it is below a global
  hard cutoff.
- A record has a large absolute force but is close to the trajectory median, so
  it is not a local spike.
- The same trajectory has many ordinary frames and one or a few force spikes.
- A high-energy trajectory has many consistently large-force frames, suggesting
  a distinct in-domain regime rather than isolated bad records.
- The spike occurs on specific atoms or components and dominates model errors.
- Neighboring sampled frames from the same source structure are much less
  extreme.
- A global force-outlier category misses some trajectory-local spikes, while a
  trajectory-relative robust z-score catches them.

Example pattern: a trajectory has median `max_force` near `1 eV/A`, but one
frame has `max_force` above `10 eV/A`. A global `20 eV/A` cutoff would keep it,
but a trajectory-relative robust z-score plus absolute and ratio guards would
flag it as a local spike.

Opposite example pattern: a trajectory has median `max_force` near `12 eV/A`,
and a frame has `max_force` near `14 eV/A`. A global cutoff or global outlier
score may call it large, but trajectory-relative diagnostics indicate that it is
typical for that trajectory.

### Actions To Take

If the hypothesis is supported:

- Add a distinct category or tag for trajectory-relative force outliers.
- Report standard metrics with and without this tag.
- For ordinary near-equilibrium training, remove or downweight these local
  spikes.
- Do not automatically remove globally large-force frames that are typical
  within their own high-energy trajectory; treat them as a separate regime or
  stress-test subset.
- For robust MD training, keep them only with explicit sampling or loss policy.
- Inspect whether spikes cluster by source structure, species, MD step, or
  simulation settings.

If the hypothesis is not supported:

- Keep global force thresholds and reference-only integrity checks as the main
  data-cleaning tools.
- Investigate model-specific issues using prediction-aware diagnostics.

## Symmetry-Inconsistent Magnetic Moment Labels

### Hypothesis

Some magnetic moment labels are inconsistent across sites that are equivalent
under strict structural symmetry. The model may be penalized for failing to
learn labels that conflict with the physical symmetry of the structure.

### Method

Use reference data only.

1. Use a symmetry engine such as spglib to compute strict spatial symmetry
   orbits.
2. For each orbit, compute the spread of absolute magnetic moments for each
   available labeling scheme.
3. Check independent magnetic-label sources separately; do not use one
   partitioning scheme as the basis for validating another.
4. Use separate category IDs or labels for each scheme and for strict versus
   loose symmetry checks.
5. Compare strict symmetry checks against a looser, FYI-only symmetry tolerance
   for distorted MD structures.
6. Summarize violations by element, source structure, provenance, and split.

### Observations From The Test

Typical observations that support this hypothesis:

- Two magnetic-label schemes disagree in which records are problematic.
- One scheme shows a large within-orbit moment spread while another is nearly
  clean.
- Strict-symmetry checks catch highly symmetric records, while loose-symmetry
  checks mostly provide FYI diagnostics for distorted MD frames.
- Problematic magnetic labels cluster in specific elements, oxidation states, or
  partitioning schemes.

### Actions To Take

If the hypothesis is supported:

- Remove or downweight affected records for magnetic-label training.
- Keep the record for energy/force training only if those labels are otherwise
  clean and the training pipeline can mask magnetic labels.
- Analyze each label source separately; avoid merging different reasons into one
  category.

If the hypothesis is not supported:

- Keep the records and focus on force/stress/energy quality or model calibration.

## Label-Structure Consistency

### Hypothesis

A record may have a mismatch between structure and labels, such as permuted atom
order, nonzero net force, invalid shapes, nonfinite values, or inconsistent
stress representation.

### Method

Use reference data only.

1. Verify finite energy, forces, stress, charges, and moments.
2. Check force shape is `(nsites, 3)` and per-site labels have length `nsites`.
3. Check stress shape and convert Voigt notation consistently.
4. Compute net force and compare against a tight tolerance.
5. Confirm repeated versions of the same structure ID agree across dataset
   releases when possible.
6. For suspicious examples, inspect per-site forces and atom ordering manually.

### Observations From The Test

Typical observations that support this hypothesis:

- Force labels differ between dataset versions for the same structure ID.
- Atom order differs between structure and labels.
- Net force is unexpectedly large for a static reference calculation.
- Stress is not symmetric, has the wrong shape, or uses inconsistent units/sign.
- The record has nonfinite labels or per-site arrays that do not match `nsites`.

Typical observations that argue against corruption:

- Dataset versions agree exactly for the same structure ID.
- Net force is near zero.
- Per-site arrays match the atom order and `nsites`.
- Geometry is plausible, even if the force magnitude is large.

### Actions To Take

If the hypothesis is supported:

- Remove corrupted records from all training and evaluation splits.
- Keep a separate manifest of removed records and the exact reason.
- Prefer hard exclusion for nonfinite values, invalid shapes, and severe
  label-structure mismatch.

If the hypothesis is not supported:

- Treat the record as physically difficult or out-of-distribution rather than
  corrupted.

## Split And Provenance Effects

### Hypothesis

Problematic records cluster by provenance, trajectory step, source identifier, or
train/validation/test split. This can make a split unrepresentative or make
training less stable in specific regimes.

### Method

Use reference data only.

1. Parse source IDs and provenance fields that distinguish static structures,
   MD frames, relaxations, generated structures, or other data sources.
2. Use explicit provenance fields as the actual MD or relaxation step when
   available; do not assume a filename or ID suffix has that meaning.
3. Count reference-data problem categories by split and by provenance fields.
4. For each original structure or trajectory family, compare suspicious frames
   to neighboring sampled frames.
5. Summarize whether high-force, symmetry, nonfinite, or shape problems are
   concentrated in a small number of provenance groups.

### Observations From The Test

Typical observations that support this hypothesis:

- Problem categories cluster in a specific split or provenance source.
- High reference force magnitudes cluster at early MD steps, late MD steps, or
  failed relaxation regions.
- A suffix or filename index is not the same as the true trajectory step.
- A small number of original structures contribute many outlier frames.

### Actions To Take

If the hypothesis is supported:

- Stratify downstream evaluation by provenance and problem category.
- Avoid drawing dataset-quality conclusions from a small number of unusual
  trajectory frames.
- Consider excluding specific high-risk provenance groups from standard splits
  while keeping them for stress tests.

If the hypothesis is not supported:

- Treat problematic records as broadly distributed and handle them through global
  filters or robust training.
