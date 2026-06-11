# API reference

Misfit exposes these command-line entry points:

| Command | Python entry point | Purpose |
| --- | --- | --- |
| `misfit analyze` | `misfit.cli:cli` | Build an analysis payload from a prediction dump. |
| `misfit plot` | `misfit.cli:cli` | Render the matplotlib report from a payload. |

Prediction is model-specific and is not shipped as a command;
`misfit.get_predictions` is a worked example for a `carnet` checkpoint.

The primary reusable Python function is
`misfit.analyze_errors.build_payload(config)`, which takes an
`misfit.analyze_errors.AnalyzeConfig` and builds the backend-neutral analysis payload
consumed by renderers.

> [!WARNING]
> The `autosummary` directive is not currently supported in Jupyter Book 2.0
> (MyST-MD). API documentation is maintained manually for now.
