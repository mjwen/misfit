<script lang="ts">
  import katex from "katex"
  import {
    availableReferenceQuantities,
    filterReferenceRecordsBySelection,
    referenceCoverageRows,
    referenceDistribution,
    referenceOutliers,
    referenceRecords,
    referenceScatter,
    referenceStats,
    referenceUnit,
  } from "./dataAuditAdapters"
  import { referenceGroupColumns } from "./dataAuditPresentation"
  import type { ReferenceQuantity } from "./dataAuditPresentation"
  import type { NumericalRangeFilter } from "./adapters"
  import type { AnalysisPayload } from "./payload"
  import { formatMetric } from "./payload"
  import type { OutlierTableKey } from "./outliers"
  import type { DashboardRecord } from "./records"
  import CorrelationScatter from "./CorrelationScatter.svelte"
  import NumberSlider from "./NumberSlider.svelte"
  import OutlierTable from "./OutlierTable.svelte"
  import DistributionHistogram from "./DistributionHistogram.svelte"
  import SelectControl from "./SelectControl.svelte"
  import SpeciesPeriodicTable from "./SpeciesPeriodicTable.svelte"

  let {
    payload,
    subset,
    species,
    rangeFilter,
    rangeQuantity,
    hasSubsets,
    orders = $bindable(),
    onselect,
  }: {
    payload: AnalysisPayload
    subset: string
    species: string
    rangeFilter?: NumericalRangeFilter
    rangeQuantity?: ReferenceQuantity
    hasSubsets: boolean
    orders: Record<OutlierTableKey, string[]>
    onselect: (title: string, records: DashboardRecord[]) => void
  } = $props()

  let quantityValue = $state("energy_per_atom")
  let scatterX = $state("min_distance")
  let scatterY = $state("force_magnitude")
  // The outlier tables are split by granularity (per-atom vs per-structure, plus stress
  // when present); each has its own rank-by quantity and row count.
  let atomRankBy = $state("force_magnitude")
  let structRankBy = $state("energy_per_atom")
  let atomGranularity = $state<"atom" | "structure">("atom")
  let atomRowCount = $state(10)
  let structRowCount = $state(10)
  let stressRowCount = $state(10)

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
  const rangeMatches = $derived.by(() => {
    if (!rangeFilter || !rangeQuantity) return []

    return referenceRecords(payload, rangeQuantity.base, subset, species).filter((record) => {
      const value = record[rangeFilter.valueKey]

      return (
        typeof value === "number" &&
        Number.isFinite(value) &&
        value >= rangeFilter.min &&
        value <= rangeFilter.max
      )
    })
  })
  const activeRecords = $derived(
    quantity ? filterByRange(referenceRecords(payload, quantity.base, subset, species)) : []
  )
  const forceRecords = $derived(filterByRange(referenceRecords(payload, "force", subset, species)))
  const hasMagmom = $derived(payload.reference_magmom?.available === true)
  const magmomRecords = $derived(
    hasMagmom ? filterByRange(referenceRecords(payload, "magmom", subset, species)) : []
  )
  const distribution = $derived(quantity ? referenceDistribution(payload, quantity, activeRecords) : null)
  const stats = $derived(distribution ? referenceStats(distribution.values) : null)
  const coverageRows = $derived(referenceCoverageRows(forceRecords, magmomRecords) as unknown as Record<string, unknown>[])
  // Force and magmom share atom ordering; merge them by structure+atom into one per-atom
  // record so the correlation scatter and the per-atom outlier table can pair any two
  // per-atom quantities, including ‖M‖ vs force or min-distance.
  const atomRecords = $derived.by(() => {
    if (!magmomRecords.length) return forceRecords
    const byKey = new Map(magmomRecords.map((record) => [`${record.structure}-${record.atom}`, record]))

    return forceRecords.map((record) => ({ ...record, ...(byKey.get(`${record.structure}-${record.atom}`) ?? {}) }))
  })
  // Outlier tables, one per granularity. Per-atom holds force + magmom + min-distance;
  // per-structure holds energy/atom + atom count; stress (per tensor component) is its own.
  const structureQuantities = $derived(quantities.filter((item) => item.level === "structure" && item.base !== "stress"))
  const stressQuantities = $derived(quantities.filter((item) => item.base === "stress"))
  const atomGranularityOptions = [
    { value: "atom", label: "Per atom" },
    { value: "structure", label: "Per structure" },
  ] as const
  const rankOptions = (items: typeof quantities) =>
    items.map((item) => ({ value: item.value, label: item.label, tex: item.tex }))
  const atomRankQuantity = $derived(atomQuantities.find((item) => item.value === atomRankBy) ?? atomQuantities[0])
  const structRankQuantity = $derived(structureQuantities.find((item) => item.value === structRankBy) ?? structureQuantities[0])
  const stressRankQuantity = $derived(stressQuantities[0])
  const structRecords = $derived(
    structureQuantities.length
      ? filterByRange(referenceRecords(payload, "energy", subset, species))
      : []
  )
  const stressRecords = $derived(
    stressQuantities.length
      ? filterByRange(referenceRecords(payload, "stress", subset, species))
      : []
  )
  const atomOutliersRaw = $derived(atomRankQuantity ? referenceOutliers(atomRecords, atomRankQuantity, atomRecords.length) : [])
  const atomOutliers = $derived(
    atomGranularity === "structure" ? uniqueStructures(atomOutliersRaw).slice(0, atomRowCount) : atomOutliersRaw.slice(0, atomRowCount),
  )
  const structOutliers = $derived(structRankQuantity ? referenceOutliers(structRecords, structRankQuantity, structRowCount) : [])
  const stressOutliers = $derived(stressRankQuantity ? referenceOutliers(stressRecords, stressRankQuantity, stressRowCount) : [])
  const atomColumns = $derived(referenceGroupColumns(atomQuantities, hasSubsets))
  const structColumns = $derived(referenceGroupColumns(structureQuantities, hasSubsets))
  const stressColumns = $derived(referenceGroupColumns(stressQuantities, hasSubsets))
  const magmomUnit = $derived(payload.units?.magmom)
  const coverageMetricOptions = $derived([
    { value: "count", label: "Atoms", log: true, unitless: true, help: "Number of atoms of this element across the dataset." },
    { value: "structures", label: "Structures", log: true, unitless: true, help: "Number of distinct structures that contain this element." },
    { value: "mean", label: "Mean ‖F‖", help: "Mean reference force magnitude over this element's atoms." },
    { value: "median", label: "Median ‖F‖", help: "Median reference force magnitude over this element's atoms." },
    ...(hasMagmom
      ? [
          { value: "mean_magmom", label: "Mean ‖M‖", unit: magmomUnit, help: "Mean input magnetic-moment magnitude over this element's atoms." },
          { value: "median_magmom", label: "Median ‖M‖", unit: magmomUnit, help: "Median input magnetic-moment magnitude over this element's atoms." },
        ]
      : []),
  ])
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
    xQuantity && yQuantity ? referenceScatter(payload, atomRecords, xQuantity, yQuantity) : null,
  )

  $effect(() => {
    if (quantities.length && !quantities.some((item) => item.value === quantityValue)) {
      quantityValue = quantities[0].value
    }
  })
  $effect(() => {
    if (atomQuantities.length && !atomQuantities.some((item) => item.value === atomRankBy)) {
      atomRankBy = atomQuantities[0].value
    }
  })
  $effect(() => {
    if (structureQuantities.length && !structureQuantities.some((item) => item.value === structRankBy)) {
      structRankBy = structureQuantities[0].value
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

  function filterByRange(records: DashboardRecord[]): DashboardRecord[] {
    if (!rangeFilter || !rangeQuantity) return records

    return filterReferenceRecordsBySelection(records, rangeMatches, rangeQuantity)
  }

  function uniqueStructures(records: DashboardRecord[]): DashboardRecord[] {
    const seen = new Set<unknown>()

    return records.filter((record) => {
      if (seen.has(record.structure)) return false
      seen.add(record.structure)

      return true
    })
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
        metricOptions={coverageMetricOptions}
        onselect={selectCoverageSpecies}
      />
    </div>
  </section>
{/if}

{#if scatter && atomQuantities.length > 1}
  <section class="section-card">
    <div class="section-heading"><div><p class="eyebrow">Reference correlation</p><h2>Correlate reference quantities</h2></div></div>
    <p class="auto-note">Plot two per-atom reference quantities against each other to spot pathological points — e.g. force magnitude vs minimum-neighbor distance (close contacts produce huge forces), or magnetic moment vs force magnitude.</p>
    <CorrelationScatter
      options={atomOptions}
      bind:xValue={scatterX}
      bind:yValue={scatterY}
      data={scatter}
      idPrefix="data-scatter"
      plotKey={`data-scatter-${scatterX}-${scatterY}-${subset}-${species}`}
      {onselect}
    />
  </section>
{/if}


<section class="section-card">
  <div class="section-heading"><div><p class="eyebrow">Suspicious points</p><h2>Most extreme reference values</h2></div></div>
  <p class="auto-note">Each table lists the records with the most extreme reference values, showing every reference value at that granularity. Pick which quantity to rank by — outliers are ordered by the largest deviation from the mean (smallest first for minimum neighbor distance).</p>

  {#if atomQuantities.length}
    <div class="outlier-block outlier-group">
      <h3>Atomic properties</h3>
      <div class="outlier-controls">
        <div class="field">
          <span class="field-label">Rank by<button type="button" class="help" aria-label="How atomic reference values are ranked">?<span class="help-tip">Atomic records are ranked within the active global filters. Most quantities use largest absolute deviation from the filtered mean; minimum-neighbor distance uses the smallest distance first.</span></button></span>
          <SelectControl id="atom-rank" ariaLabel="Rank atomic reference values by" bind:value={atomRankBy} options={rankOptions(atomQuantities)} />
        </div>
        <div class="field">
          <span class="field-label">Granularity<button type="button" class="help" aria-label="Atomic reference value granularity">?<span class="help-tip">Per atom lists each high-value atom. Per structure keeps only the worst-ranked atom from each structure, useful when many atoms from the same structure appear together.</span></button></span>
          <SelectControl id="atom-granularity" ariaLabel="Atomic reference value granularity" bind:value={atomGranularity} options={atomGranularityOptions} />
        </div>
        <NumberSlider label="Rows" bind:value={atomRowCount} min={10} max={100} />
      </div>
      <OutlierTable property="data" records={atomOutliers} columns={atomColumns} bind:orders onselect={(record) => onselect("Selected record", [record])} />
    </div>
  {/if}

  {#if structureQuantities.length}
    <div class="outlier-block outlier-group">
      <h3>Structure properties</h3>
      <div class="outlier-controls">
        <div class="field">
          <span class="field-label">Rank by<button type="button" class="help" aria-label="How structure reference values are ranked">?<span class="help-tip">Structure records are ranked within the active global filters by the largest absolute deviation from the filtered mean.</span></button></span>
          <SelectControl id="struct-rank" ariaLabel="Rank structure reference values by" bind:value={structRankBy} options={rankOptions(structureQuantities)} />
        </div>
        <NumberSlider label="Rows" bind:value={structRowCount} min={10} max={100} />
      </div>
      <OutlierTable property="data_structure" records={structOutliers} columns={structColumns} bind:orders onselect={(record) => onselect("Selected record", [record])} />
    </div>
  {/if}

  {#if stressQuantities.length}
    <div class="outlier-block outlier-group">
      <h3>Stress components</h3>
      <div class="outlier-controls"><NumberSlider label="Rows" bind:value={stressRowCount} min={10} max={100} /></div>
      <OutlierTable property="data_stress" records={stressOutliers} columns={stressColumns} bind:orders onselect={(record) => onselect("Selected record", [record])} />
    </div>
  {/if}
</section>

<style>
  .outlier-group {
    margin-top: 3rem;
  }
  .outlier-group h3 {
    margin: 0 0 0.9rem;
    text-align: center;
  }
</style>
