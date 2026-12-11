# Misfit documentation

Misfit helps audit atomistic datasets and diagnose where model predictions disagree with
reference data.

The core idea is simple: `misfit analyze` turns your data into one portable analysis
file. The hosted dashboard opens that file for interactive exploration.

## Choose a workflow

- **Audit data before fitting or evaluation:** start with the
  [Data audit workflow](user/data-audit.md). It checks the reference structures and
  target values before any model results are available.
- **Diagnose a trained model:** use the
  [Error analysis workflow](user/error-analysis.md). Add model predictions, build the
  analysis file, then inspect where the model performs well or fails.

## Key references

- [Input data format](user/input-format.md) lists the supported JSON fields and shapes.
- [Prediction error input](user/predictions.md) gives a compact model-prediction example.
- [Command-line interface](user/cli.md) summarizes `misfit analyze`.
- [Installation](user/install.md) covers local setup.

To try Misfit without installing anything, open the
[hosted dashboard](https://mjwen.github.io/misfit/) and select **Open example analysis**
to explore the bundled example. You can also load your own analysis file. The dashboard
processes it locally in your browser without uploading it.
