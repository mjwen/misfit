<script lang="ts">
  import { BarPlot } from "matterviz/plot"
  import type { Snippet } from "svelte"

  let {
    title,
    xLabel,
    rows,
    labelKey,
    maeKey,
    biasKey,
    maeLabel = "MAE",
    biasLabel = "Signed bias",
    yLabel = "Error",
    unit,
    colors = ["#315140", "#b66b4d"],
    onselect,
    controls,
  }: {
    title: string
    xLabel?: string
    rows: Record<string, unknown>[]
    labelKey: string
    maeKey: string
    biasKey: string
    maeLabel?: string
    biasLabel?: string
    yLabel?: string
    unit?: string
    colors?: string[]
    onselect: (row: Record<string, unknown>) => void
    controls?: Snippet
  } = $props()

  // Lighter, thinner gridlines than matterviz's default (gray, width 1).
  const gridStyle = { stroke: "#c2ccc3", "stroke-width": 0.8, "stroke-dasharray": "3" }
  const labels = $derived(rows.map((row) => String(row[labelKey] ?? "")))
  // Tilt tick labels once there are enough bars that horizontal labels would overlap.
  const tickRotation = $derived(labels.length > 8 ? -45 : 0)
  const metrics = (row: Record<string, unknown>) => (row.metrics as Record<string, number> | undefined) ?? row
  const series = $derived(
    [
      {
      id: "mae",
      label: maeLabel,
      x: labels,
      y: rows.map((row) => Number(metrics(row)[maeKey] ?? 0)),
      metadata: rows,
      color: colors[0] ?? "#315140",
      },
      biasKey
        ? {
            id: "bias",
            label: biasLabel,
            x: labels,
            y: rows.map((row) => Number(metrics(row)[biasKey] ?? 0)),
            metadata: rows,
            color: colors[1] ?? "#b66b4d",
          }
        : null,
    ].filter((entry) => entry !== null),
  )
</script>

<article class="bar-panel">
  {#if controls}
    <div class="bar-title">{#if title}<h3>{title}</h3>{/if}<div class="controls">{@render controls()}</div></div>
  {:else if title}
    <h3>{title}</h3>
  {/if}
  {#if rows.length}
    <BarPlot
      {series}
      mode="grouped"
      x_axis={{ label: xLabel ?? title, tick: { label: { rotation: tickRotation } }, grid_style: gridStyle }}
      y_axis={{ label: yLabel, unit, grid_style: gridStyle }}
      on_bar_click={(event) => onselect(event.metadata as Record<string, unknown>)}
      show_legend={series.length > 1}
      style="height: 360px"
    />
  {:else}
    <p class="muted">No breakdown data is available.</p>
  {/if}
</article>
