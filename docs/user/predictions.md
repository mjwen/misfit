# Predictions file format

`misfit analyze` reads a single `predictions.json` file: a copy of your test dataset
with the model's predictions added as extra `pred_*` columns. It carries no model
objects, so it is portable and the analysis step can be re-run freely without reloading
the model.

A ready-to-use 25-structure example lives at `examples/predictions.json`.

## Generating predictions

Use the evaluation workflow provided by your model or machine-learning framework. Keep
the original structures and reference values, add the corresponding `pred_*` values,
and write the combined records to `predictions.json`.

### CarNet example

For CarNet models, Misfit provides a
[`examples/get_predictions.py`](https://github.com/mjwen/misfit/blob/main/examples/get_predictions.py)
script that evaluates a checkpoint and writes the required predictions file:

```shell
python get_predictions.py \
  --checkpoint /path/to/checkpoint.ckpt \
  --test-json /path/to/test.json \
  --device cpu
```

The script evaluates all structures by default. Pass `--n-sample N` to evaluate a
random sample instead.

## Layout

The file is a tabular JSON written by pandas (`DataFrame.to_json`) — one entry per
structure across a shared set of columns. The simplest way to produce it is to build a
`pandas.DataFrame` of the records below and call `df.to_json(path)`.

Each structure with `N` atoms provides:

| Column | Shape | Required | Description |
| --- | --- | --- | --- |
| `coords` | `(N, 3)` | yes | Cartesian atomic coordinates (length units). |
| `atomic_number` | `(N,)` | yes | Atomic number of each atom. |
| `energy` | scalar | yes | Reference total energy (energy units). |
| `forces` | `(N, 3)` | yes | Reference forces (energy/length units). |
| `pred_energy` | scalar | yes | Predicted total energy. |
| `pred_forces` | `(N, 3)` | yes | Predicted forces. |
| `stress` | `(3, 3)` or `null` | optional | Reference stress (energy/length³); `null` excludes the structure from stress metrics. |
| `pred_stress` | `(3, 3)` or `null` | optional | Predicted stress; enables the stress tab when present. |
| `magmom` | `(N, 3)` | optional | Reference per-atom magnetic moments; shown in data-audit views but not scored. |
| `magnetic_forces` | `(N, 3)` | optional | Reference magnetic forces. |
| `pred_magnetic_forces` | `(N, 3)` | optional | Predicted magnetic forces; together with `magnetic_forces`, enables magnetic-force metrics. |
| `cell` | `(3, 3)` | optional | Lattice vectors; needed for periodic structures and the structure inspector. |
| `pbc` | `(3,)` | optional | Per-axis periodic-boundary flags. |
| `subset` | string | optional | Dataset split label (e.g. `bulk`, `surface`, `cluster`); enables the per-subset breakdown. |

Any other columns (for example `id`) are carried through untouched and ignored by the
metrics.

## Dataset notes

- Add a `subset` column, such as `bulk`, `surface`, `cluster`, or `molecule`, to include
  a per-subset accuracy breakdown.
- Stress metrics use only structures with a reference stress. Structures with
  `stress = null` are excluded from those metrics.
- Magnetic-force metrics require both `magnetic_forces` and
  `pred_magnetic_forces`. The `magmom` column is reference-only context and is not
  compared with a prediction.

## Units

Misfit does **not** convert units — values are used as-is. The reference and predicted
columns must share the same units, and labels for reports and plots are set with
`--energy-unit` / `--length-unit` (default `eV` / `Å`).

## Optional metadata sidecar

Alongside `predictions.json`, an optional `predictions_meta.json` sidecar (same stem,
`_meta.json` suffix) records checkpoint metadata. Two fields drive extra diagnostics:

- `r_cut` — neighbor cutoff (length units) used for the min-neighbor-distance diagnostic.
  Without it, pass `--r-cut` to `misfit analyze` or that diagnostic is skipped.
- `loss` — `{"type": ..., "delta": ...}`; the loss type and (for Huber) its transition
  point feed the saturation diagnostics.

```json
{
  "checkpoint": "checkpoint.ckpt",
  "r_cut": 6.0,
  "loss": { "type": "huber", "delta": 0.01 }
}
```

See `examples/predictions_meta.json` for a complete sidecar.
