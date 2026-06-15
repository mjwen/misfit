<script lang="ts">
  import type { PlotData } from "./adapters"
  import BinnedScatter from "./BinnedScatter.svelte"
  import ColorBarControls from "./ColorBarControls.svelte"
  import { type ColorScale } from "./colorSchemes"
  import type { DashboardRecord } from "./records"
  import { paddedExtent, type ScatterData } from "./scatter"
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
    onselect: (title: string, records: DashboardRecord[]) => void
    controls?: Snippet
    showColorControls?: boolean
    height?: number
    scheme?: string
    scale?: ColorScale
  } = $props()
  const range = $derived(paddedExtent(data.points.flatMap((point) => [point.reference, point.prediction])))
  const residualRange = $derived(paddedExtent(data.points.map((point) => point.residual)))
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
  const rankSelection = (record: DashboardRecord) =>
    Math.abs(typeof record.residual === "number" ? record.residual : 0)
  const parityData = $derived<ScatterData>({
    points: data.points.map((record) => ({ x: record.reference, y: record.prediction, record })),
    label: data.label,
    xLabel: referenceLabel,
    yLabel: predictedLabel,
    xUnit: data.unit,
    yUnit: data.unit,
    xRange: range,
    yRange: range,
    referenceLine: "diagonal",
    rankSelection,
  })
  const residualData = $derived<ScatterData>({
    points: data.points.map((record) => ({ x: record.reference, y: record.residual, record })),
    label: `${data.label} residual`,
    xLabel: referenceLabel,
    yLabel: data.residualLabelHtml ?? "Prediction − reference",
    xUnit: data.unit,
    yUnit: data.unit,
    yRange: residualRange,
    referenceLine: "zero",
    colorBar: false,
    rankSelection,
  })
</script>

<div class="plot-controls">
  {@render controls?.()}
  {#if showColorControls}<ColorBarControls bind:scheme bind:scale idPrefix={plotKey} />{/if}
</div>
<div class="plot-pair">
  <article class="plot-panel">
    <h3>Parity</h3>
    <BinnedScatter data={parityData} plotKey={`${plotKey}-parity`} {onselect} {scheme} {scale} height={`${height}px`} />
  </article>
  <article class="plot-panel">
    <h3>Residual</h3>
    <BinnedScatter data={residualData} plotKey={`${plotKey}-residual`} {onselect} {scheme} {scale} height={`${height}px`} />
  </article>
</div>
