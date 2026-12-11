# Misfit

Visual audits of atomistic datasets and diagnosis of model prediction errors.

Misfit audits reference datasets, scores trained interatomic-potential models on test
sets, and helps pinpoint where prediction errors come from through an interactive web
dashboard.

Try the hosted interface at **<https://mjwen.github.io/misfit/>** using the bundled
example analysis, or load your own analysis results.

## Installation

```shell
git clone https://github.com/mjwen/misfit.git
cd misfit
pip install .
```

We recommend installing Misfit in a dedicated virtual environment, such as a conda
environment. See the [installation guide](docs/user/install.md) for additional options.

## Workflow

If you only want to inspect a dataset before model evaluation, skip straight to
`misfit analyze --pred reference_data.json` and open the result in the dashboard.

### 1. Generate predictions

Run your model on a test set and save the reference and predicted energy, forces, and
optional stress in `error_analysis_results/predictions.json`.

### 2. Analyze

```shell
misfit analyze --pred error_analysis_results/predictions.json
```

This command writes the analysis results to
`error_analysis_results/analysis_payload.json`.

### 3. Diagnose

Open the [hosted dashboard](https://mjwen.github.io/misfit/) and load
`analysis_payload.json` from step 2. The dashboard processes your file locally in
your browser without uploading it. No additional installation is required.

See the [error analysis workflow](docs/user/error-analysis.md) for the complete process
and [input data format](docs/user/input-format.md) for the JSON format.

No predictions yet? Use the [data audit workflow](docs/user/data-audit.md) to inspect a
reference-only dataset.

## Documentation

See: https://mjwen.github.io/misfit/docs
