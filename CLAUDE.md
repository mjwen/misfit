# CLAUDE.md

This file guides agents working in this repository — both running error analyses with the
tool and editing its code.

## What this is

Misfit scores a trained interatomic-potential model on a test set and helps diagnose
where its prediction errors come from. The Python CLI (`misfit analyze`) turns a model's
`predictions.json` into a backend-neutral `analysis_payload.json`; two renderers consume
that payload — an interactive Svelte web dashboard (`web/`, hosted at
<https://mjwen.github.io/misfit/>) and a static matplotlib report (`misfit plot`).

## Docs map

- Dev setup (`pip install -e ".[test]"`) → [docs/dev/install.md](docs/dev/install.md);
  code style & tooling → [docs/dev/code_style.md](docs/dev/code_style.md)
- CLI reference → [docs/user/cli.md](docs/user/cli.md);
  end-to-end workflow → [docs/user/workflow.md](docs/user/workflow.md)
- `predictions.json` input schema → [docs/user/predictions.md](docs/user/predictions.md)
- Python API → [docs/reference/api.md](docs/reference/api.md)
- [examples/](examples/README.md) — runnable scripts and example data. In particular,
  `predictions.json` and `predictions_meta.json` are the quickest way to run the full
  workflow end-to-end, while `get_predictions.py` and
  `get_predictions_magnetic.py` show how CarNet predictions are generated.

## Skills

The [skills/](skills/) directory holds reusable, hypothesis-driven diagnostic playbooks
for interpreting model errors and deciding next actions. Use these notes when an
analysis raises a broader question than the dashboard can answer directly, such as
whether a failure is caused by data quality, target-distribution tails, loss settings,
or metric/reporting choices.

- [skills/reference_only/](skills/reference_only/) — checks and training-planning
  notes that can be run from reference structures, labels, metadata, and splits
  alone, before any model predictions exist.
- [skills/with_predictions/](skills/with_predictions/) — diagnostics and
  training-response notes that use model predictions, residuals, training metadata, or
  comparisons between trained models.

Keep skills general and dataset-agnostic; dataset-specific numbers can appear only as
illustrative examples when they clarify a reusable pattern.

## Agent quick path: run an analysis

Run commands from the repository root. This produces deterministic paths an agent can
refer to in its report:

```shell
misfit analyze \
  --pred examples/predictions.json \
  --out-dir error_analysis_results
misfit plot \
  --payload error_analysis_results/analysis_payload.json \
  --out-dir error_analysis_results/report
```

The first command writes `error_analysis_results/analysis_payload.json`. The second
writes `error_analysis_results/report/report.md` and its figures. Alternatively, load
the payload in <https://mjwen.github.io/misfit/>; analysis stays in the browser and is
not uploaded. Use `misfit analyze --help` and `misfit plot --help` for all options.

When reporting an analysis, cover these in order:

1. State the input file, structure count, subset coverage, and unit labels. Units are
   labels only, so flag any uncertainty that references and predictions use the same
   units.
2. Report numerical-health or data-audit warnings before accuracy metrics, including
   NaN/Inf values and unavailable optional properties.
3. Summarize headline energy, force, stress, and magnetic-force metrics that are
   actually available; do not treat an unavailable section as zero error.
4. Identify meaningful variation by subset, species, reference magnitude, structure
   size, and neighbor distance (when `r_cut` is available).
5. Call out the largest outliers and useful correlations, with structure/atom IDs so
   the cases can be inspected.
6. Separate observations from hypotheses. The payload diagnoses error patterns; it
   does not by itself establish their physical or training-data cause.

Report the precomputed payload values rather than recomputing metrics. The dashboard is
the primary diagnostic surface; the matplotlib report is a static, shareable subset.

## Development commands

```shell
pytest tests/ -q                                  # Python tests (run from repo root)
pytest tests/test_analyze_errors.py::test_name    # single test
ruff format <file> && ruff check --fix <file>     # lint/format (changed files only)
# in web/:  npm run dev | npm run build | npm run check | npm test
```

## What the analysis covers

**Quantities compared (reference vs. predicted):** energy (per atom), forces
(per-component and per-atom vector), stress, and optional magnetic forces. Magnetic
force analysis requires per-atom `(N, 3)` `magnetic_forces` and
`pred_magnetic_forces` columns. An optional `(N, 3)` `magmom` column is reference-only
data shown for auditing; it is not a predicted quantity and has no error metric. Units
(`--energy-unit`, `--length-unit`) are labels only; values are never converted.

**What the payload holds (emitted by `build_payload`):**
- `metrics` — aggregates per property: energy MAE/RMSE/bias per atom; force per-component
  MAE/RMSE, magnitude MBE/MAE, mean angular error, and (for Huber-trained models) the
  fraction of errors past the Huber delta (a saturation diagnostic).
- `outliers` — the top-N worst structures/atoms by error, with fields to locate them.
- per-species rows — force errors grouped by chemical element.
- `plots` — precomputed per-atom/per-structure records (reference values, errors, force
  magnitudes/angles, neighbor `min_distances` when `r_cut` is known) so renderers bin and
  scatter without recomputing.

**How users diagnose a model — the web dashboard** (primary tool), organized into tabs:
**Overview, Data audit, Energy, Forces, Stress, Magnetic forces**. Each property tab
offers:
- metric cards / tables;
- error-vs-quantity binned scatters and distribution histograms;
- quantile breakdown buckets (error vs. reference value, structure size, or neighbor
  distance);
- a per-element periodic-table view;
- correlation scatters between any two of the tab's quantities;
- sortable outlier tables;
- a 3D structure **Inspector** (matterviz) overlaying reference/predicted force vectors.

The matplotlib report (`misfit plot`) is a static, shareable subset of the same analysis.

## Architecture

**The payload is the single analysis boundary.** All analysis logic lives only in
`build_payload` (`src/misfit/analyze_errors.py`); both renderers consume the precomputed
`metrics` / `outliers` / `plots` arrays and **do not re-derive metrics** from the raw
records.

- `src/misfit/analyze_errors.py` — `build_payload(AnalyzeConfig)` produces the schema-v2
  JSON payload. Keep this module free of rendering/plotting deps (no matplotlib) and free
  of model-specific deps like `carnet` — e.g. neighbor distances are precomputed into
  `forces.plots.min_distances` here, not in a renderer. It reads an optional
  `<pred>_meta.json` sidecar for defaults (`r_cut` and `loss.type` / `loss.delta`);
  `--r-cut`, `--loss-type`, and `--delta` override the corresponding sidecar values.
- `src/misfit/plot_matplotlib.py` — `render_report(...)` produces `report.md` + figures.
  Rendering-only knobs (`--n-buckets`, `--max-scatter`) belong to `misfit plot`, never to
  the analysis step.
- `web/src/` — Svelte 5 dashboard. `lib/payload.ts` + `lib/adapters.ts` read the payload;
  per-tab breakdown buckets are computed client-side from precomputed arrays.

**Metric keys are a contract** between the Python payload and both renderers — e.g. energy
buckets use `mae_per_atom` / `rmse_per_atom` / `bias`, while stress `component_rows` use
`mae` / `rmse` / `bias`. Changing a key in `build_payload` means updating the consumers;
`web/tests/data-contracts.test.mjs` guards this contract.

## Verification by change type

- Analysis or payload change: run the focused Python tests, then `pytest tests/ -q`;
  if the schema or metric keys changed, also run `npm test` in `web/`.
- Matplotlib change: generate the example payload and static report, then inspect
  `report.md` and the affected figures.
- Dashboard change: run `npm run check`, `npm test`, and `npm run build` in `web/`, and
  exercise the affected interaction with the example payload.
- Input-schema or user-workflow change: update the relevant pages under `docs/user/`
  and the examples when applicable.

Keep generated `error_analysis_results/` artifacts out of source changes unless a task
explicitly asks to update an artifact.
