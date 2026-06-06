# Web development

Misfit is a mixed Python and web repository. The Python package owns model evaluation,
analysis, and the payload schema. The Svelte/MatterViz app under `web/` owns the
interactive user interface.

The two parts communicate through `analysis_payload.json` today. A Python HTTP API can
be added later for interactive queries that should not load the full dataset into the
browser.

## Run the frontend

Install Node.js 24 or newer, as required by MatterViz. Then install the frontend
dependencies:

```shell
cd web
npm install
```

Start the Vite development server:

```shell
npm run dev
```

Then open the displayed local URL and select an `analysis_payload.json` file.

## Dashboard architecture

The dashboard is organized as a guided diagnosis rather than a gallery of report
figures:

- `Overview` ranks backend-generated findings and headline metrics.
- `Energy`, `Forces`, and `Stress` use the same parity, residual, breakdown, outlier,
  and inspector workflow.
- Global subset and species filters apply across the property tabs.
- Selecting a MatterViz point, density bin, bar, or outlier opens the linked inspector.

Schema-v2 payloads carry point-to-structure, atom, species, subset, and tensor-component
metadata for these linked interactions. The frontend requires schema version 2.

Frontend components should consume typed selectors and adapters under `web/src/lib`
rather than reading raw payload records directly. Raw structures are retained only for
the inspector's MatterViz structure viewer.

## Check and build

```shell
npm run check
npm run build
```

The production build is written to `web/dist/`.
