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

## Check and build

```shell
npm run check
npm run build
```

The production build is written to `web/dist/`.
