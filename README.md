# Misfit

Visual diagnosis of model prediction errors.

Misfit scores a trained interatomic-potential model on a test set and helps pinpoint
where its errors come from through an interactive web interface and static reports.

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

### 1. Generate predictions

Run your model on a test set and save the reference and predicted energy, forces, and
optional stress in `predictions.json`.

### 2. Analyze

```shell
misfit analyze --pred error_analysis_results/predictions.json
```

### 3. Diagnose

Open the generated `analysis_payload.json` in the
[hosted interface](https://mjwen.github.io/misfit/) to explore errors interactively.

See the [workflow guide](docs/user/workflow.md) for the complete process.

## Documentation

See: https://mjwen.github.io/misfit/docs
