# Command-line interface

Misfit provides one command-line workflow:

| Command | Purpose |
| --- | --- |
| `misfit analyze` | Build an analysis file from reference data or model predictions. |

Prediction is model-specific and is not provided as a Misfit command.

## Analyze

```shell
misfit analyze --pred error_analysis_results/predictions.json
```

By default, Misfit writes the analysis results to
`error_analysis_results/analysis_payload.json`. Use `--out-dir` to choose a different
output directory.

The `--pred` file may include model predictions for error analysis or only reference
data for Data audit. See [Input data format](input-format.md) for the supported fields.

```shell
misfit analyze --pred reference_data.json --out-dir data_audit_results
```

Common options:

| Option | Purpose |
| --- | --- |
| `--pred` | Input JSON file to analyze. Model predictions are optional. |
| `--out-dir` | Directory for `analysis_payload.json`. |
| `--r-cut` | Neighbor cutoff for the nearest-neighbor distance check. |
| `--top-outliers` | Number of largest-error structures or atoms to list. |
| `--energy-unit` / `--length-unit` | Unit labels for the dashboard; values are not converted. |

Run the following command for every available option and its description:

```shell
misfit analyze --help
```
