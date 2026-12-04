# Reference-Only Diagnostics

Checks and training-planning playbooks that need only reference structures, labels, metadata, and splits — no model predictions. Use them before or independent of training a model.

Each file is one self-contained playbook built around a single *method* — a reusable way to interrogate the data — not around a specific property. A method applies to every target it makes sense for (energy, forces, stress, magnetic moments/forces), so read the file whose *idea* matches your symptom and apply it to whichever target(s) you have. Files are grouped by method; the property is a parameter inside each.

## Data cleaning

*Find suspect records from reference data alone.*

- [Label-Structure Consistency](label-structure-consistency.md) — A record may have a mismatch between structure and labels, such as permuted atom order, nonzero net force, invalid shapes, nonfinite values, or inconsistent stress representation.
- [Distributional Outlier Records](distributional-outlier-records.md) — A record can sit in the extreme tail of a reference quantity's distribution. This applies to any target the dataset carries, at two granularities:
- [Trajectory-Relative Outlier Records](trajectory-relative-outlier-records.md) — A record may not look extreme against a global cutoff yet still be an outlier relative to other frames from the *same* peer group — an MD trajectory, a relaxation path, or any set of frames sharing provenance. Conversely, a…
- [Symmetry Consistency Of Equivariant Labels](symmetry-consistency-of-labels.md) — Labels must transform correctly under the configuration's symmetry group — forces, stress, magnetic moments, and magnetic forces, each by its tensor character. Covers which group to use (nonmagnetic space group vs magnetic/Shubnikov vs spin space group, depending on SOC) and requires reporting it explicitly.
- [Split And Provenance Effects](split-and-provenance-effects.md) — Problematic records cluster by provenance, trajectory step, source identifier, or train/validation/test split. This can make a split unrepresentative or make training less stable in specific regimes.

## Training planning

*Choose loss, weighting, and sampling from the reference target distribution.*

- [Target-Scale-Aware Loss Defaults](target-scale-aware-loss-defaults.md) — Training instability or poor calibration may occur because loss hyperparameters are chosen without regard to the reference target scale and tail behavior.
- [Sampling Strategy For Rare Regimes](sampling-strategy-for-rare-regimes.md) — Rare but important structures may be underrepresented in random batches, while rare but low-quality structures may destabilize training if sampled normally.
- [Multi-Target Loss Balance](multi-target-loss-balance.md) — Energy, force, stress, and auxiliary labels have different scales and counts, so one target can dominate training before any model-specific issue appears.

## Helper code

Shared re-derivation helpers used by the prediction-aware playbooks live in [`../scripts/error_diagnostics.py`](../scripts/error_diagnostics.py): `load_records`, `per_structure_errors`, `rank_outliers`, `min_distance_pbc`, `moment_error_table`.
