# Misfit

Visual diagnosis of model prediction errors.

Misfit scores a trained model on a test set and helps pinpoint where its errors come
from. It provides:

- Energy, force, and stress error metrics.
- Breakdowns by species, magnitude, structure size, and dataset subset.
- Parity, residual, density, and outlier diagnostics.
- A backend-neutral analysis payload for the matplotlib report and web dashboard.

## Quick start

```shell
# Generate predictions.json with your own model (see misfit/get_predictions.py
# for a model-specific example), then:
misfit analyze --pred error_analysis_results/predictions.json
misfit plot --payload error_analysis_results/analysis_payload.json
```

See the [installation guide](docs/user/install.md) and
[error analysis workflow](docs/user/workflow.md) for detailed instructions and
options.

Developer documentation is available under [`docs/dev`](docs/dev).
