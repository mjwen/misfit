# Error analysis workflow

Misfit separates model evaluation from error analysis and rendering. This lets you run
the model once and revisit the resulting analysis without loading the model again.

## What the analysis provides

- Headline energy, force, and stress MAE, RMSE, and MBE (mean bias error).
- Breakdowns by force magnitude, energy, structure size, chemical species, and dataset
  subset when available.
- Parity and residual plots for energy, force components, and stress.
- Scatter views for identifying outliers and density views for understanding the main
  data distribution.
- Tables listing the worst structures and atoms.
- NaN/Inf counts and an error-versus-neighbor-distance scan.

The analysis step writes a backend-neutral `analysis_payload.json`. The current
matplotlib renderer converts this payload into `report.md` and a `figures/` directory
of PDFs.

The web dashboard uses the same payload to guide interactive diagnosis. Its overview
ranks important findings, while the Energy, Forces, and Stress tabs link parity and
residual density plots to breakdown bars, outlier tables, and a structure inspector.

## Generate predictions

Prediction is model-specific and lives outside the analysis tooling: produce a
`predictions.json` with the dataset schema plus `pred_energy`/`pred_forces`
(optionally `pred_stress`) columns however your model is run. `misfit/get_predictions.py`
is a worked example for a `carnet` checkpoint and can be run directly:

```shell
python -m misfit.get_predictions \
  --checkpoint /path/to/checkpoint.ckpt \
  --test-json /path/to/test.json \
  --n-sample 2000 \
  --device cpu
```

A few thousand structures are generally sufficient for stable statistics.

## Build the analysis payload

Convert the saved predictions into a backend-neutral payload. This step runs quickly
and does not require loading the trained model:

```shell
misfit analyze --pred error_analysis_results/predictions.json
```

This writes `error_analysis_results/analysis_payload.json`.

Future renderers and dashboards should consume this payload instead of recomputing
metrics from `predictions.json`.

## Explore the interactive dashboard

Start the web application from the repository:

```shell
cd web
npm install
npm run dev
```

Open the displayed local URL and load `error_analysis_results/analysis_payload.json`.
Use the overview findings as a starting point, then apply subset or species filters.
Selecting a point, density bin, breakdown bar, or outlier opens a linked inspector.

The dashboard requires payload schema version 2.

## Render the matplotlib report

Render the payload as a Markdown report and PDF figures:

```shell
misfit plot --payload error_analysis_results/analysis_payload.json
```

Open `error_analysis_results/report.md` to inspect the results. The report defines the
metrics it presents, so it can be read and shared without referring back to the source
code.

## Common options

| Option | Step | Purpose |
| --- | --- | --- |
| `--n-sample` | Prediction | Number of structures to evaluate. |
| `--device` | Prediction | Model evaluation device, such as `cpu` or `cuda`. |
| `--skip-unsupported-species` | Prediction | Drop out-of-domain structures instead of stopping. |
| `--n-buckets` | Plot | Granularity of the matplotlib breakdown figures. |
| `--max-scatter` | Plot | Cap on points per scatter plot; default plots all points. |
| `--top-outliers` | Analysis | Number of worst cases to include. |
| `--energy-unit` / `--length-unit` | Analysis | Axis and label units; values are not converted. |

## Dataset notes

- Add a `subset` column to the dataset, such as bulk, surface, cluster, or molecule, to
  include a per-subset accuracy breakdown.
- Stress metrics use only structures that carry a reference stress. Structures with
  `stress = null` are excluded from those metrics.
