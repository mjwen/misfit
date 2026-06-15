<script lang="ts">
  import katex from "katex"
  import {
    availableReferenceQuantities,
    referenceCoverageRows,
    referenceDistribution,
    referenceOutliers,
    referenceRecords,
    referenceScatter,
    referenceStats,
    referenceUnit,
  } from "./dataAuditAdapters"
  import { referenceColumns } from "./dataAuditPresentation"
  import type { AnalysisPayload } from "./payload"
  import { formatMetric } from "./payload"
  import type { OutlierTableKey } from "./outliers"
  import type { DashboardRecord } from "./records"
  import BinnedScatter from "./BinnedScatter.svelte"
  import ColorBarControls from "./ColorBarControls.svelte"
  import NumberSlider from "./NumberSlider.svelte"
  import OutlierTable from "./OutlierTable.svelte"
  import DistributionHistogram from "./DistributionHistogram.svelte"
  import SelectControl from "./SelectControl.svelte"
  import SpeciesPeriodicTable from "./SpeciesPeriodicTable.svelte"

  let {
    payload,
    subset,
    species,
    hasSubsets,
    orders = $bindable(),
    onselect,
  }: {
    payload: AnalysisPayload
    subset: string
    species: string
    hasSubsets: boolean
    orders: Record<OutlierTableKey, string[]>
    onselect: (title: string, records: DashboardRecord[]) => void
  } = $props()

  let quantityValue = $state("energy_per_atom")
  let scatterX = $state("min_distance")
  let scatterY = $state("force_magnitude")
  let rowCount = $state(20)
  let scheme = $state("interpolateMagma")
  let scale: "linear" | "log" = $state("log")

  const quantities = $derived(availableReferenceQuantities(payload))
  const options = $derived(
    quantities.map((quantity) => ({
      value: quantity.value,
      label: quantity.label,
      tex: quantity.tex,
      group: quantity.domain,
    })),
  )
  const atomQuantities = $derived(quantities.filter((quantity) => quantity.level === "atom"))
  const atomOptions = $derived(
    atomQuantities.map((quantity) => ({
      value: quantity.value,
      label: quantity.label,
      tex: quantity.tex,
      group: quantity.domain,
    })),
  )
  const quantity = $derived(quantities.find((item) => item.value === quantityValue) ?? quantities[0])
  const activeRecords = $derived(quantity ? referenceRecords(payload, quantity.base, subset, species) : [])
  const forceRecords = $derived(referenceRecords(payload, "force", subset, species))
  const distribution = $derived(quantity ? referenceDistribution(payload, quantity, activeRecords) : null)
  const stats = $derived(distribution ? referenceStats(distribution.values) : null)
  const outliers = $derived(quantity ? referenceOutliers(activeRecords, quantity, rowCount) : [])
  const columns = $derived(quantity ? referenceColumns(quantity, hasSubsets) : [])
  const coverageRows = $derived(referenceCoverageRows(forceRecords) as unknown as Record<string, unknown>[])
  const definitions = $derived(
    quantities.map((item) => ({
      tex: katex.renderToString(item.tex, { displayMode: false, throwOnError: false }),
      unit: referenceUnit(payload, item),
      description: item.description,
    })),
  )
  const xQuantity = $derived(atomQuantities.find((item) => item.value === scatterX) ?? atomQuantities[0])
  const yQuantity = $derived(atomQuantities.find((item) => item.value === scatterY) ?? atomQuantities[0])
  const scatter = $derived(
    xQuantity && yQuantity ? referenceScatter(payload, forceRecords, xQuantity, yQuantity) : null,
  )

  $effect(() => {
    if (quantities.length && !quantities.some((item) => item.value === quantityValue)) {
      quantityValue = quantities[0].value
    }
  })
  $effect(() => {
    if (!atomQuantities.length) return
    if (!atomQuantities.some((item) => item.value === scatterX)) scatterX = atomQuantities[0].value
    if (!atomQuantities.some((item) => item.value === scatterY)) {
      scatterY = atomQuantities[atomQuantities.length > 1 ? 1 : 0].value
    }
  })

  function selectCoverageSpecies(row: Record<string, unknown>) {
    const symbol = String(row.symbol ?? "")
    onselect(`Species ${symbol}`, forceRecords.filter((record) => record.species === symbol).slice(0, 30))
  }
</script>

