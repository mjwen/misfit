# Data audit workflow

Use Misfit before model evaluation when you want to inspect the input dataset itself:
coverage, structure sizes, species, reference-value distributions, magnetic moments,
stress availability, and optional neighbor-distance checks. This workflow does not need
model predictions and does not produce model-error summaries.

## Step 1 — Prepare reference data

Write a JSON file with one row per structure. Include the reference fields (`coords`,
`atomic_number`, `energy`, `forces`) and any useful context such as `stress`, `magmom`,
`cell`, `pbc`, `subset`, or `id`. See [Input data format](input-format.md) for every
supported field.

Leave out `pred_energy`, `pred_forces`, and `pred_stress` when you only want a data
audit.

```python
import pandas as pd

records = [
    {
        "id": "structure-1",
        "coords": [[0.0, 0.0, 0.0], [2.3, 0.0, 0.0]],
        "atomic_number": [14, 14],
        "energy": -2.0,
        "forces": [[0.1, 0.0, 0.0], [-0.1, 0.0, 0.0]],
        "subset": "bulk",
    },
]

pd.DataFrame(records).to_json("reference_data.json")
```

## Step 2 — Build the analysis file

Run the same analysis command. Misfit detects that model predictions are absent and
builds a reference-only analysis file:

```shell
misfit analyze --pred reference_data.json --out-dir data_audit_results
```

The output `data_audit_results/analysis_payload.json` contains the dataset summary,
species labels, structure and atom counts, and reference values needed by the
dashboard. Model-error views are marked unavailable.

If you want the nearest-neighbor distance check in Data audit, provide a cutoff:

```shell
misfit analyze --pred reference_data.json --out-dir data_audit_results --r-cut 6.0
```

## Step 3 — Inspect Data audit

Open the analysis file in the hosted dashboard:

**<https://mjwen.github.io/misfit/>**

For reference-only analysis files, the dashboard focuses on **Data audit**. Use it to
inspect:

- available reference quantities and their coverage;
- species and subset distributions;
- structure size and reference-energy ranges;
- force, stress, and magnetic-moment distributions when present;
- nearest-neighbor distance distributions when `--r-cut` is supplied.

When you later add model predictions and rerun `misfit analyze`, the same dashboard can
also show model-error views without changing the reference-data audit path.
