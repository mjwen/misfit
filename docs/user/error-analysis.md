# Error analysis workflow

Misfit turns a model's test-set errors into an actionable diagnosis in three steps:
**generate predictions**, **analyze** them into a portable analysis file, then
**diagnose** the results in the interactive dashboard. Model evaluation is separated
from analysis and viewing, so you run the expensive model once and revisit the results
without reloading it.

If you do not have model predictions yet, use the
[data audit workflow](data-audit.md) to inspect the reference dataset first.

The workflow surfaces:

- Headline error numbers for energy, forces, and stress.
- Error trends by force size, energy, structure size, chemical species, and dataset
  group.
- Visual comparisons between reference and predicted values, with the worst structures
  and atoms listed and linked to a structure inspector.
- Checks for invalid model outputs and large errors near close atomic contacts.

## Step 1 — Generate predictions

Prediction is model-specific and lives outside the analysis tooling: run your model over
a test set and save a `predictions.json` with the reference data and model outputs
together.

Use the evaluation workflow provided by your model or machine-learning framework:

1. Select a representative test-set sample. A few thousand structures are generally
   sufficient for stable statistics.
2. Evaluate the model without changing the reference structures or values.
3. Add the predicted total energy, per-atom forces, and optional stress to each
   structure as `pred_energy`, `pred_forces`, and `pred_stress`.
4. Save the structures and predictions together as `predictions.json`.

Keep prediction and reference values in consistent units, and preserve useful metadata
such as structure IDs and dataset subsets. See [Input data format](input-format.md) for
the exact fields and `examples/predictions.json` for a small ready-to-run file.

If you use CarNet, Misfit provides a
[`examples/get_predictions.py`](https://github.com/mjwen/misfit/blob/main/examples/get_predictions.py)
script that evaluates a CarNet checkpoint and writes the required file.

## Step 2 — Analyze

Convert the saved predictions into a portable `analysis_payload.json`. This step runs
quickly and does not require loading the trained model:

```shell
misfit analyze --pred error_analysis_results/predictions.json
```

This writes `error_analysis_results/analysis_payload.json`, the analysis file used by
the dashboard.

## Step 3 — Diagnose

The hosted dashboard is the quickest way to explore the analysis — no install required:

**<https://mjwen.github.io/misfit/>**

Open it and load your `error_analysis_results/analysis_payload.json`; everything runs in
the browser and nothing is uploaded. To look around without your own data first, click
**Open example analysis** to load the bundled demo.

Start from the overview, apply subset or species filters, and click any highlighted
structure or atom to inspect it.
To run the dashboard locally instead (for development), see the
[developer guide](../dev/install.md).

See the [command-line guide](cli.md) for command options and help guidance.
