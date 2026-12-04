# Start From The Analysis Payload

This is the shared starting point for every prediction-aware playbook in this
folder (see the [README](README.md) index). `misfit analyze` already computes
most of what their Methods ask for. Read `analysis_payload.json` first and only
re-derive from the raw prediction dump
(`raw_data.records`, or the standalone `*_predictions.json`) when you need a
quantity the payload does not carry.

- **Per-target ranked outliers** — `energy.outliers`, `forces.outliers`,
  `stress.outliers` (each a list; force entries carry `structure`, `atom`,
  `symbol`, `ref_force_magnitude`, `force_error_magnitude`, `min_distance`).
  This answers "rank outliers by target" directly.
- **Findings** — `findings` is a pre-ranked list of `{severity, title, detail,
  tab, target}` flags (worst species, worst energy bin, force-magnitude
  shrinkage, stress coverage). Read it before writing your own scan.
- **Per-species force table** — inside `forces` (per-element MAE/RMSE); answers
  "which species is worst."
- **Geometry vs error** — `numerical_health.min_distance_buckets` (force MAE
  binned by min interatomic distance) and `numerical_health.nan_inf_predicted_forces`.
- **Reference magmom** — `reference_magmom.plots.ref` holds per-atom moment
  vectors when the dataset is magnetic. Note the payload does **not** flag
  out-of-distribution moments; see
  [Error Concentrates At Reference-Value Extremes](error-concentrates-at-reference-value-extremes.md).
- **Raw records** — `raw_data.records` is the full per-structure dump
  (`energy`, `forces`, `stress`, `magmom`, `pred_*`) for anything the summaries
  omit (per-structure energy MAE, moment-vs-error correlation, PBC distances).

The helper module `skills/scripts/error_diagnostics.py` wraps the common
re-derivations: `load_records`, `per_structure_errors`, `rank_outliers`,
`min_distance_pbc`, `moment_error_table`. Pass the structure’s coordinates, cell and per-axis periodic flags to `min_distance_pbc(coords, cell, pbc)`. To use the dashboard’s search radius, also pass `r_cut`.
