# Prediction error input

Use this workflow when you already evaluated a model and want Misfit to diagnose its
errors. The input is your reference dataset plus model predictions in the same records.

See [Input data format](input-format.md) for every supported field and shape.

## Minimal example

```python
import pandas as pd

records = [
    {
        "id": "structure-1",
        "coords": [[0.0, 0.0, 0.0], [2.3, 0.0, 0.0]],
        "atomic_number": [14, 14],
        "energy": -2.0,
        "forces": [[0.1, 0.0, 0.0], [-0.1, 0.0, 0.0]],
        "pred_energy": -1.8,
        "pred_forces": [[0.12, 0.01, 0.0], [-0.08, -0.01, 0.0]],
        "subset": "bulk",
    },
]

pd.DataFrame(records).to_json("predictions.json")
```

Then build the analysis file:

```shell
misfit analyze --pred predictions.json --out-dir error_analysis_results
```

## Generating predictions

Prediction is model-specific. Run your model on the same structures that carry the
reference `energy` and `forces`, then add:

- `pred_energy` to compare total energies;
- `pred_forces` to compare per-atom forces;
- `pred_stress` when reference `stress` is available;
- `pred_magnetic_forces` when reference `magnetic_forces` is available.

For CarNet models, Misfit provides
[`examples/get_predictions.py`](https://github.com/mjwen/misfit/blob/main/examples/get_predictions.py):

```shell
python get_predictions.py \
  --checkpoint /path/to/checkpoint.ckpt \
  --test-json /path/to/test.json \
  --device cpu
```

A ready-to-run example input lives at `examples/predictions.json`.
