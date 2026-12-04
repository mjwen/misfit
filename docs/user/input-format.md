# Input data format

`misfit analyze` reads a JSON table, usually written with
`pandas.DataFrame.to_json`. Each row is one structure. Prediction fields are optional:
omit them for Data audit, include them for prediction-error analysis.

## Supported fields

For a structure with `N` atoms:

| Field | Shape | Required | Description |
| --- | --- | --- | --- |
| `coords` | `(N, 3)` | yes | Cartesian atomic coordinates. |
| `atomic_number` | `(N,)` | yes | Atomic number of each atom. |
| `energy` | scalar | yes | Reference total energy. |
| `forces` | `(N, 3)` | yes | Reference forces. |
| `pred_energy` | scalar | optional | Predicted total energy; enables energy error analysis. |
| `pred_forces` | `(N, 3)` | optional | Predicted forces; enables force error analysis. |
| `stress` | `(3, 3)` or `null` | optional | Reference stress; `null` excludes that structure from stress analysis. |
| `pred_stress` | `(3, 3)` or `null` | optional | Predicted stress; enables stress error analysis when `stress` is present. |
| `magmom` | `(N,)` or `(N, 1)` signed collinear moments, or `(N, 3)` vectors | optional | Reference magnetic moments; shown only in Data audit. |
| `magnetic_forces` | `(N, 3)`, `(N, 1)`, or `(N,)` | optional | Vector or signed collinear magnetic forces. |
| `pred_magnetic_forces` | Same as `magnetic_forces` | optional | Predicted magnetic forces; enables magnetic-force error analysis. |
| `cell` | `(3, 3)` | optional | Lattice vectors for periodic structures and the inspector. |
| `pbc` | `(3,)` | optional | Per-axis periodic-boundary flags. |
| `subset` | string | optional | Dataset split or group label. |

Any extra fields, such as `id`, are kept in the analysis file for display and later
inspection.

## Units and metadata

Misfit does not convert units. Reference and predicted values must use the same units.
Use `--energy-unit` and `--length-unit` to set display labels.

An optional sidecar named like `<input_stem>_meta.json` can provide:

```json
{
  "checkpoint": "checkpoint.ckpt",
  "r_cut": 6.0,
  "loss": { "type": "huber", "delta": 0.01 }
}
```

`r_cut` enables nearest-neighbor distance checks. `loss` enables Huber-loss checks when
model predictions are present.
