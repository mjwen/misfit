<script lang="ts">
  import { BinnedScatterPlot } from "matterviz/plot"

  import type { AnalysisPayload, EnergyPlots, Metric } from "./lib/payload"
  import { createDemoPayload, readPayload } from "./lib/payload"

  let payload: AnalysisPayload | null = null
  let error = ""
  let loadedFile = ""
  let loading = false
  let dragging = false
  let energyPlots: EnergyPlots | null = null
  let energyRange: [number, number] = [0, 1]
  let renderMode: "density" | "points" = "density"
  let energySeries: {
    id: string
    label: string
    metadata: { structure: number }[]
    point_ids: number[]
    x: number[]
    y: number[]
  }[] = []

  async function handleFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return

    await loadFile(file)
    input.value = ""
  }

  async function handleDrop(event: DragEvent) {
    event.preventDefault()
    dragging = false
    const file = event.dataTransfer?.files[0]
    if (file) await loadFile(file)
  }

  async function loadFile(file: File) {
    loading = true
    error = ""
    try {
      const nextPayload = await readPayload(file)
      prepareEnergyPlot(nextPayload)
      payload = nextPayload
      loadedFile = file.name
    } catch (caught) {
      payload = null
      energyPlots = null
      energySeries = []
      loadedFile = ""
      error = caught instanceof Error ? caught.message : "Could not read the payload."
    } finally {
      loading = false
    }
  }

  function loadDemo() {
    payload = createDemoPayload()
    prepareEnergyPlot(payload)
    loadedFile = "Demo payload"
    error = ""
  }

  function prepareEnergyPlot(analysis: AnalysisPayload) {
    const plots = analysis.energy?.plots
    if (!plots || plots.ref_per_atom.length !== plots.pred_per_atom.length) {
      energyPlots = null
      energySeries = []

      return
    }
    if (plots.ref_per_atom.length === 0) {
      throw new Error("Energy plot data is empty.")
    }

    let min = Number.POSITIVE_INFINITY
    let max = Number.NEGATIVE_INFINITY
    for (let index = 0; index < plots.ref_per_atom.length; index += 1) {
      const reference = plots.ref_per_atom[index]
      const prediction = plots.pred_per_atom[index]
      if (!Number.isFinite(reference) || !Number.isFinite(prediction)) {
        throw new Error(`Energy plot data contains a non-finite value at structure ${index}.`)
      }
      min = Math.min(min, reference, prediction)
      max = Math.max(max, reference, prediction)
    }

    energyPlots = plots
    const padding = Math.max((max - min) * 0.04, Math.abs(max) * 0.005, 1e-6)
    energyRange = [min - padding, max + padding]
    energySeries = [
      {
        id: "energy-parity",
        label: "Structures",
        x: plots.ref_per_atom,
        y: plots.pred_per_atom,
        point_ids: plots.ref_per_atom.map((_, index) => index),
        metadata: plots.ref_per_atom.map((_, structure) => ({ structure })),
      },
    ]
  }

  function metricValue(metrics: Metric[] | undefined, name: string) {
    const value = metrics?.find((metric) => metric.name === name)?.value

    return typeof value === "number" ? value.toPrecision(4) : "Not available"
  }
</script>

<svelte:head>
  <title>Misfit dashboard</title>
</svelte:head>

<header>
  <a class="brand" href="/">misfit</a>
  <span>Model Error Diagnostics</span>
</header>

<main>
  <section class="hero">
    <div>
      <p class="eyebrow">Interactive analysis</p>
      <h1>Find where the model does not fit.</h1>
      <p class="intro">
        Load an <code>analysis_payload.json</code> produced by the Misfit Python
        package. This shell establishes the data boundary for the MatterViz dashboard.
      </p>
    </div>

    <div
      class:dragging
      class="hero-actions"
      aria-label="Analysis payload file drop zone"
      ondragenter={() => (dragging = true)}
      ondragleave={() => (dragging = false)}
      ondragover={(event) => event.preventDefault()}
      ondrop={handleDrop}
      role="group"
    >
      <label class="upload">
        <span>{loading ? "Loading payload…" : "Open analysis payload"}</span>
        <input accept=".json,application/json" onchange={handleFile} type="file" />
      </label>
      <button class="demo-button" onclick={loadDemo}>View demo plot</button>
      <small>or drop <code>analysis_payload.json</code> here</small>
    </div>
  </section>

  {#if error}
    <p class="error">{error}</p>
  {/if}

  {#if payload}
    <p class="loaded-file">Loaded: {loadedFile}</p>
    <section class="summary" aria-label="Analysis summary">
      <article>
        <span>Structures</span>
        <strong>{payload.provenance.structures_analyzed ?? "Not available"}</strong>
      </article>
      <article>
        <span>Atoms</span>
        <strong>{payload.provenance.atoms_analyzed ?? "Not available"}</strong>
      </article>
      <article>
        <span>Energy MAE</span>
        <strong>{metricValue(payload.energy?.metrics, "MAE/atom")}</strong>
      </article>
      <article>
        <span>Force MAE</span>
        <strong>{metricValue(payload.forces?.metrics, "per-component MAE")}</strong>
      </article>
    </section>

    {#if energyPlots}
      <section class="plot-card">
        <div class="plot-heading">
          <div>
            <p class="eyebrow">Energy parity</p>
            <h2>Predicted vs. reference energy</h2>
          </div>
          <div class="plot-controls">
            <p>
              Each point is one structure. Dense regions are binned automatically;
              click a bin to zoom in.
            </p>
            <label>
              Render mode
              <select bind:value={renderMode}>
                <option value="density">Density bins</option>
                <option value="points">Points</option>
              </select>
            </label>
          </div>
        </div>

        <div class="energy-plot">
          <BinnedScatterPlot
            series={energySeries}
            x_axis={{
              label: "Reference energy per atom",
              unit: payload.units?.energy_per_atom,
              range: energyRange,
            }}
            y_axis={{
              label: "Predicted energy per atom",
              unit: payload.units?.energy_per_atom,
              range: energyRange,
            }}
            density={{
              bin_px: 9,
              color_scale: { type: "log", scheme: "interpolateMagma" },
              auto_point_mode: false,
              bin_click: "zoom",
            }}
            overlays={{
              ref_lines: [
                {
                  x1: energyRange[0],
                  y1: energyRange[0],
                  x2: energyRange[1],
                  y2: energyRange[1],
                  color: "#315140",
                  dash: "6 5",
                  width: 1.5,
                },
              ],
            }}
            bind:render_mode={renderMode}
            fullscreen_toggle={true}
            class="matterviz-energy-plot"
            style="height: 640px"
          />
        </div>
      </section>
    {:else}
      <section class="workspace">
        <div>
          <p class="eyebrow">MatterViz workspace</p>
          <h2>Energy plot data unavailable</h2>
          <p>
            This payload does not contain matching reference and predicted per-atom
            energy arrays.
          </p>
        </div>
        <pre>{JSON.stringify(payload.provenance, null, 2)}</pre>
      </section>
    {/if}
  {:else}
    <section class="empty">
      <p class="eyebrow">Three-stage workflow</p>
      <ol>
        <li><code>misfit-predict</code> evaluates the model.</li>
        <li><code>misfit-analyze</code> creates the payload.</li>
        <li>The web dashboard explores the result.</li>
      </ol>
    </section>
  {/if}
</main>

<footer>
  <span>
    Developed by
    <a href="https://github.com/wengroup" rel="noreferrer" target="_blank">WenGroup</a>
  </span>
</footer>
