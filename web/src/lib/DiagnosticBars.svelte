<script lang="ts">
  import { BarPlot } from "matterviz/plot"
  import type { Snippet } from "svelte"

  // One selectable metric series. `key` is read from row.metrics[key] (or row[key]);
  // `label` is shown both as the toggle tick and the legend entry.
  type SeriesDef = { key: string; label: string }

  let {
    title,
    xLabel,
    rows,
    labelKey,
    seriesDefs,
    yLabel = "Error",
    unit,
    colors = ["#315140", "#b66b4d"],
    controls,
  }: {
    title: string
    xLabel?: string
    rows: Record<string, unknown>[]
    labelKey: string
    seriesDefs: SeriesDef[]
    yLabel?: string
    unit?: string
    colors?: string[]
    controls?: Snippet
  } = $props()

  // Lighter, thinner gridlines than matterviz's default (gray, width 1).
  const gridStyle = { stroke: "#c2ccc3", "stroke-width": 0.8, "stroke-dasharray": "3" }
  const labels = $derived(rows.map((row) => String(row[labelKey] ?? "")))
  // Tilt tick labels once there are enough bars that horizontal labels would overlap.
  const tickRotation = $derived(labels.length > 8 ? -45 : 0)
  const metrics = (row: Record<string, unknown>) => (row.metrics as Record<string, number> | undefined) ?? row

  // Per-metric visibility. Keyed by series key; absence means visible, so series that
  // appear later (e.g. bias when switching to a signed quantity) default to shown.
  let hidden = $state<Record<string, boolean>>({})
  // Color is assigned by position in seriesDefs so a series keeps its color regardless
  // of which others are toggled off.
  const colorFor = (key: string) => {
    const index = seriesDefs.findIndex((def) => def.key === key)
    return colors[index] ?? colors[index % Math.max(colors.length, 1)] ?? "#315140"
  }
  // Only offer metrics that the data actually carries, so a payload missing a metric
  // (e.g. an older export without RMSE) simply omits that tick rather than drawing
  // empty bars.
  const availableDefs = $derived(
    seriesDefs.filter((def) => rows.some((row) => Number.isFinite(Number(metrics(row)[def.key])))),
  )
  const showTicks = $derived(availableDefs.length > 1)
  const series = $derived(
    availableDefs
      .filter((def) => !hidden[def.key])
      .map((def) => ({
        id: def.key,
        label: def.label,
        x: labels,
        y: rows.map((row) => Number(metrics(row)[def.key] ?? 0)),
        metadata: rows,
        color: colorFor(def.key),
      })),
  )
</script>

<!-- Dropdown controls sit above the figure (like the parity plot); the metric ticks
     stay inside the panel's title bar. -->
{#if controls}
  <div class="plot-controls">{@render controls()}</div>
{/if}
<article class="bar-panel">
  {#if title || showTicks}
    <div class="bar-title">
      {#if title}<h3>{title}</h3>{/if}
      {#if showTicks}
        <div class="metric-toggles">
          {#each availableDefs as def}
            <label class="metric-tick">
              <input
                type="checkbox"
                checked={!hidden[def.key]}
                onchange={(event) => (hidden[def.key] = !event.currentTarget.checked)}
              />
              {def.label}
            </label>
          {/each}
        </div>
      {/if}
    </div>
  {/if}
  {#if !rows.length}
    <p class="muted">No breakdown data is available.</p>
  {:else if !series.length}
    <p class="muted">Select a metric to display.</p>
  {:else}
    <BarPlot
      {series}
      mode="grouped"
      display={{ x_grid: true, y_grid: true, x_zero_line: false, y_zero_line: true }}
      x_axis={{ label: xLabel ?? title, tick: { label: { rotation: tickRotation } }, grid_style: gridStyle }}
      y_axis={{ label: yLabel, unit, grid_style: gridStyle }}
      show_legend={series.length > 1}
      style="height: 360px"
    />
  {/if}
</article>

<style>
  .metric-toggles {
    display: flex;
    flex-wrap: wrap;
    gap: 0.7rem;
    align-items: center;
  }
  /* override the uppercase, full-flex .bar-title label styling for compact ticks */
  .metric-toggles .metric-tick {
    display: inline-flex;
    gap: 0.3rem;
    align-items: center;
    color: #52635b;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: none;
    cursor: pointer;
  }
  .metric-toggles input {
    margin: 0;
    cursor: pointer;
    accent-color: #315140;
  }
</style>
