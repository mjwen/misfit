# Example predictions

`predictions.json` is a small, 25-structure example dataset with model predictions added
as `pred_*` columns. It is small enough to read by hand and shows the exact column
layout `misfit analyze` expects (see the
[predictions format](../docs/user/predictions.md) guide).

`predictions_meta.json` is the optional sidecar that records the neighbor cutoff
(`r_cut`) and training loss, enabling the min-neighbor-distance and saturation
diagnostics.

`get_predictions.py` is an optional CarNet-specific example for evaluating a checkpoint
and creating these files. Prediction is model-specific; users of other models should
produce the same file format with their own evaluation workflow.

`get_predictions_magnetic.py` uses the same checkpoint-aware exporter for models with
per-atom magnetic moments. When the input data contains reference magnetic forces, it
also writes `pred_magnetic_forces` for magnetic-force error analysis.

For collinear checkpoints, use `--magnetic-forces-format scalar` for flat force labels
or `x`, `y`, or `z` for the labeled component of a vector. Supply the option when the
evaluation layout differs from the checkpoint or the checkpoint omits the layout.

## Run the workflow on it

From the repository root:

```shell
# Build the analysis payload (writes error_analysis_results/analysis_payload.json)
misfit analyze --pred examples/predictions.json
```

Open `error_analysis_results/analysis_payload.json` in the dashboard:
<https://mjwen.github.io/misfit/>.

The full 500-structure demo is available directly in the dashboard via the
**Open example analysis** button.
