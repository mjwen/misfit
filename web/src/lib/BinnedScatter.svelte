<script lang="ts">
  import { BinnedScatterPlot } from "matterviz/plot"
  import type { ColorScale } from "./colorSchemes"
  import type { DashboardRecord } from "./records"
  import { paddedExtent, recordsInScatterBin, scatterGridStyle, type ScatterData } from "./scatter"

  let {
    data,
    plotKey,
    onselect,
    scheme = "interpolateMagma",
    scale = "log",
    height = "470px",
  }: {
    data: ScatterData
    plotKey: string
    onselect: (title: string, records: DashboardRecord[]) => void
    scheme?: string
    scale?: ColorScale
    height?: string
  } = $props()

  let renderMode: "density" | "points" = $state("density")
  const xRange = $derived(data.xRange ?? paddedExtent(data.points.map((point) => point.x)))
  const yRange = $derived(data.yRange ?? paddedExtent(data.points.map((point) => point.y)))
  const series = $derived([
    {
      id: plotKey,
      label: data.label,
      x: data.points.map((point) => point.x),
      y: data.points.map((point) => point.y),
      point_ids: data.points.map((_, index) => `${plotKey}-${index}`),
      metadata: data.points.map((point) => point.record),
    },
  ])
  const overlays = $derived.by(() => {
    if (data.referenceLine === "diagonal") {
      return {
        ref_lines: [
          { x1: xRange[0], y1: xRange[0], x2: xRange[1], y2: xRange[1], color: "#315140", dash: "6 5", width: 1.5 },
        ],
      }
    }
    if (data.referenceLine === "zero") {
      return {
        ref_lines: [
          { x1: xRange[0], y1: 0, x2: xRange[1], y2: 0, color: "#315140", dash: "6 5", width: 1.5 },
        ],
      }
    }

    return undefined
  })

  function selectPoint(payload: { point: { metadata?: Record<string, unknown> } }) {
    if (payload.point.metadata) onselect("Selected record", [payload.point.metadata as DashboardRecord])
  }

  function selectBin(payload: { bin: { x_range: [number, number]; y_range: [number, number] } }) {
    onselect("Selected density bin", recordsInScatterBin(data, payload.bin.x_range, payload.bin.y_range))
  }
</script>

{#if data.points.length}
  <BinnedScatterPlot
    {series}
    x_axis={{ label: data.xLabel, unit: data.xUnit, range: xRange, format: ".4~g", grid_style: scatterGridStyle }}
    y_axis={{ label: data.yLabel, unit: data.yUnit, range: yRange, format: ".4~g", grid_style: scatterGridStyle }}
    density={{
      bin_px: 9,
      color_scale: { type: scale, scheme },
      color_bar: data.colorBar === false ? null : undefined,
      auto_point_mode: false,
      bin_click: "zoom",
    }}
    {overlays}
    bind:render_mode={renderMode}
    on_point_click={selectPoint}
    on_density_zoom={selectBin}
    fullscreen_toggle={true}
    style={`height: ${height}`}
  />
{:else}
  <p class="muted">No records are available for the active filters.</p>
{/if}
