<script lang="ts">
  import { Histogram } from "matterviz/plot"
  import type { Snippet } from "svelte"
  import type { ResidualData } from "./adapters"
  import SelectControl from "./SelectControl.svelte"

  let {
    data,
    controls,
  }: {
    data: ResidualData
    controls?: Snippet
  } = $props()

  type Scale = "linear" | "log"

  let scale = $state<Scale>("linear")
  let bins = $state(50)
  const gridStyle = { stroke: "#c2ccc3", "stroke-width": 0.8, "stroke-dasharray": "3" }
  const values = $derived(data.values.filter(Number.isFinite))
  const series = $derived([
    {
      id: "residuals",
      label: data.label,
      x: [],
      y: values,
      color: "#66c2a5",
    },
  ])
</script>

<div class="plot-controls histogram-controls">
  <label class="bins-control">
    Bins:
    <span>{bins}</span>
    <input type="range" min="10" max="100" step="5" bind:value={bins} />
  </label>
  {@render controls?.()}
  <label>Scale<SelectControl id="histogram-scale" bind:value={scale} options={[
    { value: "linear", label: "Linear" },
    { value: "log", label: "Log" },
  ]} /></label>
</div>
<article class="plot-panel histogram-panel">
  <h3>Residual distribution</h3>
  {#if values.length}
    {#key `${data.label}-${data.labelHtml}-${data.unit}-${scale}`}
      <Histogram
        {series}
        bind:bins
        x_axis={{ label: data.labelHtml ?? data.label, unit: data.unit, format: ".3~g", grid_style: gridStyle }}
        y_axis={{ label: scale === "log" ? "Count (log scale)" : "Count", scale_type: scale, grid_style: gridStyle }}
        display={{ x_grid: true, y_grid: true, x_zero_line: false, y_zero_line: false }}
        bar={{ color: "#66c2a5", stroke_width: 0.7, stroke_color: "#315140", stroke_opacity: 0.55, border_radius: 1, opacity: 0.9 }}
        show_controls={true}
        show_legend={false}
        fullscreen_toggle={true}
        style="height: 390px"
      />
    {/key}
  {:else}
    <p class="muted">No residual data is available for the active filters.</p>
  {/if}
</article>

<style>
  .histogram-controls {
    margin-top: 4rem;
    max-width: 62rem;
    margin-inline: auto;
  }
  .bins-control span {
    min-width: 2ch;
    color: #1b2923;
    font-size: 0.9rem;
    text-align: right;
  }
  .bins-control input {
    width: 7rem;
    accent-color: #63bea1;
  }
  .bins-control input::-webkit-slider-runnable-track {
    height: 0.35rem;
    border-radius: 999px;
    background: #d7e2da;
  }
  .bins-control input::-webkit-slider-thumb {
    width: 1rem;
    height: 1rem;
    margin-top: -0.325rem;
    border: 2px solid #315140;
    border-radius: 50%;
    background: #63bea1;
    appearance: none;
  }
  .bins-control input::-moz-range-track {
    height: 0.35rem;
    border-radius: 999px;
    background: #d7e2da;
  }
  .bins-control input::-moz-range-progress {
    height: 0.35rem;
    border-radius: 999px;
    background: #8acdb7;
  }
  .bins-control input::-moz-range-thumb {
    width: 1rem;
    height: 1rem;
    border: 2px solid #315140;
    border-radius: 50%;
    background: #63bea1;
  }
  .histogram-panel {
    max-width: 62rem;
    margin-inline: auto;
  }
</style>
