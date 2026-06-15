# Installation and development

Misfit is a mixed Python and web repository. The Python package (`src/misfit`) owns
analysis, static reporting, and the payload schema; the Svelte/MatterViz app (`web/`) is
the interactive dashboard. Model evaluation is performed separately, with a
CarNet-specific helper provided as an example. The Python and web parts communicate
through `analysis_payload.json` (schema version 2).

## Python package

We recommend working in a dedicated virtual environment (for example with
[conda](https://docs.conda.io)). Editable install with the test extras, then run the
tests:

```shell
git clone https://github.com/mjwen/misfit.git
cd misfit
pip install -e ".[test]"
pytest
```

## Web dashboard

Requires [Node.js](https://nodejs.org) 24 or newer (for MatterViz). All web tooling
lives under `web/`:

```shell
cd web
npm ci          # reproducible install from package-lock.json
                # (use `npm install` only when adding/upgrading a dependency)
npm run dev
```

Open <http://localhost:5173/> in your browser, then load an analysis file or click
**Open example analysis**. If port 5173 is unavailable, use the local URL printed by
Vite in the terminal.

Check the frontend and create a production build with:

```shell
npm run check
npm run build
```

The production build is written to `web/dist/`.

### Dashboard architecture

The dashboard is organized as a guided diagnosis rather than a gallery of report
figures:

- `Overview` ranks backend-generated findings and headline metrics.
- `Energy`, `Forces`, and `Stress` share the same parity, residual, breakdown, outlier,
  and inspector workflow.
- Global subset and species filters apply across the property tabs.
- Selecting a MatterViz point, density bin, bar, or outlier opens the linked inspector.

Schema-v2 payloads carry point-to-structure, atom, species, subset, and tensor-component
metadata for these linked interactions. Frontend code should consume the typed selectors
and adapters under `web/src/lib` rather than reading raw payload records directly; raw
structures are retained only for the inspector's structure viewer.

Python and YAML checks can be run with pre-commit; see [Code style](code_style.md) to
set up the git hook.

## Build the docs

The docs are built with [Jupyter Book 2.0](https://jupyterbook.org) (MyST):

```shell
pip install -e ".[doc]"
cd docs
jupyter-book start            # local docs server
# jupyter-book build --html   # or --pdf for static output
```

## Deployment

Pushes to `main` build `web/dist/` and publish it to GitHub Pages at
<https://mjwen.github.io/misfit/> via `.github/workflows/web.yml`.
The site is served from a `/misfit/` subpath, so `web/vite.config.ts` sets `base` to
`/misfit/` for production builds (and `/` during local development) — use
`import.meta.env.BASE_URL` for root-relative asset paths instead of hardcoding `/`.
