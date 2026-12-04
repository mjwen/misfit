# Prediction-Aware Diagnostics

Playbooks that use model predictions and residuals alongside reference data — to trace large errors back to data-quality issues and to diagnose training/loss behavior. They complement, not replace, the reference-only audits.

Each file is one self-contained playbook built around a single *method* — a reusable way to interrogate the data — not around a specific property. A method applies to every target it makes sense for (energy, forces, stress, magnetic moments/forces), so read the file whose *idea* matches your symptom and apply it to whichever target(s) you have. Files are grouped by method; the property is a parameter inside each.

## Data cleaning

*Decide whether large prediction errors point back to the data.*

- [Start From The Analysis Payload](using-the-analysis-payload.md) *(overview)* — This is the shared starting point for every prediction-aware playbook in this folder (see the [README](README.md) index). `misfit analyze` already computes most of what their Methods ask for. Read `analysis_payload.json` first…
- [Error Correlates With Reference Outlier Tags](error-correlates-with-reference-outlier-tags.md) — Prediction errors may be driven by records already identifiable from reference-only data-quality tags, such as high-force tails, symmetry-label artifacts, geometry problems, or missing auxiliary labels.
- [Error Concentrates At Reference-Value Extremes](error-concentrates-at-reference-value-extremes.md) — Large errors may be driven by records whose *reference value* is extreme rather than by corrupted labels. This covers two regimes of the same idea — residual tracks a reference covariate — that differ in how the error scales…
- [Repeated Large Errors Across Models](repeated-large-errors-across-models.md) — A record may be problematic if several independently trained models fail on the same structure, atom, component, or target, especially when the error is much larger than nearby records or related trajectory frames.

## Training planning

*Diagnose loss/objective behavior on heavy-tailed targets from predictions.*

- [Huber Transition Scale](huber-transition-scale.md) — The Huber loss transition scale (delta) can be misplaced relative to the residual distribution. Two related failure modes:
- [Objective Causes Scale Compression](objective-causes-scale-compression.md) — An MAE-like objective is aligned with global MAE but learns conditional medians. For a heavy-tailed target, this compresses prediction magnitudes: large values are underpredicted and small values overpredicted. Forces are the…
- [Magnitude Weighting With Caps](magnitude-weighting-with-caps.md) — Large reference values are underrepresented in the loss relative to their importance for the target application. Mild magnitude weighting can improve large-value calibration without letting extreme outliers dominate. Forces are…
- [Metric Alignment And Reporting](metric-alignment-and-reporting.md) — A single global metric, such as global force MAE, hides important behavior across reference magnitude, chemistry, or data-quality categories. Optimizing only the global metric may select a model that is poorly calibrated for…

## Helper code

Shared re-derivation helpers used by the prediction-aware playbooks live in [`../scripts/error_diagnostics.py`](../scripts/error_diagnostics.py): `load_records`, `per_structure_errors`, `rank_outliers`, `min_distance_pbc`, `moment_error_table`.
