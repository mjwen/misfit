<script lang="ts">
  import { BarPlot } from "matterviz/plot"
  import type { BarHandlerProps } from "matterviz/plot"
  import type { Snippet } from "svelte"
  import PlotResetButton from "./PlotResetButton.svelte"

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
    height,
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
    height?: number
  } = $props()

  // Lighter, thinner gridlines than matterviz's default (gray, width 1).
  const gridStyle = { stroke: "#c2ccc3", "stroke-width": 0.8, "stroke-dasharray": "3" }
  const labels = $derived(rows.map((row) => String(row[labelKey] ?? "")))
  // Rotate the category (x) tick labels only when horizontal ones would collide, then
  // grow the plot's bottom padding/height so rotated labels aren't clipped. We measure
  // pixel widths rather than counting bars so wide labels (e.g. element pairs) rotate
  // sooner than short ones.
  let plotWidth = $state(0)
  let measurementContext: CanvasRenderingContext2D | null = null
  const labelWidths = $derived(labels.map(measureLabelWidth))
  // Horizontal px available per category, reserving ~100px for the y-axis and its label.
  const categorySpacing = $derived(labels.length ? Math.max(plotWidth - 100, 0) / labels.length : 0)
  // Rotate if any two adjacent labels' mean half-width (+12px gap) overflows their slot.
  const tickRotation = $derived(
    labelWidths.some((width, index) => {
      const nextWidth = labelWidths[index + 1]

      return nextWidth !== undefined && (width + nextWidth) / 2 + 12 > categorySpacing
    })
      ? -45
      : 0,
  )
  // Vertical footprint of a -45° label: width·sin45° ≈ width/√2, plus a small gap.
  const rotatedLabelDepth = $derived(
    tickRotation ? Math.max(...labelWidths, 0) / Math.sqrt(2) + 12 : 0,
  )
  // Room below the axis: rotated labels + tick gap and axis title (70), else matterviz's
  // ~60 default. Grow plotHeight in step so widening padding doesn't squash the bars.
  const bottomPadding = $derived(tickRotation ? Math.ceil(rotatedLabelDepth + 70) : 60)
  // Nudge the x-axis title down so it clears the rotated tick labels.
  const axisLabelShift = $derived(
    tickRotation ? Math.max(0, rotatedLabelDepth + 32 - (2 * bottomPadding) / 3) : 0,
  )
  const plotHeight = $derived(height ?? 360 + bottomPadding - 60)
  const metrics = (row: Record<string, unknown>) => (row.metrics as Record<string, number> | undefined) ?? row
  const axisLabel = (label: string | undefined, fallback: string) => label ?? fallback

  // Measure a tick label's rendered width. The font must match the SVG tick text, which
  // inherits the app's 16px Inter (matterviz sets no font-family on its plot text). The
  // length-based fallback covers SSR / missing canvas.
  function measureLabelWidth(label: string): number {
    if (typeof document === "undefined") return label.length * 8
    measurementContext ??= document.createElement("canvas").getContext("2d")
    if (!measurementContext) return label.length * 8
    measurementContext.font = "16px Inter, ui-sans-serif, system-ui, sans-serif"

    return measurementContext.measureText(label).width
  }

  // Per-metric visibility. Keyed by series key; absence means visible, so series that
  // appear later (e.g. bias when switching to a signed quantity) default to shown.
  let hidden = $state<Record<string, boolean>>({})
  let viewKey = $state(0)
  let viewModified = $state(false)
  let pointerStart: { x: number; y: number } | null = null
  // matterviz completes its box-zoom on a window-level mouseup (so a drag that ends outside
  // the plot still zooms) and only zooms when both deltas exceed 5px. Detect the release on
  // the window with the same threshold, so the reset button appears exactly when a drag
  // actually changed the view — element-scoped pointerup missed releases past the plot edge.
  function onWindowPointerUp(event: PointerEvent) {
    if (!pointerStart) return
    const dx = Math.abs(event.clientX - pointerStart.x)
    const dy = Math.abs(event.clientY - pointerStart.y)
    if (dx > 5 && dy > 5) viewModified = true
    pointerStart = null
  }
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

  function formatTooltipValue(value: number): string {
    if (!Number.isFinite(value)) return "—"
    const abs = Math.abs(value)
    if (abs >= 10_000 || (abs > 0 && abs < 0.0001)) return value.toExponential(4)

    return value.toPrecision(4)
  }

  function categoryValue(info: BarHandlerProps<Record<string, unknown>>): string {
    return info.category_label ?? formatTooltipValue(info.orient_x)
  }
</script>

<svelte:window onpointerup={onWindowPointerUp} />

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
    <div class="bar-plot" bind:clientWidth={plotWidth}>
      {#key viewKey}
        <BarPlot
          {series}
          mode="grouped"
          display={{ x_grid: true, y_grid: true, x_zero_line: false, y_zero_line: true }}
          padding={{ b: bottomPadding }}
          x_axis={{ label: xLabel ?? title, label_shift: { y: axisLabelShift }, tick: { label: { rotation: tickRotation } }, grid_style: gridStyle }}
            y_axis={{ label: yLabel, unit, format: ".4~g", grid_style: gridStyle }}
            show_legend={series.length > 1}
            controls_toggle_props={{ style: viewModified ? "right: 34px;" : "" }}
            style={`height: ${plotHeight}px`}
          onwheel={() => (viewModified = true)}
          onpointerdown={(event: PointerEvent) => (pointerStart = { x: event.clientX, y: event.clientY })}
          ondblclick={() => (viewModified = false)}
        >
          {#snippet tooltip(info)}
            {@const seriesLabel = series[info.series_idx]?.label}
            {#if series.length > 1 && seriesLabel}
              <div><strong>{seriesLabel}</strong></div>
            {/if}
            <div>
              {@html axisLabel(xLabel ?? title, "x")}: {categoryValue(info)}
            </div>
            <div>
              {@html axisLabel(yLabel, "y")}: {formatTooltipValue(info.orient_y)}
            </div>
          {/snippet}
          {#snippet header_controls()}
            {#if viewModified}
              <div class="reset-before-settings"><PlotResetButton onclick={() => { viewKey += 1; viewModified = false }} /></div>
            {/if}
          {/snippet}
        </BarPlot>
      {/key}
    </div>
  {/if}
</article>

<style>
  .bar-plot {
    min-width: 0;
  }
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
    font-weight: 400;
    text-transform: none;
    cursor: pointer;
  }
  .metric-toggles input {
    margin: 0;
    cursor: pointer;
    accent-color: #7f8b84;
  }
</style>
