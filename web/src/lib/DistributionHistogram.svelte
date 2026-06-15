<script lang="ts">
  import { Histogram } from "matterviz/plot"
  import type { Snippet } from "svelte"
  import type { DistributionData } from "./distribution"
  import NumberSlider from "./NumberSlider.svelte"
  import PlotResetButton from "./PlotResetButton.svelte"
  import SelectControl from "./SelectControl.svelte"

  let {
    data,
    controls,
    title = "Residual distribution",
    emptyMessage = "No residual data is available for the active filters.",
  }: {
    data: DistributionData
    controls?: Snippet
    title?: string
    emptyMessage?: string
  } = $props()

  type Scale = "linear" | "log"

  let scale = $state<Scale>("linear")
  let bins = $state(50)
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

<svelte:window onpointerup={onWindowPointerUp} />

<div class="plot-controls histogram-controls">
  {@render controls?.()}
  <label>Scale<SelectControl id="histogram-scale" bind:value={scale} options={[
    { value: "linear", label: "Linear" },
    { value: "log", label: "Log" },
  ]} /></label>
  <NumberSlider label="Bins" bind:value={bins} min={10} max={100} step={5} />
</div>
<article class="plot-panel histogram-panel">
  <h3>{title}</h3>
  {#if values.length}
    {#key `${data.label}-${data.labelHtml}-${data.unit}-${scale}-${viewKey}`}
      <Histogram
        {series}
        bind:bins
        x_axis={{ label: data.labelHtml ?? data.label, unit: data.unit, format: ".3~g", grid_style: gridStyle }}
        y_axis={{ label: scale === "log" ? "Count (log scale)" : "Count", scale_type: scale, grid_style: gridStyle }}
        display={{ x_grid: true, y_grid: true, x_zero_line: false, y_zero_line: false }}
        bar={{ color: "#66c2a5", stroke_width: 0.7, stroke_color: "#315140", stroke_opacity: 0.55, border_radius: 1, opacity: 0.9 }}
          show_controls={true}
          controls_toggle_props={{ style: viewModified ? "right: 34px;" : "" }}
          show_legend={false}
        fullscreen_toggle={true}
        style="height: 390px"
        onwheel={() => (viewModified = true)}
        onpointerdown={(event: PointerEvent) => (pointerStart = { x: event.clientX, y: event.clientY })}
        ondblclick={() => (viewModified = false)}
      >
        {#snippet header_controls()}
          {#if viewModified}
            <div class="reset-before-settings"><PlotResetButton onclick={() => { viewKey += 1; viewModified = false }} /></div>
          {/if}
        {/snippet}
      </Histogram>
    {/key}
  {:else}
    <p class="muted">{emptyMessage}</p>
  {/if}
</article>

<style>
  .histogram-controls {
    margin-top: 4rem;
    max-width: 62rem;
    margin-inline: auto;
  }
  .histogram-panel {
    max-width: 62rem;
    margin-inline: auto;
  }
</style>
