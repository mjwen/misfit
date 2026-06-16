<script lang="ts">
  // Reusable correlation scatter: X/Y quantity selectors + color controls + a binned scatter.
  // The parent owns the X/Y selection (so it can compute `data` and apply its own default/
  // validity rules) and passes the quantity options; this component is presentational.
  import BinnedScatter from "./BinnedScatter.svelte"
  import ColorBarControls from "./ColorBarControls.svelte"
  import SelectControl from "./SelectControl.svelte"
  import type { ColorScale } from "./colorSchemes"
  import type { DashboardRecord } from "./records"
  import type { ScatterData } from "./scatter"

  let {
    options,
    xValue = $bindable(),
    yValue = $bindable(),
    data,
    idPrefix,
    plotKey,
    onselect,
  }: {
    options: { value: string; label: string; tex?: string; group?: string }[]
    xValue: string
    yValue: string
    data: ScatterData | null
    // Stable prefix for control element ids (must not change between renders).
    idPrefix: string
    // Encodes every input the plot depends on (axes + active filters); remounts the plot.
    plotKey: string
    onselect: (title: string, records: DashboardRecord[]) => void
  } = $props()

  let scheme = $state("interpolateMagma")
  let scale = $state<ColorScale>("log")
</script>

<div class="correlation-plot">
  <div class="plot-controls">
    <label>X axis<SelectControl id={`${idPrefix}-x`} bind:value={xValue} {options} /></label>
    <label>Y axis<SelectControl id={`${idPrefix}-y`} bind:value={yValue} {options} /></label>
    <ColorBarControls bind:scheme bind:scale {idPrefix} />
  </div>
  <article class="plot-panel">
    {#if data}
      {#key plotKey}
        <BinnedScatter {data} {plotKey} {onselect} {scheme} {scale} />
      {/key}
    {/if}
  </article>
</div>

<style>
  /* One parity panel wide plus 20% (a column of the two-column plot grid is (100% − 1.4rem)/2),
     centered; full width once that grid collapses. */
  .correlation-plot {
    width: calc((100% - 1.4rem) / 2 * 1.2);
    margin-inline: auto;
  }
  @media (max-width: 1000px) {
    .correlation-plot {
      width: 100%;
    }
  }
</style>
