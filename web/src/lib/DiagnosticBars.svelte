<script lang="ts">
  import { BarPlot } from "matterviz/plot"

  let {
    title,
    rows,
    labelKey,
    maeKey,
    biasKey,
    maeLabel = "MAE",
    biasLabel = "Signed bias",
    yLabel = "Error",
    unit,
    onselect,
  }: {
    title: string
    rows: Record<string, unknown>[]
    labelKey: string
    maeKey: string
    biasKey: string
    maeLabel?: string
    biasLabel?: string
    yLabel?: string
    unit?: string
    onselect: (row: Record<string, unknown>) => void
  } = $props()

  const labels = $derived(rows.map((row) => String(row[labelKey] ?? "")))
  const metrics = (row: Record<string, unknown>) => (row.metrics as Record<string, number> | undefined) ?? row
  const series = $derived(
    [
      {
      id: "mae",
      label: maeLabel,
      x: labels,
      y: rows.map((row) => Number(metrics(row)[maeKey] ?? 0)),
      metadata: rows,
      color: "#315140",
      },
      biasKey
        ? {
            id: "bias",
            label: biasLabel,
            x: labels,
            y: rows.map((row) => Number(metrics(row)[biasKey] ?? 0)),
            metadata: rows,
            color: "#b66b4d",
          }
        : null,
    ].filter((entry) => entry !== null),
  )
</script>

<article class="bar-panel">
  <h3>{title}</h3>
  {#if rows.length}
    <BarPlot
      {series}
      mode="grouped"
      x_axis={{ label: title }}
      y_axis={{ label: yLabel, unit }}
      on_bar_click={(event) => onselect(event.metadata as Record<string, unknown>)}
      show_legend={true}
      style="height: 360px"
    />
  {:else}
    <p class="muted">No breakdown data is available.</p>
  {/if}
</article>
