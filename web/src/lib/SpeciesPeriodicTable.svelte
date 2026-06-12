<script lang="ts">
  import { PeriodicTable } from "matterviz/periodic-table"
  import type { ChemicalElement, ElementSymbol } from "matterviz/element"
  import ColorBarControls from "./ColorBarControls.svelte"
  import SelectControl from "./SelectControl.svelte"
  import { type ColorScale } from "./colorSchemes"

  let {
    title = "Error by species",
    rows,
    unit,
    onselect,
  }: {
    title?: string
    rows: Record<string, unknown>[]
    unit?: string
    onselect: (row: Record<string, unknown>) => void
  } = $props()

  type Metric = "mae" | "rmse" | "mbe" | "count"
  let metric = $state<Metric>("mae")
  let scheme = $state("interpolateMagma")
  let scale = $state<ColorScale>("log")
  let active_element = $state<ChemicalElement | null>(null)

  // Apply sensible defaults when the metric type changes: a diverging scheme for
  // signed MBE (sequential otherwise), and a log scale for count (whose values span
  // orders of magnitude). Manual picks within a metric are left in place.
  let lastMetric: Metric = "mae"
  $effect(() => {
    if (metric !== lastMetric) {
      if (metric === "mbe") scheme = "interpolateRdBu"
      else if (lastMetric === "mbe") scheme = "interpolateMagma"
      if (metric === "count") scale = "log"
      lastMetric = metric
    }
  })

  const bySymbol = $derived(
    new Map(rows.map((row) => [String(row.symbol ?? ""), row])),
  )
  const heatmap_values = $derived.by(() => {
    const key = metric
    return Object.fromEntries(
      rows
        .map((row) => [String(row.symbol ?? ""), Number(row[key])] as const)
        .filter(([symbol, value]) => symbol && Number.isFinite(value)),
    ) as Partial<Record<ElementSymbol, number>>
  })
  // MBE is signed, so use a diverging scale centered on zero with a symmetric range.
  const mbeMax = $derived(
    Math.max(0, ...rows.map((row) => Math.abs(Number(row.mbe ?? 0))).filter(Number.isFinite)),
  )
  const color_scale_range = $derived<[number | null, number | null]>(
    metric === "mbe" ? [-mbeMax, mbeMax] : [null, null],
  )
  const metricLabel = $derived({ mae: "MAE", rmse: "RMSE", mbe: "MBE", count: "Count" }[metric])
  // Count is dimensionless; MAE and MBE carry the force unit.
  const colorBarTitle = $derived(metric === "count" || !unit ? metricLabel : `${metricLabel} (${unit})`)

  function format(value: unknown): string {
    const num = Number(value)
    if (!Number.isFinite(num)) return "—"
    return Math.abs(num) >= 1000 || (num !== 0 && Math.abs(num) < 0.001)
      ? num.toExponential(2)
      : num.toPrecision(3)
  }

  function handleClick() {
    if (!active_element) return
    const row = bySymbol.get(active_element.symbol)
    if (row) onselect(row)
  }
</script>

<!-- Dropdown controls sit above the figure, matching the parity and bar plots. -->
<div class="plot-controls">
  <label>
    Metric
    <SelectControl id="species-metric" bind:value={metric} options={[
      { value: "mae", label: "MAE" },
      { value: "rmse", label: "RMSE" },
      { value: "mbe", label: "MBE" },
      { value: "count", label: "Count" },
    ]} />
  </label>
  <ColorBarControls bind:scheme bind:scale logDisabled={metric === "mbe"} idPrefix="species" />
</div>
<article class="bar-panel">
  <h3>{title}</h3>
  {#if rows.length}
    <!-- The table tracks the hovered tile via active_element; capture clicks on the
         wrapper to inspect that element's records. -->
    <div
      class="ptable-wrap"
      onclick={handleClick}
      onkeydown={(event) => event.key === "Enter" && handleClick()}
      role="button"
      tabindex="0"
    >
      <PeriodicTable
        {heatmap_values}
        color_scale={scheme as `interpolate${string}`}
        {color_scale_range}
        log={scale === "log"}
        bind:active_element
        show_color_bar
        color_bar_props={{ title: colorBarTitle }}
        missing_color="#eef1ee"
      >
        {#snippet tooltip({ element })}
          {@const row = bySymbol.get(element.symbol)}
          <div class="ptable-tooltip">
            <strong>{element.name} ({element.symbol})</strong>
            {#if row}
              <span>MAE: {format(row.mae)}{unit ? ` ${unit}` : ""}</span>
              <span>RMSE: {format(row.rmse)}{unit ? ` ${unit}` : ""}</span>
              <span>MBE: {format(row.mbe)}{unit ? ` ${unit}` : ""}</span>
              <span>Count: {format(row.count)}</span>
            {:else}
              <span class="muted">Not in dataset</span>
            {/if}
          </div>
        {/snippet}
      </PeriodicTable>
    </div>
  {:else}
    <p class="muted">No per-species data is available.</p>
  {/if}
</article>

<style>
  /* extra breathing room separating the periodic table from the bar plot above it */
  .plot-controls {
    margin-top: 2rem;
  }
  .ptable-wrap {
    cursor: pointer;
  }
  .ptable-tooltip {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    padding: 0.15rem 0.1rem;
    font-size: 0.8rem;
    line-height: 1.35;
  }
</style>
