<script lang="ts">
  import type { AnalysisPayload, MetricSummary } from "./lib/payload"
  import { readPayload } from "./lib/payload"

  let payload: AnalysisPayload | null = null
  let error = ""

  async function handleFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return

    try {
      payload = await readPayload(file)
      error = ""
    } catch (caught) {
      payload = null
      error = caught instanceof Error ? caught.message : "Could not read the payload."
    }
  }

  function formatMetric(metrics: MetricSummary | undefined, key: keyof MetricSummary) {
    const value = metrics?.[key]

    return typeof value === "number" ? value.toPrecision(4) : "Not available"
  }
</script>

<svelte:head>
  <title>Misfit dashboard</title>
</svelte:head>

<header>
  <a class="brand" href="/">misfit</a>
  <span>Model-error diagnostics</span>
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

    <label class="upload">
      <span>Open analysis payload</span>
      <input accept=".json,application/json" onchange={handleFile} type="file" />
    </label>
  </section>

  {#if error}
    <p class="error">{error}</p>
  {/if}

  {#if payload}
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
        <strong>{formatMetric(payload.energy?.metrics, "mae")}</strong>
      </article>
      <article>
        <span>Force MAE</span>
        <strong>{formatMetric(payload.forces?.metrics, "mae")}</strong>
      </article>
    </section>

    <section class="workspace">
      <div>
        <p class="eyebrow">MatterViz workspace</p>
        <h2>Visualization components come next</h2>
        <p>
          The payload is loaded and validated. This area is ready for parity plots,
          periodic-table summaries, outlier tables, and selected structures.
        </p>
      </div>
      <pre>{JSON.stringify(payload.provenance, null, 2)}</pre>
    </section>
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
