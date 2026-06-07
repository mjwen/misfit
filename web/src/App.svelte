<script lang="ts">
  import MetricCards from "./lib/MetricCards.svelte"
  import ScatterPair from "./lib/ScatterPair.svelte"
  import DiagnosticBars from "./lib/DiagnosticBars.svelte"
  import SpeciesPeriodicTable from "./lib/SpeciesPeriodicTable.svelte"
  import Inspector from "./lib/Inspector.svelte"
  import MetricsTable from "./lib/MetricsTable.svelte"
  import {
    availableSpecies,
    availableSubsets,
    energyMetricsRows,
    energySpeciesRows,
    forceSpeciesRows,
    forceErrorBuckets,
    forceMetricsRows,
    plotData,
    stressMetricsRows,
    FORCE_QUANTITIES,
    type ForceQuantity,
    type ForceView,
    type PointMeta,
  } from "./lib/adapters"
  import { categoricalPalettes } from "./lib/colorSchemes"
  import {
    createDemoPayload,
    formatMetric,
    metricValue,
    readPayload,
    type AnalysisPayload,
    type DashboardTab,
  } from "./lib/payload"

  let payload = $state<AnalysisPayload | null>(null)
  let error = $state("")
  let loadedFile = $state("")
  let loading = $state(false)
  let dragging = $state(false)
  let activeTab = $state<DashboardTab>("overview")
  let subset = $state("")
  let species = $state("")
  let forceView: ForceView = $state("Magnitude")
  let inspectorTitle = $state("")
  let inspectorRecords: PointMeta[] = $state([])

  const subsets = $derived(payload ? availableSubsets(payload) : [])
  const speciesOptions = $derived(payload ? availableSpecies(payload) : [])
  const stressAvailable = $derived(payload?.stress?.available === true)
  const activeData = $derived(
    payload && activeTab !== "overview" ? plotData(payload, activeTab, forceView, subset, species) : null,
  )
  const sortedOutliers = $derived(
    (activeData?.points ?? []).toSorted((left, right) => Math.abs(right.residual) - Math.abs(left.residual)).slice(0, 20),
  )
  const speciesRows = $derived(
    payload && activeTab === "forces" ? (forceSpeciesRows(payload) as unknown as Record<string, unknown>[]) : [],
  )
  let forceBucketCount = $state(8)
  let forceQuantity = $state<ForceQuantity>("magnitude")
  let barPalette = $state(categoricalPalettes[0].value)
  let energyBucketX = $state<"reference" | "size">("reference")
  const energySpecies = $derived(
    payload && activeTab === "energy" ? (energySpeciesRows(payload) as unknown as Record<string, unknown>[]) : [],
  )
  const tabMetrics = $derived(
    !payload || activeTab === "overview"
      ? []
      : activeTab === "energy"
        ? energyMetricsRows(payload)
        : activeTab === "forces"
          ? forceMetricsRows(payload)
          : stressMetricsRows(payload),
  )
  const tabMetricsUnit = $derived(
    activeTab === "energy" ? payload?.units?.energy_per_atom : activeTab === "forces" ? payload?.units?.force : payload?.units?.stress,
  )
  const tabMetricsHeader = $derived(activeTab === "forces" ? "Force view" : activeTab === "stress" ? "Component" : "")
  const forceBuckets = $derived(
    payload ? forceErrorBuckets(payload, forceBucketCount, subset, species, forceQuantity) : [],
  )
  const forceQtyMeta = $derived(FORCE_QUANTITIES.find((q) => q.value === forceQuantity) ?? FORCE_QUANTITIES[0])
  // Shared categorical palette applied to every bar chart in the dashboard.
  const barColors = $derived(
    categoricalPalettes.find((palette) => palette.value === barPalette)?.colors ?? [],
  )

  async function handleFile(event: Event) {
    const input = event.currentTarget as HTMLInputElement
    const file = input.files?.[0]
    if (file) await loadFile(file)
    input.value = ""
  }

  async function handleDrop(event: DragEvent) {
    event.preventDefault()
    dragging = false
    const file = event.dataTransfer?.files[0]
    if (file) await loadFile(file)
  }

  async function loadFile(file: File) {
    loading = true
    error = ""
    try {
      setPayload(await readPayload(file), file.name)
    } catch (caught) {
      payload = null
      error = caught instanceof Error ? caught.message : "Could not read the payload."
    } finally {
      loading = false
    }
  }

  function setPayload(next: AnalysisPayload, name: string) {
    payload = next
    loadedFile = name
    activeTab = "overview"
    subset = ""
    species = ""
    closeInspector()
  }

  function selectRecords(title: string, records: PointMeta[]) {
    inspectorTitle = title
    inspectorRecords = records
  }

  function selectBar(row: Record<string, unknown>, label: string) {
    const lo = Number(row.lo)
    const hi = Number(row.hi)
    const matching = Number.isFinite(lo) && Number.isFinite(hi)
      ? (activeData?.points ?? []).filter((point) => point.reference >= lo && point.reference <= hi)
      : (activeData?.points ?? []).filter((point) => point.species === row.symbol)
    selectRecords(`${label}: ${String(row.label ?? row.symbol ?? row.component ?? "")}`, matching.slice(0, 30))
  }

  function activateFinding(tab: DashboardTab, target: Record<string, unknown>) {
    if (tab === "stress" && !stressAvailable) return
    activeTab = tab
    if (target.kind === "species" && typeof target.value === "string") species = target.value
  }

  function activateSubset(row: Record<string, unknown>) {
    subset = String(row.subset ?? "")
    activeTab = "forces"
  }

  function selectEnergySpecies(row: Record<string, unknown>) {
    if (!payload) return
    const symbol = String(row.symbol ?? "")
    const points = plotData(payload, "energy", forceView, subset, symbol).points
      .toSorted((left, right) => Math.abs(right.residual) - Math.abs(left.residual))
      .slice(0, 30)
    selectRecords(`Structures containing ${symbol}`, points)
  }

  function selectDistanceBucket(row: Record<string, unknown>) {
    if (!payload) return
    activeTab = "forces"
    const lo = Number(row.lo)
    const hi = Number(row.hi)
    const points = plotData(payload, "forces", forceView, subset, species).points
      .filter((point) => typeof point.min_distance === "number" && point.min_distance >= lo && point.min_distance <= hi)
      .sort((left, right) => Math.abs(right.residual) - Math.abs(left.residual))
    selectRecords(`Minimum-distance bucket: ${String(row.label ?? "")}`, points)
  }

  function closeInspector() {
    inspectorTitle = ""
    inspectorRecords = []
  }

