# Error analysis workflow

Misfit turns a model's test-set errors into an actionable diagnosis in three steps:
**generate predictions**, **analyze** them into a portable payload, then **diagnose** the
results in the interactive dashboard. Model evaluation is separated from analysis and
viewing, so you run the expensive model once and revisit the results without reloading
it.

The workflow surfaces:

- Headline energy, force, and stress MAE, RMSE, and MBE (mean bias error).
- Breakdowns by force magnitude, energy, structure size, chemical species, and dataset
  subset.
- Parity, residual, density, and outlier views, with the worst structures and atoms
  listed and linked to a structure inspector.
- Numerical-health checks (NaN/Inf counts and an error-versus-neighbor-distance scan).

## Step 1 — Generate predictions

Prediction is model-specific and lives outside the analysis tooling: run your model over
a test set and save a `predictions.json` — your dataset plus `pred_energy` /
`pred_forces` (optionally `pred_stress`) columns.

Use the evaluation workflow provided by your model or machine-learning framework:

1. Select a representative test-set sample. A few thousand structures are generally
   sufficient for stable statistics.
2. Evaluate the model without changing the reference structures or values.
3. Add the predicted total energy, per-atom forces, and optional stress to each
   structure as `pred_energy`, `pred_forces`, and `pred_stress`.
4. Save the structures and predictions together as `predictions.json`.

Keep prediction and reference values in consistent units, and preserve useful metadata
such as structure IDs and dataset subsets. See the [predictions format](predictions.md)
for the exact columns and `examples/predictions.json` for a small ready-to-run file.

If you use CarNet, Misfit provides a
`examples/get_predictions.py` script that evaluates a CarNet checkpoint and
writes the required file.

## Step 2 — Analyze

Convert the saved predictions into a backend-neutral `analysis_payload.json`. This step
runs quickly and does not require loading the trained model:

```shell
misfit analyze --pred error_analysis_results/predictions.json
```

This writes `error_analysis_results/analysis_payload.json` — the single file every
viewer consumes.

## Step 3 — Diagnose

The hosted dashboard is the quickest way to explore a payload — no install required:

**<https://mjwen.github.io/misfit/>**

Open it and load your `error_analysis_results/analysis_payload.json`; everything runs in
the browser and nothing is uploaded. To look around without your own data first, click
**Open example analysis** to load the bundled demo.

Start from the ranked overview findings, apply subset or species filters, and click any
point, density bin, breakdown bar, or outlier to open the linked structure inspector.
The dashboard requires payload schema version 2. To run it locally instead (for
development), see the [developer guide](../dev/install.md).

Prefer a static, shareable report? `misfit plot --payload error_analysis_results/analysis_payload.json`
renders a Markdown `report.md` plus PDF figures from the same payload.

## Common options

| Option | Step | Purpose |
| --- | --- | --- |
| `--top-outliers` | Analyze | Number of worst cases to include. |
| `--energy-unit` / `--length-unit` | Analyze | Axis and label units; values are not converted. |
