<script lang="ts">
  import MetricCards from "./lib/MetricCards.svelte"
  import ScatterPair from "./lib/ScatterPair.svelte"
  import DiagnosticBars from "./lib/DiagnosticBars.svelte"
  import SpeciesPeriodicTable from "./lib/SpeciesPeriodicTable.svelte"
  import Inspector from "./lib/Inspector.svelte"
  import {
    availableSpecies,
    availableSubsets,
    forceMagnitudeBuckets,
    plotData,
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
  let activeTab: DashboardTab = $state("overview")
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
  const speciesRows = $derived((payload?.species?.rows ?? []) as Record<string, unknown>[])
  let forceBucketCount = $state(8)
  let barPalette = $state(categoricalPalettes[0].value)
  const forceBuckets = $derived(
    payload ? forceMagnitudeBuckets(payload, forceBucketCount, subset, species) : [],
  )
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

  function cardsFor(tab: DashboardTab) {
    if (!payload) return []
    if (tab === "energy") {
      return (payload.energy?.metrics ?? []).map((metric) => ({ label: metric.name, value: metric.value, unit: metric.unit ?? undefined }))
    }
    if (tab === "forces") {
      return (payload.forces?.metrics ?? []).map((metric) => ({ label: metric.name, value: metric.value, unit: metric.unit ?? undefined }))
    }

    return (payload.stress?.metrics ?? []).map((metric) => ({ label: metric.name, value: metric.value, unit: metric.unit ?? undefined }))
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
      <MetricCards cards={cardsFor(activeTab)} />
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
              <DiagnosticBars title="Reference-energy bucket" rows={payload.energy?.reference_buckets ?? []} labelKey="label" maeKey="mae_per_atom" biasKey="bias" yLabel="Energy error per atom" unit={payload.units?.energy_per_atom} colors={barColors} onselect={(row) => selectBar(row, "Energy bucket")} />
              <DiagnosticBars title="Structure-size bucket" rows={payload.energy?.structure_size_buckets ?? []} labelKey="label" maeKey="mae_per_atom" biasKey="bias" yLabel="Energy error per atom" unit={payload.units?.energy_per_atom} colors={barColors} onselect={(row) => selectBar(row, "Size bucket")} />
            {:else if activeTab === "forces"}
              <div class="full-span">
                <DiagnosticBars title="Error by reference-force magnitude" xLabel="Reference-force magnitude" rows={forceBuckets as unknown as Record<string, unknown>[]} labelKey="label" maeKey="mae" biasKey="mag_bias" maeLabel="MAE" biasLabel="Signed bias" yLabel="Force error" unit={payload.units?.force} colors={barColors} onselect={(row) => selectBar(row, "Force bucket")}>
                  {#snippet controls()}
                    <label>Buckets<select bind:value={forceBucketCount}>{#each [4, 6, 8, 10, 12, 16, 20] as value}<option {value}>{value}</option>{/each}</select></label>
                    <label>Color<select bind:value={barPalette}>{#each categoricalPalettes as palette}<option value={palette.value}>{palette.label}</option>{/each}</select></label>
                  {/snippet}
                </DiagnosticBars>
              </div>
              <div class="full-span">
                <SpeciesPeriodicTable rows={speciesRows} unit={payload.units?.force} onselect={(row) => selectBar(row, "Species")} />
              </div>
            {:else}
              <DiagnosticBars title="Stress tensor component" rows={payload.stress?.component_rows ?? []} labelKey="component" maeKey="mae" biasKey="bias" yLabel="Stress error" unit={payload.units?.stress} colors={barColors} onselect={(row) => selectBar(row, "Stress component")} />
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
