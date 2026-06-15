# Command-line interface

Misfit provides two command-line subcommands:

| Command | Purpose |
| --- | --- |
| `misfit analyze` | Build an analysis payload from a predictions file. |
| `misfit plot` | Render a static Matplotlib report from an analysis payload. |

Prediction is model-specific and is not provided as a Misfit command.

## Analyze

```shell
misfit analyze --pred predictions.json
```

Common options:

| Option | Purpose |
| --- | --- |
| `--pred` | Predictions file to analyze. |
| `--out-dir` | Directory for `analysis_payload.json`. |
| `--r-cut` | Neighbor cutoff for the minimum-distance diagnostic. |
| `--top-outliers` | Number of largest-error records to include. |
| `--energy-unit` / `--length-unit` | Unit labels for reports and plots; values are not converted. |

Run the following command for every available option and its description:

```shell
misfit analyze --help
```

## Plot

```shell
misfit plot --payload error_analysis_results/analysis_payload.json
```

Common options:

| Option | Purpose |
| --- | --- |
| `--payload` | Analysis payload to render. |
| `--out-dir` | Directory for `report.md` and generated figures. |
| `--n-buckets` | Number of quantile buckets in breakdown figures. |
| `--max-scatter` | Maximum scatter points; the default plots all points. |

Run the following command for every available option and its description:

```shell
misfit plot --help
```