</script>

<svelte:head><title>Misfit dashboard</title></svelte:head>

<header>
  <a class="brand" href="/">misfit</a>
  <span>Model Error Diagnostics</span>
</header>

<main class:with-inspector={inspectorRecords.length > 0}>
  <section class:compact={payload} class="hero">
    <div>
      <p class="eyebrow">{payload ? "Loaded analysis" : "Interactive analysis"}</p>
      <h1>{payload ? loadedFile : "Find where the model does not fit."}</h1>
      <p class="intro">
        {payload
          ? `${payload.provenance.structures_analyzed ?? "Unknown"} structures · ${payload.provenance.atoms_analyzed ?? "Unknown"} atoms`
          : "Load an analysis_payload.json produced by Misfit to turn aggregate errors into actionable model-fitting diagnoses."}
      </p>
    </div>
    <div
      class:dragging
      class="hero-actions"
      aria-label="Analysis payload file drop zone"
      ondragenter={() => (dragging = true)}
      ondragleave={() => (dragging = false)}
      ondragover={(event) => event.preventDefault()}
      ondrop={handleDrop}
      role="group"
    >
      <label class="upload">
        <span>{loading ? "Loading payload…" : payload ? "Replace payload" : "Open analysis payload"}</span>
        <input accept=".json,application/json" onchange={handleFile} type="file" />
      </label>
      {#if !payload}<button class="demo-button" onclick={() => setPayload(createDemoPayload(), "Demo payload")}>View demo dashboard</button>{/if}
      <small>or drop <code>analysis_payload.json</code> here</small>
    </div>
  </section>

  {#if error}<p class="error">{error}</p>{/if}

  {#if payload}
    <section class="dashboard-controls">
      <nav class="tabs" aria-label="Dashboard sections">
        {#each ["overview", "energy", "forces", "stress"] as tab}
          <button
            class:active={activeTab === tab}
            disabled={tab === "stress" && !stressAvailable}
            onclick={() => { activeTab = tab as DashboardTab; closeInspector() }}
          >
            {tab[0].toUpperCase() + tab.slice(1)}
            {#if tab === "stress" && !stressAvailable}<small>No references</small>{/if}
          </button>
        {/each}
      </nav>
      <div class="filters">
        <label>Subset<select bind:value={subset}><option value="">All subsets</option>{#each subsets as value}<option>{value}</option>{/each}</select></label>
        <label>Species<select bind:value={species}><option value="">All species</option>{#each speciesOptions as value}<option>{value}</option>{/each}</select></label>
        {#if subset || species}<button class="text-button" onclick={() => { subset = ""; species = "" }}>Clear filters</button>{/if}
      </div>
    </section>

    {#if activeTab === "overview"}
      <MetricCards cards={[
        { label: "Structures", value: payload.provenance.structures_analyzed },
        { label: "Atoms", value: payload.provenance.atoms_analyzed },
        { label: "Energy MAE", value: metricValue(payload.energy?.metrics, "MAE/atom"), unit: payload.units?.energy_per_atom },
        { label: "Force MAE", value: metricValue(payload.forces?.metrics, "per-component MAE"), unit: payload.units?.force },
        { label: "Stress MAE", value: metricValue(payload.stress?.metrics, "per-component MAE"), unit: payload.units?.stress },
        { label: "Numerical health", value: (payload.numerical_health?.nan_inf_predicted_forces ?? 0) === 0 ? "Healthy" : "Needs attention" },
      ]} />
      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Ranked diagnosis</p><h2>Start with these findings</h2></div><p>Findings are generated by the Python analysis and link directly to the relevant diagnostic view.</p></div>
        <div class="findings">
          {#each payload.findings ?? [] as finding, index}
            <button class="finding {finding.severity}" onclick={() => activateFinding(finding.tab, finding.target)}>
              <span class="finding-rank">{index + 1}</span>
              <span><strong>{finding.title}</strong><small>{finding.detail}</small></span>
              <span class="finding-target">{finding.tab}</span>
            </button>
          {/each}
        </div>
      </section>
      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Dataset and numerical health</p><h2>Interactive breakdowns</h2></div><p>Use subset groups and minimum-neighbor distance to expose domain and geometry-dependent errors.</p></div>
        <div class="bar-grid">
          <DiagnosticBars title="Dataset subset" rows={(payload.subsets?.rows ?? []) as Record<string, unknown>[]} labelKey="subset" maeKey="energy_mae_per_atom" biasKey="force_mae" maeLabel="Energy MAE/atom" biasLabel="Force MAE" colors={barColors} onselect={activateSubset} />
          <DiagnosticBars title="Minimum-neighbor distance" rows={payload.numerical_health?.min_distance_buckets ?? []} labelKey="label" maeKey="force_mae" biasKey="" maeLabel="Force MAE" colors={barColors} onselect={selectDistanceBucket} />
        </div>
      </section>
    {:else if activeData}
      <MetricsTable rows={tabMetrics} unit={tabMetricsUnit} firstHeader={tabMetricsHeader} />
      <section class="section-card">
        <div class="section-heading">
          <div><p class="eyebrow">{activeTab} diagnosis</p><h2>{activeData.label}</h2></div>
          <div class="view-controls">
            <p>{activeData.points.length} records match the active filters. Select a point or density bin to inspect it.</p>
          </div>
        </div>
        {#if activeTab === "forces" && payload.forces?.auto_note}<p class="auto-note">{payload.forces.auto_note.replaceAll("**", "")}</p>{/if}
        {#key `${activeTab}-${forceView}-${subset}-${species}`}
          <ScatterPair data={activeData} plotKey={`${activeTab}-${forceView}-${subset}-${species}`} onselect={selectRecords}>
            {#snippet controls()}
              {#if activeTab === "forces"}
                <label>Force view<select bind:value={forceView}>{#each ["Magnitude", "All components", "X component", "Y component", "Z component"] as value}<option>{value}</option>{/each}</select></label>
              {/if}
            {/snippet}
          </ScatterPair>
        {/key}
      </section>

      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Error breakdowns</p><h2>Where errors concentrate</h2></div><p>Select a bar to inspect records in that range or species.</p></div>
        {#key activeTab}
          <div class="bar-grid">
            {#if activeTab === "energy"}
              {@const energyByReference = energyBucketX === "reference"}
              <div class="full-span">
                <DiagnosticBars
                  title=""
                  xLabel={energyByReference ? "Reference energy bucket" : "Structure-size bucket"}
                  rows={(energyByReference ? payload.energy?.reference_buckets : payload.energy?.structure_size_buckets) ?? []}
                  labelKey="label" maeKey="mae_per_atom" biasKey="bias" maeLabel="MAE" biasLabel="Signed bias"
                  yLabel="Energy error per atom" unit={payload.units?.energy_per_atom} colors={barColors}
                  onselect={(row) => selectBar(row, energyByReference ? "Energy bucket" : "Size bucket")}
                >
                  {#snippet controls()}
                    <label>X axis<select bind:value={energyBucketX}>
                      <option value="reference">Reference energy</option>
                      <option value="size">Structure size</option>
                    </select></label>
                  {/snippet}
                </DiagnosticBars>
              </div>
              <div class="full-span">
                <SpeciesPeriodicTable title="Per-species energy error" rows={energySpecies} unit={payload.units?.energy_per_atom} onselect={selectEnergySpecies} />
              </div>
            {:else if activeTab === "forces"}
              <div class="full-span">
                <DiagnosticBars title="" xLabel="Reference magnitude" rows={forceBuckets as unknown as Record<string, unknown>[]} labelKey="label" maeKey="mae" biasKey={forceQtyMeta.signed ? "bias" : ""} maeLabel="MAE" biasLabel="Signed bias" yLabel={forceQtyMeta.unit === "deg" ? "Angle" : "Force error"} unit={forceQtyMeta.unit === "deg" ? "deg" : payload.units?.force} colors={barColors} onselect={(row) => selectBar(row, "Force bucket")}>
                  {#snippet controls()}
                    <label>Quantity<select bind:value={forceQuantity}>{#each FORCE_QUANTITIES as q}<option value={q.value}>{q.label}</option>{/each}</select></label>
                    <label>Buckets<select bind:value={forceBucketCount}>{#each [4, 6, 8, 10, 12, 16, 20] as value}<option {value}>{value}</option>{/each}</select></label>
                    <label>Color<select bind:value={barPalette}>{#each categoricalPalettes as palette}<option value={palette.value}>{palette.label}</option>{/each}</select></label>
                  {/snippet}
                </DiagnosticBars>
              </div>
              <div class="full-span">
                <SpeciesPeriodicTable rows={speciesRows} unit={payload.units?.force} onselect={(row) => selectBar(row, "Species")} />
              </div>
            {:else}
              <DiagnosticBars title="" xLabel="Stress tensor component" rows={payload.stress?.component_rows ?? []} labelKey="component" maeKey="mae" biasKey="bias" yLabel="Stress error" unit={payload.units?.stress} colors={barColors} onselect={(row) => selectBar(row, "Stress component")} />
            {/if}
          </div>
        {/key}
      </section>

      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Outliers</p><h2>Highest absolute residuals</h2></div><p>Sorted by absolute residual after global filters.</p></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Structure</th><th>Atom</th><th>Species</th><th>Component</th><th>Reference</th><th>Residual</th></tr></thead>
            <tbody>
              {#each sortedOutliers as record}
                <tr onclick={() => selectRecords("Selected outlier", [record])}>
                  <td>{record.structure}</td><td>{record.atom ?? "—"}</td><td>{record.species ?? "—"}</td><td>{record.component ?? "—"}</td><td>{formatMetric(record.reference)}</td><td>{formatMetric(record.residual)}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>
    {/if}
  {:else}
    <section class="empty"><p class="eyebrow">Three-stage workflow</p><ol><li><code>misfit-predict</code> evaluates the model.</li><li><code>misfit-analyze</code> creates the payload.</li><li>The dashboard guides diagnosis.</li></ol></section>
  {/if}
</main>

{#if payload && inspectorRecords.length}
  <Inspector {payload} title={inspectorTitle} records={inspectorRecords} onclose={closeInspector} />
{/if}

<footer><span>Developed by <a href="https://github.com/wengroup" rel="noreferrer" target="_blank">WenGroup</a></span></footer>
