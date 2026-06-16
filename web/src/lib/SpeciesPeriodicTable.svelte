<script lang="ts">
  import { PeriodicTable } from "matterviz/periodic-table"
  import type { ChemicalElement, ElementSymbol } from "matterviz/element"
  import type { Snippet } from "svelte"
  import ColorBarControls from "./ColorBarControls.svelte"
  import SelectControl from "./SelectControl.svelte"
  import { type ColorScale } from "./colorSchemes"

  // A selectable heatmap metric: `value` is the row key it reads. `diverging` marks a signed
  // metric (centered, symmetric range, diverging scheme); `log` requests a log scale by
  // default (counts span orders of magnitude); `unitless` drops the unit suffix.
  interface MetricOption {
    value: string
    label: string
    diverging?: boolean
    log?: boolean
    unitless?: boolean
    unit?: string // overrides the component-level `unit` (e.g. ‖M‖ metrics in µB)
    help?: string // one-line explanation shown in the Metric help tooltip
  }

  let {
    title = "Error by species",
    rows,
    unit,
    onselect,
    // Extra controls (e.g. a Quantity selector) rendered before the built-in Metric/Color
    // controls. Optional; tables without an upstream quantity choice omit it.
    controls,
    // Which metric toggles to expose. Defaults to the four error metrics; the Data audit
    // coverage table overrides this to show Atoms / Structures / Mean / Median.
    metricOptions = [
      { value: "mae", label: "MAE" },
      { value: "rmse", label: "RMSE" },
      { value: "mbe", label: "MBE", diverging: true },
      { value: "count", label: "Count", log: true, unitless: true },
    ],
  }: {
    title?: string
    rows: Record<string, unknown>[]
    unit?: string
    onselect: (row: Record<string, unknown>) => void
    controls?: Snippet
    metricOptions?: MetricOption[]
  } = $props()

  let metric = $state<string>("mae")
  const optionOf = (value: string) => metricOptions.find((option) => option.value === value) ?? metricOptions[0]
  const activeOption = $derived(optionOf(metric))
  // Default to the first offered metric and recover if the offered set changes to exclude the
  // current pick (e.g. switching between the error table and the coverage table).
  let metricInitialized = false
  $effect(() => {
    if (!metricInitialized) {
      metric = metricOptions[0].value
      metricInitialized = true
    } else if (!metricOptions.some((option) => option.value === metric)) {
      metric = metricOptions[0].value
    }
  })
  let scheme = $state("interpolateMagma")
  let scale = $state<ColorScale>("log")
  let active_element = $state<ChemicalElement | null>(null)

  // Apply sensible defaults when the metric changes: a diverging scheme for signed metrics
  // (sequential otherwise), and a log scale for metrics flagged `log` (whose values span
  // orders of magnitude). Manual picks within a metric are left in place.
  let lastMetric = "mae"
  $effect(() => {
    if (metric !== lastMetric) {
      if (activeOption.diverging) scheme = "interpolateRdBu"
      else if (optionOf(lastMetric).diverging) scheme = "interpolateMagma"
      scale = activeOption.log ? "log" : "linear"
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
  // A diverging metric is signed, so use a symmetric range centered on zero.
  const divergingMax = $derived(
    Math.max(0, ...rows.map((row) => Math.abs(Number(row[metric] ?? 0))).filter(Number.isFinite)),
  )
  const color_scale_range = $derived<[number | null, number | null]>(
    activeOption.diverging ? [-divergingMax, divergingMax] : [null, null],
  )
  const metricLabel = $derived(activeOption.label)
  const activeUnit = $derived(activeOption.unit ?? unit)
  const colorBarTitle = $derived(activeOption.unitless || !activeUnit ? metricLabel : `${metricLabel} (${activeUnit})`)
  const metricHelp = $derived(metricOptions.filter((option) => option.help))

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
  {@render controls?.()}
  <div class="field">
    <span class="field-label">
      Metric
      {#if metricHelp.length}
        <button type="button" class="help" aria-label="What each metric means" onclick={(event) => event.preventDefault()}>?<span class="help-tip">
          {#each metricHelp as option}<strong>{option.label}</strong> — {option.help}<br />{/each}
        </span></button>
      {/if}
    </span>
    <SelectControl id="species-metric" ariaLabel="Heatmap metric" bind:value={metric} options={metricOptions} />
  </div>
  <ColorBarControls bind:scheme bind:scale logDisabled={activeOption.diverging} idPrefix="species" />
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
              {#each metricOptions as option}
                <span>{option.label}: {format(row[option.value])}{(option.unit ?? unit) && !option.unitless ? ` ${option.unit ?? unit}` : ""}</span>
              {/each}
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
