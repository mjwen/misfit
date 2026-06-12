<script lang="ts">
  import { BinnedScatterPlot } from "matterviz/plot"
  import type { PointMeta, PlotData } from "./adapters"
  import ColorBarControls from "./ColorBarControls.svelte"
  import { type ColorScale } from "./colorSchemes"
  import { minMax } from "./stats"
  import type { Snippet } from "svelte"

  let {
    data,
    plotKey,
    onselect,
    controls,
    showColorControls = true,
    height = 470,
    scheme = $bindable("interpolateMagma"),
    scale = $bindable<ColorScale>("log"),
  }: {
    data: PlotData
    plotKey: string
    onselect: (title: string, records: PointMeta[]) => void
    controls?: Snippet
    showColorControls?: boolean
    height?: number
    scheme?: string
    scale?: ColorScale
  } = $props()
  let parityRenderMode: "density" | "points" = $state("density")
  let residualRenderMode: "density" | "points" = $state("density")
  // Lighter, thinner gridlines than matterviz's default (matches the bar charts).
  const gridStyle = { stroke: "#c2ccc3", "stroke-width": 0.8, "stroke-dasharray": "3" }

  const series = $derived([
    {
      id: `${plotKey}-parity`,
      label: data.label,
      x: data.points.map((point) => point.reference),
      y: data.points.map((point) => point.prediction),
      point_ids: data.points.map((_, index) => `${plotKey}-parity-${index}`),
      metadata: data.points,
    },
  ])
  const residualSeries = $derived([
    {
      id: `${plotKey}-residual`,
      label: `${data.label} residual`,
      x: data.points.map((point) => point.reference),
      y: data.points.map((point) => point.residual),
      point_ids: data.points.map((_, index) => `${plotKey}-residual-${index}`),
      metadata: data.points,
    },
  ])
  const range = $derived(extent(data.points.flatMap((point) => [point.reference, point.prediction])))
  const residualRange = $derived(extent(data.points.map((point) => point.residual)))
  // Quantity name inside axis labels. Prefer the table-style HTML name; lowercase it for
  // the sentence-style "Reference …" label, but leave HTML markup (the subscripted F_x)
  // untouched so the tag/casing survive. matterviz renders the label in a flex container
  // that collapses the boundary space before an inline element, so join with a
  // non-breaking space to keep "Reference F_x" from rendering as "ReferenceF_x".
  const quantity = $derived(
    data.labelHtml
      ? data.labelHtml.includes("<")
        ? data.labelHtml
        : data.labelHtml.toLowerCase()
      : data.label.toLowerCase(),
  )
  const referenceLabel = $derived(`Reference\u00a0${quantity}`)
  const predictedLabel = $derived(`Predicted\u00a0${quantity}`)

  function selectPoint(payload: { point: { metadata?: Record<string, unknown> } }) {
    if (payload.point.metadata) onselect("Selected record", [payload.point.metadata as PointMeta])
  }

  function selectBin(payload: { bin: { x_range: [number, number]; y_range: [number, number] } }, residual = false) {
    const [x0, x1] = payload.bin.x_range
    const [y0, y1] = payload.bin.y_range
    const records = data.points
      .filter((point) => point.reference >= x0 && point.reference <= x1)
      .filter((point) => {
        const value = residual ? point.residual : point.prediction

        return value >= y0 && value <= y1
      })
      .sort((left, right) => Math.abs(right.residual) - Math.abs(left.residual))
      .slice(0, 30)
    onselect("Selected density bin", records)
  }

  function extent(values: number[]): [number, number] {
    if (!values.length) return [0, 1]
    const [min, max] = minMax(values)
    const padding = Math.max((max - min) * 0.06, Math.abs(max) * 0.005, 1e-6)

    return [min - padding, max + padding]
  }
</script>

<div class="plot-controls">
  {@render controls?.()}
  {#if showColorControls}<ColorBarControls bind:scheme bind:scale idPrefix={plotKey} />{/if}
</div>
<div class="plot-pair">
  <article class="plot-panel">
    <h3>Parity</h3>
    <BinnedScatterPlot
      {series}
      x_axis={{ label: referenceLabel, unit: data.unit, range, grid_style: gridStyle }}
      y_axis={{ label: predictedLabel, unit: data.unit, range, grid_style: gridStyle }}
      density={{ bin_px: 9, color_scale: { type: scale, scheme }, auto_point_mode: false, bin_click: "zoom" }}
      overlays={{ ref_lines: [{ x1: range[0], y1: range[0], x2: range[1], y2: range[1], color: "#315140", dash: "6 5", width: 1.5 }] }}
      bind:render_mode={parityRenderMode}
      on_point_click={selectPoint}
      on_density_zoom={(payload) => selectBin(payload)}
      fullscreen_toggle={true}
      style={`height: ${height}px`}
    />
  </article>
  <article class="plot-panel">
    <h3>Residual</h3>
    <BinnedScatterPlot
      series={residualSeries}
      x_axis={{ label: referenceLabel, unit: data.unit, grid_style: gridStyle }}
      y_axis={{ label: data.residualLabelHtml ?? "Prediction − reference", unit: data.unit, range: residualRange, grid_style: gridStyle }}
      density={{ bin_px: 9, color_scale: { type: scale, scheme }, color_bar: null, auto_point_mode: false, bin_click: "zoom" }}
      overlays={{ ref_lines: [{ x1: range[0], y1: 0, x2: range[1], y2: 0, color: "#315140", dash: "6 5", width: 1.5 }] }}
      bind:render_mode={residualRenderMode}
      on_point_click={selectPoint}
      on_density_zoom={(payload) => selectBin(payload, true)}
      fullscreen_toggle={true}
      style={`height: ${height}px`}
    />
  </article>
</div>
