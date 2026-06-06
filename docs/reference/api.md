# API reference

Misfit currently exposes three command-line entry points:

| Command | Python entry point | Purpose |
| --- | --- | --- |
| `misfit-predict` | `misfit.get_predictions:main` | Generate model predictions. |
| `misfit-analyze` | `misfit.analyze_errors:main` | Build an analysis payload. |
| `misfit-plot` | `misfit.plot_matplotlib:main` | Render the matplotlib report. |

The primary reusable Python function is
`misfit.analyze_errors.build_payload(args)`, which builds the backend-neutral analysis
payload consumed by renderers.

> [!WARNING]
> The `autosummary` directive is not currently supported in Jupyter Book 2.0
> (MyST-MD). API documentation is maintained manually for now.