<section class="section-card">
  <div class="section-heading"><div><p class="eyebrow">Reference data</p><h2>Quantities</h2></div></div>
  <p class="auto-note">Inspect the reference data on its own — before fitting — to catch pathological structures: overlapping atoms, runaway forces or stresses, and absurd energies.</p>
  <div class="quantities-card">
    <table class="quantities-table">
      <thead><tr><th>Quantity</th><th>Unit</th><th>Explanation</th></tr></thead>
      <tbody>
        {#each definitions as definition}
          <tr><th scope="row" class="q-symbol">{@html definition.tex}</th><td class="q-unit">{definition.unit ?? "—"}</td><td class="q-text">{definition.description}</td></tr>
        {/each}
      </tbody>
    </table>
  </div>
</section>

<section class="section-card">
  <div class="section-heading"><div><p class="eyebrow">Reference data</p><h2>Value distribution</h2></div></div>
  {#if distribution}
    <DistributionHistogram data={distribution} title="Reference value distribution" emptyMessage="No reference data is available for the active filters.">
      {#snippet controls()}
        <label>Quantity<SelectControl id="data-quantity" bind:value={quantityValue} options={options} /></label>
      {/snippet}
    </DistributionHistogram>
    {#if stats?.count}
      <dl class="ref-stats">
        <div><dt>Count</dt><dd>{stats.count.toLocaleString()}</dd></div>
        <div><dt>Min</dt><dd>{formatMetric(stats.min)}</dd></div>
        <div><dt>Max</dt><dd>{formatMetric(stats.max)}</dd></div>
        <div><dt>Mean</dt><dd>{formatMetric(stats.mean)}</dd></div>
        <div><dt>Median</dt><dd>{formatMetric(stats.median)}</dd></div>
        <div><dt>Std</dt><dd>{formatMetric(stats.std)}</dd></div>
      </dl>
    {/if}
  {/if}
</section>

{#if coverageRows.length}
  <section class="section-card">
    <div class="section-heading"><div><p class="eyebrow">Dataset coverage</p><h2>Per-element coverage</h2></div></div>
    <div class="full-span">
      <SpeciesPeriodicTable
        title="Coverage by species"
        rows={coverageRows}
        unit={payload.units?.force}
        metricOptions={[
          { value: "count", label: "Atoms", log: true, unitless: true, help: "Number of atoms of this element across the dataset." },
          { value: "structures", label: "Structures", log: true, unitless: true, help: "Number of distinct structures that contain this element." },
          { value: "mean", label: "Mean ‖F‖", help: "Mean reference force magnitude over this element's atoms." },
          { value: "median", label: "Median ‖F‖", help: "Median reference force magnitude over this element's atoms." },
        ]}
        onselect={selectCoverageSpecies}
      />
    </div>
  </section>
{/if}

{#if scatter && atomQuantities.length > 1}
  <section class="section-card">
    <div class="section-heading"><div><p class="eyebrow">Reference correlation</p><h2>Spot pathological geometries</h2></div></div>
    <p class="auto-note">Plot two per-atom reference quantities against each other — e.g. force magnitude vs minimum-neighbor distance, where close contacts produce huge forces.</p>
    <div class="correlation">
      <div class="plot-controls">
        <label>X axis<SelectControl id="scatter-x" bind:value={scatterX} options={atomOptions} /></label>
        <label>Y axis<SelectControl id="scatter-y" bind:value={scatterY} options={atomOptions} /></label>
        <ColorBarControls bind:scheme bind:scale idPrefix="data-scatter" />
      </div>
      <article class="plot-panel square-plot">
        {#key `${scatterX}-${scatterY}-${subset}-${species}`}
          <BinnedScatter data={scatter} plotKey={`data-scatter-${scatterX}-${scatterY}`} {onselect} {scheme} {scale} height="100%" />
        {/key}
      </article>
    </div>
  </section>
{/if}

<section class="section-card">
  <div class="section-heading"><div><p class="eyebrow">Suspicious points</p><h2>Most extreme reference values</h2></div></div>
  <div class="outlier-block">
    <div class="outlier-controls"><NumberSlider label="Rows" bind:value={rowCount} min={10} max={100} /></div>
    <OutlierTable property="data" records={outliers} columns={columns} bind:orders onselect={(record) => onselect("Selected record", [record])} />
  </div>
</section>

<style>
  .correlation {
    max-width: 34rem;
    margin-inline: auto;
  }
  .square-plot {
    width: 100%;
    aspect-ratio: 1 / 1;
  }
</style>
