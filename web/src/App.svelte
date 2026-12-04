<script lang="ts">
  import { tick } from "svelte"
  import MetricCards from "./lib/MetricCards.svelte"
  import ScatterPair from "./lib/ScatterPair.svelte"
  import CorrelationScatter from "./lib/CorrelationScatter.svelte"
  import DataAudit from "./lib/DataAudit.svelte"
  import BucketScatterDetails from "./lib/BucketScatterDetails.svelte"
  import DistributionHistogram from "./lib/DistributionHistogram.svelte"
  import DiagnosticBars from "./lib/DiagnosticBars.svelte"
  import OutlierTable from "./lib/OutlierTable.svelte"
  import NumberSlider from "./lib/NumberSlider.svelte"
  import SelectControl from "./lib/SelectControl.svelte"
  import Filters from "./lib/Filters.svelte"
  import SpeciesPeriodicTable from "./lib/SpeciesPeriodicTable.svelte"
  import Inspector from "./lib/Inspector.svelte"
  import katex from "katex"
  import MetricsTable, { type MetricDef } from "./lib/MetricsTable.svelte"
  import {
    availableSpecies,
    availableSubsets,
    bucketPlotData,
    collinearForceComparison,
    correlationQuantities,
    correlationRecords,
    correlationScatter,
    energyMetricsRows,
    energySpeciesRows,
    energyErrorBuckets,
    forceSpeciesRows,
    forceErrorBuckets,
    forceMetricsRows,
    plotData,
    residualData,
    stressMetricsRows,
    type ForceBinBy,
    type BucketStrategy,
    type NumericalRangeFilter
  } from "./lib/adapters"
  import type { DashboardRecord } from "./lib/records"
  import { categoricalPalettes } from "./lib/colorSchemes"
  import {
    hasEnergyPredictions,
    hasForcePredictions,
    hasMagneticForcePredictions,
    hasStressPredictions,
    loadDemoPayload,
    readPayload,
    type AnalysisPayload,
    type DashboardTab,
  } from "./lib/payload"
  import {
    ENERGY,
    FORCE_REFERENCE_MAGNITUDE_TEX,
    FORCE_QUANTITIES,
    FORCE_RESIDUAL_QUANTITIES,
    FORCE_METRIC_ROW_TEX,
    FORCE_OUTLIER_QUANTITIES,
    FORCE_VIEWS,
    outlierColumns,
    type ForceQuantity,
    type ForceView,
    type PropertyTab,
  } from "./lib/propertyPresentation"
  import type { OutlierTableKey } from "./lib/outliers"
  import {
    availableReferenceQuantities,
    referenceRecords,
    referenceUnit
  } from "./lib/dataAuditAdapters"

  const baseUrl = import.meta.env.BASE_URL

  let payload = $state<AnalysisPayload | null>(null)
  let error = $state("")
  let loadedFile = $state("")
  let loading = $state(false)
  let dragging = $state(false)
  let bannerDismissed = $state(false)
  let activeTab = $state<DashboardTab>("overview")
  let detailTab = $state<PropertyTab | null>(null)
  let subset = $state("")
  let species = $state("")
  let rangeQuantity = $state("")
  let rangeLower = $state(0)
  let rangeUpper = $state(0)
  let initializedRangeKey = $state("")
  let filtering = $state(false)
  let filterRequest = 0
  let forceView: ForceView = $state("Magnitude")
  let outlierField = $state(FORCE_OUTLIER_QUANTITIES[0].value)
  let outlierRowCount = $state(10)
  // Per-tab correlation scatter (explore any two of the tab's quantities against each other).
  let correlationX = $state("")
  let correlationY = $state("")
  let outlierScope = $state<"all" | "structure">("all")
  let inspectorTitle = $state("")
  let inspectorRecords: DashboardRecord[] = $state([])
  let outlierColumnOrders = $state<Record<OutlierTableKey, string[]>>({
    energy: [],
    forces: [],
    stress: [],
    data: [],
    data_structure: [],
    data_stress: [],
    magnetic_forces: [],
  })

  const ENERGY_BIN_OPTIONS = [
    { value: "reference", label: "Reference atomic energy", tex: ENERGY.referenceSelectTex },
    { value: "size", label: "Structure size" },
  ] as const
  const OUTLIER_SCOPE_OPTIONS = [
    { value: "all", label: "Per atom" },
    { value: "structure", label: "Per structure" },
  ] as const

  const subsets = $derived(payload ? availableSubsets(payload) : [])
  const speciesOptions = $derived(payload ? availableSpecies(payload) : [])
  const stressAvailable = $derived(payload?.stress?.available === true)
  const energyPredictionsAvailable = $derived(
    payload ? hasEnergyPredictions(payload) : false
  )
  const forcePredictionsAvailable = $derived(
    payload ? hasForcePredictions(payload) : false
  )
  const stressPredictionsAvailable = $derived(
    payload ? hasStressPredictions(payload) : false
  )
  const magneticAvailable = $derived(
    payload ? hasMagneticForcePredictions(payload) : false
  )
  const tabUnavailableReason = $derived.by(() => {
    const reasons: Partial<Record<DashboardTab, string>> = {}
    if (!energyPredictionsAvailable) reasons.energy = "No predictions"
    if (!forcePredictionsAvailable) reasons.forces = "No predictions"
    if (!stressAvailable) reasons.stress = "No references"
    else if (!stressPredictionsAvailable) reasons.stress = "No predictions"

    return reasons
  })
  const dashboardTabs = $derived(
    [
      { value: "overview", label: "Overview" },
      { value: "data", label: "Data audit" },
      { value: "energy", label: "Energy" },
      { value: "forces", label: "Forces" },
      { value: "stress", label: "Stress" },
      ...(magneticAvailable ? [{ value: "magnetic_forces", label: "Magnetic forces" }] : []),
    ] as { value: DashboardTab; label: string }[],
  )
  // Magnetic forces share the forces pipeline. When that tab is active, remap the payload so
  // every force adapter/component reads the magnetic_forces section and its unit unchanged,
  // and route the force-only code paths through `forceTab` ("forces").
  const collinear = $derived(
    payload && activeTab === "magnetic_forces" ? collinearForceComparison(payload, subset, species) : null,
  )
  const forceLike = $derived(activeTab === "forces" || (activeTab === "magnetic_forces" && !collinear))
  const forceTab = $derived<PropertyTab>(activeTab === "magnetic_forces" ? "forces" : (activeTab as PropertyTab))
  const forcePayload = $derived(
    collinear ? null : payload && activeTab === "magnetic_forces"
      ? ({ ...payload, forces: payload.magnetic_forces, units: { ...payload.units, force: payload.units?.magnetic_force } } as AnalysisPayload)
      : payload,
  )
  const tabLabel = $derived(activeTab.replace("_", " "))
  // Correlation scatter uses the same (possibly remapped) force-shaped payload and tab as the
  // rest of the panel, so magnetic forces reuse the force quantities with the right unit.
  const correlationList = $derived(
    forcePayload && forceLike
      ? correlationQuantities(forcePayload, "forces")
      : payload && (activeTab === "energy" || activeTab === "stress")
        ? correlationQuantities(payload, activeTab)
        : [],
  )
  const correlationOptions = $derived(correlationList.map((item) => ({ value: item.value, label: item.label, tex: item.tex, group: item.group })))
  const dataRangeQuantities = $derived(
    payload && activeTab === "data" ? availableReferenceQuantities(payload) : []
  )
  const dataRangeOptions = $derived(
    dataRangeQuantities.map((item) => ({
      value: item.value,
      label: item.label,
      tex: item.tex,
      group: item.domain
    }))
  )
  const rangeOptions = $derived(activeTab === "data" ? dataRangeOptions : correlationOptions)
  const selectedDataRangeQuantity = $derived(
    dataRangeQuantities.find((item) => item.value === rangeQuantity)
  )
  const selectedCorrelationRangeQuantity = $derived(
    correlationList.find((item) => item.value === rangeQuantity)
  )
  const selectedRangeQuantity = $derived(
    activeTab === "data" ? selectedDataRangeQuantity : selectedCorrelationRangeQuantity
  )
  const rangeSourceRecords = $derived.by(() => {
    if (!selectedRangeQuantity) return []
    if (payload && activeTab === "data" && selectedDataRangeQuantity) {
      return referenceRecords(payload, selectedDataRangeQuantity.base, "", "")
    }
    if (forcePayload && forceLike) {
      return correlationRecords(forcePayload, "forces", "", "")
    }
    if (payload && (activeTab === "energy" || activeTab === "stress")) {
      return correlationRecords(payload, activeTab, "", "")
    }

    return []
  })
  const rangeDomain = $derived.by(() => {
    if (!selectedRangeQuantity) return null
    let min = Infinity
    let max = -Infinity
    for (const record of rangeSourceRecords) {
      const value = record[selectedRangeQuantity.valueKey]
      if (typeof value !== "number" || !Number.isFinite(value)) continue
      if (value < min) min = value
      if (value > max) max = value
    }
    if (!Number.isFinite(min) || !Number.isFinite(max)) return null

    return { min, max }
  })
  const rangeMin = $derived(rangeDomain?.min ?? NaN)
  const rangeMax = $derived(rangeDomain?.max ?? NaN)
  const rangeStep = $derived.by(() => {
    if (!rangeDomain) return 1
    if (
      selectedRangeQuantity?.value === "n_atoms" ||
      (selectedRangeQuantity &&
        "integer" in selectedRangeQuantity &&
        selectedRangeQuantity.integer)
    ) {
      return 1
    }
    const span = rangeDomain.max - rangeDomain.min

    return span > 0 ? span / 200 : Math.max(Math.abs(rangeDomain.min) / 200, 1e-6)
  })
  const rangeUnit = $derived(
    payload && activeTab === "data" && selectedDataRangeQuantity
      ? referenceUnit(payload, selectedDataRangeQuantity)
      : selectedRangeQuantity?.unit
  )
  $effect(() => {
    if (rangeQuantity && !selectedRangeQuantity) rangeQuantity = ""
  })
  $effect(() => {
    if (activeTab !== "overview" && activeTab !== "data" && tabUnavailableReason[activeTab]) {
      activeTab = "data"
      detailTab = null
      closeInspector()
    }
  })
  $effect(() => {
    if (!rangeQuantity) initializedRangeKey = ""
  })
  $effect(() => {
    const key = `${activeTab}:${rangeQuantity}:${rangeMin}:${rangeMax}`
    if (!rangeDomain || key === initializedRangeKey) return
    rangeLower = rangeDomain.min
    rangeUpper = rangeDomain.max
    initializedRangeKey = key
  })
  const numericalRange = $derived<NumericalRangeFilter | undefined>(
    selectedRangeQuantity && rangeDomain
      ? {
          valueKey: selectedRangeQuantity.valueKey,
          min: rangeLower,
          max: rangeUpper
        }
      : undefined
  )
  const rangePlotKey = $derived(`${rangeQuantity}-${rangeLower}-${rangeUpper}`)

  const nextFrame = () => new Promise<void>((resolve) => requestAnimationFrame(() => resolve()))

  async function applyRangeFilter(lower: number, upper: number) {
    const request = ++filterRequest
    filtering = true
    await tick()
    await nextFrame()
    if (request !== filterRequest) return
    rangeLower = lower
    rangeUpper = upper
    await tick()
    await nextFrame()
    if (request === filterRequest) filtering = false
  }
  // The prediction tabs (energy/forces/stress/magnetic_forces) pair reference with
  // prediction; "overview" and the reference-only "data" tab have no parity data.
  const activeData = $derived(
    forcePayload && forceLike
      ? plotData(forcePayload, "forces", forceView, subset, species, numericalRange)
      : payload && (activeTab === "energy" || activeTab === "stress")
        ? plotData(payload, activeTab, forceView, subset, species, numericalRange)
        : null
  )
  const correlationXQ = $derived(correlationList.find((item) => item.value === correlationX) ?? correlationList[0])
  const correlationYQ = $derived(correlationList.find((item) => item.value === correlationY) ?? correlationList[0])
  const correlationDataPoints = $derived(
    forcePayload && forceLike
      ? correlationRecords(forcePayload, "forces", subset, species, numericalRange)
      : payload && (activeTab === "energy" || activeTab === "stress")
        ? correlationRecords(payload, activeTab, subset, species, numericalRange)
        : []
  )
  const correlationData = $derived(
    correlationXQ && correlationYQ ? correlationScatter(correlationDataPoints, correlationXQ, correlationYQ) : null,
  )
  $effect(() => {
    if (!correlationList.length) return
    if (!correlationList.some((item) => item.value === correlationX)) correlationX = correlationList[0].value
    if (!correlationList.some((item) => item.value === correlationY)) {
      // Default Y to the error/residual quantity so the first view shows error-vs-value.
      const fallback = correlationList.find((item) => /residual/.test(item.value)) ?? correlationList[correlationList.length > 1 ? 1 : 0]
      correlationY = fallback.value
    }
  })
  const sortedOutliers = $derived.by(() => {
    if (!forcePayload || activeTab === "overview" || activeTab === "data") return []
    if (!forceLike) {
      return (activeData?.points ?? [])
        .toSorted((left, right) => Math.abs(right.residual) - Math.abs(left.residual))
        .slice(0, outlierRowCount)
    }
    // Force outliers are independent of the parity view's quantity: build a stable
    // one-row-per-atom list (every decomposition field present) and rank by the absolute
    // value of the separately-selected error quantity.
    const magnitude = (value: unknown) => Math.abs(typeof value === "number" ? value : NaN) || 0
    const ranked = plotData(
      forcePayload,
      "forces",
      "Magnitude",
      subset,
      species,
      numericalRange
    ).points.toSorted(
      (left, right) => magnitude(right[outlierField]) - magnitude(left[outlierField]),
    )
    // Optionally keep only the worst-ranked atom of each configuration. De-duplicate before
    // slicing so the top N covers N distinct structures rather than N rows.
    const seen = new Set<unknown>()
    const limited = ranked.filter((record) => {
      if (outlierScope !== "structure") return true
      if (seen.has(record.structure)) return false
      seen.add(record.structure)

      return true
    })

    return limited.slice(0, outlierRowCount)
  })
  const activeOutlierColumns = $derived(
    activeTab === "overview" || activeTab === "data" ? [] : outlierColumns(activeTab, subsets.length > 0),
  )
  let forceSpeciesQuantity = $state<ForceQuantity>("magnitude")
  const speciesRows = $derived(
    forcePayload && forceLike
      ? (forceSpeciesRows(
          forcePayload,
          subset,
          species,
          forceSpeciesQuantity,
          numericalRange
        ) as unknown as Record<string, unknown>[])
      : [],
  )
  const forceSpeciesMeta = $derived(
    FORCE_QUANTITIES.find((quantity) => quantity.value === forceSpeciesQuantity) ?? FORCE_QUANTITIES[0],
  )
  const forceSpeciesUnit = $derived(
    forceSpeciesMeta.unit === "deg" ? "deg" : forcePayload?.units?.force,
  )
  // The periodic table's signed-error MBE is only meaningful for signed quantities; drop it
  // for non-negative ones (perpendicular error, angle), matching the breakdown bars.
  const forceSpeciesMetricOptions = $derived([
    { value: "mae", label: "MAE" },
    { value: "rmse", label: "RMSE" },
    ...(forceSpeciesMeta.signed ? [{ value: "mbe", label: "MBE", diverging: true }] : []),
    { value: "count", label: "Count", log: true, unitless: true },
  ])
  let forceBucketCount = $state(8)
  let forceQuantity = $state<ForceQuantity>("magnitude")
  let forceHistogramQuantity = $state<ForceQuantity>("components")
  let forceBucketX = $state<ForceBinBy>("magnitude")
  let barPalette = $state(categoricalPalettes[0].value)
  // Minimum-neighbor distance is only present when the payload was generated with an
  // r_cut, so only offer it as a binning dimension when the data actually has it.
  const forceHasDistance = $derived(
    forcePayload?.forces?.plots?.min_distances?.some((value) => typeof value === "number" && Number.isFinite(value)) ?? false,
  )
  // Fall back to magnitude binning if the loaded payload has no distance data, so the
  // selector can't stay stuck on a "distance" option that is no longer offered.
  $effect(() => {
    if (!forceHasDistance && forceBucketX === "distance") forceBucketX = "magnitude"
  })
  let energyBucketX = $state<"reference" | "size">("reference")
  let energyBucketCount = $state(8)
  let detailBucketCount = $state(2)
  let detailBucketStrategy = $state<BucketStrategy>("width")
  const energyBuckets = $derived(
    payload && activeTab === "energy"
      ? energyErrorBuckets(
          payload,
          energyBucketCount,
          energyBucketX,
          subset,
          species,
          numericalRange
        )
      : []
  )
  const energySpecies = $derived(
    payload && activeTab === "energy"
      ? (energySpeciesRows(payload, subset, species, numericalRange) as unknown as Record<
          string,
          unknown
        >[])
      : []
  )
  const tabMetrics = $derived(
    !payload || activeTab === "overview" || activeTab === "data"
      ? []
      : activeTab === "energy"
        ? energyMetricsRows(payload, subset, species, numericalRange)
        : forceLike && forcePayload
          ? forceMetricsRows(forcePayload, subset, species, numericalRange)
          : stressMetricsRows(payload, subset, species, numericalRange)
  )
  const tabMetricsUnit = $derived(
    activeTab === "energy" ? payload?.units?.energy_per_atom : forceLike ? forcePayload?.units?.force : payload?.units?.stress,
  )
  const tabMetricsHeader = $derived(forceLike ? "Quantity" : activeTab === "stress" ? "Component" : "")
  // Definitions for the row labels in the metrics table, shown on hover. Keyed by the
  // row label produced by the *MetricsRows adapters; scoped per tab so context-dependent
  // labels (e.g. "All components") get the right meaning.
  //
  // Two kinds of rows:
  //  • "Observable" rows define the quantity y being compared; the columns then form
  //    yᵢ − ŷᵢ (predicted − reference) and aggregate it.
  //  • "Directional" force rows (ΔF∥, ΔF⊥, θ) define the per-sample error Δyᵢ directly.
  // ΔF is the force-error vector and F̂_ref the unit reference force, reused across rows.
  const FORCE_ERR_LEGEND = String.raw`\Delta\mathbf{F} = \mathbf{F}_{\text{pred}} - \mathbf{F}_{\text{ref}}, \quad \hat{\mathbf{F}}_{\text{ref}} = \mathbf{F}_{\text{ref}} / \lVert \mathbf{F}_{\text{ref}} \rVert`
  // Schematic of the force-error decomposition relative to the reference-force
  // direction, shared by the directional-error tooltips: the error vector ΔF splits
  // into parallel and perpendicular parts, and θ is the angle between
  // the predicted and reference force vectors.
  const FORCE_DECOMP_SVG = `<svg viewBox="0 0 240 150" xmlns="http://www.w3.org/2000/svg" font-family="inherit">
    <g stroke-linecap="round" stroke-linejoin="round" fill="none">
      <!-- F_ref / F_pred / e are arrows (open chevron heads drawn as polylines so they
           render in every tooltip — shared SVG markers collide on a duplicated id). -->
      <line x1="30" y1="118" x2="180" y2="118" stroke="#6cc9a8" stroke-width="2"/>
      <polyline points="171.7,114.6 180,118 171.7,121.4" stroke="#6cc9a8" stroke-width="1.6"/>
      <line x1="30" y1="118" x2="205" y2="48" stroke="#f0a868" stroke-width="2"/>
      <polyline points="196.0,48.0 205,48 198.5,54.2" stroke="#f0a868" stroke-width="1.6"/>
      <line x1="180" y1="118" x2="205" y2="48" stroke="#7fb0e0" stroke-width="1.6" stroke-dasharray="4 3"/>
      <polyline points="199.0,54.7 205,48 205.4,57.0" stroke="#7fb0e0" stroke-width="1.6"/>
      <!-- parallel / perpendicular components: plain colored lines, no heads -->
      <line x1="180" y1="118" x2="205" y2="118" stroke="#e88a9a" stroke-width="1.8"/>
      <line x1="205" y1="118" x2="205" y2="48" stroke="#b89ae0" stroke-width="1.8"/>
      <path d="M62,118 A32,32 0 0,0 59.7,106.1" stroke="#c4cec8" stroke-width="1"/>
    </g>
    <g font-size="11" font-style="italic">
      <text x="92" y="135" fill="#6cc9a8">F<tspan font-size="8" dy="2" font-style="normal">ref</tspan></text>
      <text x="118" y="58" fill="#f0a868">F<tspan font-size="8" dy="2" font-style="normal">pred</tspan></text>
      <text x="176" y="86" fill="#7fb0e0">ΔF</text>
      <text x="182" y="135" fill="#e88a9a">ΔF<tspan font-size="8" dy="2" font-style="normal">∥</tspan></text>
      <text x="210" y="88" fill="#b89ae0">ΔF<tspan font-size="8" dy="2" font-style="normal">⊥</tspan></text>
      <text x="67" y="112" fill="#c4cec8" font-style="normal">θ</text>
    </g>
  </svg>`
  const FORCE_ROW_DEFS: Record<string, MetricDef> = {
    Magnitude: {
      text: "Quantity compared: the force magnitude.",
      tex: String.raw`y = \lVert \mathbf{F} \rVert`,
      labelTex: FORCE_METRIC_ROW_TEX.Magnitude,
    },
    "All components": {
      text: "Quantity compared: a Cartesian force component, pooled over x, y, z of every atom.",
      tex: String.raw`y = F_\alpha, \quad \alpha \in \{x, y, z\}`,
      labelTex: FORCE_METRIC_ROW_TEX["All components"],
    },
    Fx: { text: "Quantity compared: the x-component of the force.", tex: String.raw`y = F_x`, labelTex: FORCE_METRIC_ROW_TEX.Fx },
    Fy: { text: "Quantity compared: the y-component of the force.", tex: String.raw`y = F_y`, labelTex: FORCE_METRIC_ROW_TEX.Fy },
    Fz: { text: "Quantity compared: the z-component of the force.", tex: String.raw`y = F_z`, labelTex: FORCE_METRIC_ROW_TEX.Fz },
    Parallel: {
      text: "Signed force-error component along the reference-force direction. This quantity is already the per-sample error Δy.",
      tex: String.raw`\Delta y = \Delta F_{\parallel} = \Delta\mathbf{F} \cdot \hat{\mathbf{F}}_{\text{ref}}`,
      labelTex: FORCE_METRIC_ROW_TEX.Parallel,
      legend: FORCE_ERR_LEGEND,
      diagram: FORCE_DECOMP_SVG,
    },
    Perpendicular: {
      text: "Magnitude of the force-error component perpendicular to the reference-force direction. This quantity is already a non-negative per-sample error, so MAE is its mean, RMSE is its root-mean-square, and MBE is omitted.",
      tex: String.raw`\Delta y = \Delta F_{\perp} = \bigl\lVert \Delta\mathbf{F} - (\Delta\mathbf{F} \cdot \hat{\mathbf{F}}_{\text{ref}})\,\hat{\mathbf{F}}_{\text{ref}} \bigr\rVert`,
      labelTex: FORCE_METRIC_ROW_TEX.Perpendicular,
      legend: FORCE_ERR_LEGEND,
      diagram: FORCE_DECOMP_SVG,
    },
    Angle: {
      text: "Angle between the predicted and reference force vectors. This quantity is already a non-negative per-sample angular error, so MAE is its mean, RMSE is its root-mean-square, and MBE is omitted. Computed only where ‖F_ref‖ > 0.1.",
      tex: String.raw`\Delta y = \theta = \arccos\!\left( \frac{\mathbf{F}_{\text{pred}} \cdot \mathbf{F}_{\text{ref}}}{\lVert \mathbf{F}_{\text{pred}} \rVert \, \lVert \mathbf{F}_{\text{ref}} \rVert} \right)`,
      labelTex: FORCE_METRIC_ROW_TEX.Angle,
      diagram: FORCE_DECOMP_SVG,
    },
  }
  const STRESS_ROW_DEFS: Record<string, MetricDef> = {
    "All components": {
      text: "Quantity compared: a stress-tensor component, pooled over all components and structures.",
      tex: String.raw`y = \sigma_{ij}`,
    },
  }
  const ENERGY_ROW_DEFS: Record<string, MetricDef> = {
    "Per atom": {
      text: "Quantity compared: atomic energy — total energy divided by the number of atoms.",
      tex: String.raw`E_a = E / N_{\text{atoms}}`,
      labelTex: ENERGY.tex,
    },
  }
  const tabMetricsDefs = $derived(
    forceLike ? FORCE_ROW_DEFS : activeTab === "stress" ? STRESS_ROW_DEFS : ENERGY_ROW_DEFS,
  )
  const forceBuckets = $derived(
    forcePayload
      ? forceErrorBuckets(
          forcePayload,
          forceBucketCount,
          subset,
          species,
          forceQuantity,
          forceBucketX,
          numericalRange
        )
      : []
  )
  // Per-component stress error bars reuse the same client-side rows as the metrics
  // table, minus the pooled "All components" row.
  const stressBars = $derived(
    payload && activeTab === "stress"
      ? (stressMetricsRows(payload, subset, species, numericalRange).filter(
          (row) => row.label !== "All components"
        ) as unknown as Record<string, unknown>[])
      : [],
  )
  const overviewEnergyMetrics = $derived(payload ? energyMetricsRows(payload, subset, species) : [])
  const overviewForceMetrics = $derived(payload ? forceMetricsRows(payload, subset, species) : [])
  const overviewStressMetrics = $derived(payload ? stressMetricsRows(payload, subset, species) : [])
  const overviewEnergyData = $derived(payload ? plotData(payload, "energy", forceView, subset, species) : null)
  const overviewForceData = $derived(payload ? plotData(payload, "forces", "Magnitude", subset, species) : null)
  const forceQtyMeta = $derived(FORCE_QUANTITIES.find((q) => q.value === forceQuantity) ?? FORCE_QUANTITIES[0])
  const histogramData = $derived(
    forcePayload && activeTab !== "overview" && activeTab !== "data"
      ? residualData(
          forcePayload,
          forceTab,
          forceHistogramQuantity,
          subset,
          species,
          numericalRange
        )
      : null,
  )
  // Shared categorical palette applied to every bar chart in the dashboard.
  const barColors = $derived(
    categoricalPalettes.find((palette) => palette.value === barPalette)?.colors ?? [],
  )
  const detailGroups = $derived.by(() => {
    if (!forcePayload || !detailTab) return []
    const data = plotData(forcePayload, forceTab, forceView, subset, species, numericalRange)
    // Every tab buckets on the per-point reference value (reference energy / force / stress).
    return bucketPlotData(data, detailBucketCount, (point) => point.reference, detailBucketStrategy)
  })
  // Detail-view subtitle. For forces the compared quantity is typeset as math (e.g. F_x,
  // ‖F‖) rather than the raw view name, so it returns HTML rendered with {@html}.
  const detailDescription = $derived.by(() => {
    if (!detailTab) return ""
    if (detailTab === "energy") return "Each pair shows structures within one reference atomic-energy bucket."
    if (detailTab === "stress") return "Each pair shows stress components within one reference-stress bucket."
    const tex = FORCE_VIEWS.find((view) => view.value === forceView)?.tex ?? ""
    const quantity = katex.renderToString(tex, { displayMode: false, throwOnError: false })

    return `Each pair shows ${quantity} values within one bucket of the selected reference quantity.`
  })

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
      error = caught instanceof Error ? caught.message : "Could not read the analysis results."
    } finally {
      loading = false
    }
  }

  async function loadDemo() {
    loading = true
    error = ""
    try {
      setPayload(await loadDemoPayload(), "Demo Data")
    } catch (caught) {
      error = caught instanceof Error ? caught.message : "Could not load the example analysis."
    } finally {
      loading = false
    }
  }

  function setPayload(next: AnalysisPayload, name: string) {
    payload = next
    loadedFile = name
    activeTab = "overview"
    detailTab = null
    subset = ""
    species = ""
    rangeQuantity = ""
    closeInspector()
  }

  function selectRecords(title: string, records: DashboardRecord[]) {
    inspectorTitle = title
    inspectorRecords = records
  }

  function activateFinding(tab: DashboardTab, target: Record<string, unknown>) {
    if (tabUnavailableReason[tab]) return
    if (tab === "magnetic_forces" && !magneticAvailable) return
    activeTab = tab
    detailTab = null
    if (target.kind === "species" && typeof target.value === "string") species = target.value
  }

  function metricFromRows(rows: { label: string; mae: number }[], label: string): number | null {
    return rows.find((row) => row.label === label)?.mae ?? null
  }

  // Clicking a tile in the force per-species periodic table inspects that species' atoms.
  function selectForceSpecies(row: Record<string, unknown>) {
    const symbol = String(row.symbol ?? "")
    const matching = (activeData?.points ?? []).filter((point) => point.species === symbol)
    selectRecords(`Species ${symbol}`, matching.slice(0, 30))
  }

  function selectEnergySpecies(row: Record<string, unknown>) {
    if (!payload) return
    const symbol = String(row.symbol ?? "")
    const points = plotData(payload, "energy", forceView, subset, symbol, numericalRange).points
      .toSorted((left, right) => Math.abs(right.residual) - Math.abs(left.residual))
      .slice(0, 30)
    selectRecords(`Structures containing ${symbol}`, points)
  }

  function closeInspector() {
    inspectorTitle = ""
    inspectorRecords = []
  }

</script>

<svelte:head><title>Misfit model error diagnosis</title></svelte:head>

<header>
  <a class="brand" href={baseUrl}>misfit</a>
  <span>Model Error Diagnostics</span>
  <a class="header-docs" href={`${baseUrl}docs/`} rel="noreferrer" target="_blank">Docs</a>
</header>

<main class:with-inspector={inspectorRecords.length > 0}>
  {#if !bannerDismissed}
    <div class="dev-banner" role="note">
      <span>Misfit is still under active development. Found a bug or have a suggestion? Please <a href="https://github.com/mjwen/misfit/issues" rel="noreferrer" target="_blank">open an issue</a> — we'd love your feedback.</span>
      <button type="button" class="dev-banner-close" aria-label="Dismiss banner" onclick={() => (bannerDismissed = true)}>✕</button>
    </div>
  {/if}
  <section class:compact={payload} class="hero">
    <div>
      <p class="eyebrow">{payload ? "Loaded analysis" : "Interactive analysis"}</p>
      <h1>{payload ? loadedFile : "Find where the model does not fit."}</h1>
      <p class="intro">
        {payload
          ? `${payload.provenance.structures_analyzed ?? "Unknown"} structures · ${payload.provenance.atoms_analyzed ?? "Unknown"} atoms`
          : "Open analysis results produced by Misfit to turn aggregate errors into actionable model-fitting diagnoses."}
      </p>
    </div>
    <div
      class:dragging
      class="hero-actions"
      aria-label="Analysis results file drop zone"
      ondragenter={() => (dragging = true)}
      ondragleave={() => (dragging = false)}
      ondragover={(event) => event.preventDefault()}
      ondrop={handleDrop}
      role="group"
    >
      <label class="upload">
        <span>{loading ? "Loading analysis…" : payload ? "Open different analysis" : "Open analysis results"}</span>
        <input accept=".json,application/json" onchange={handleFile} type="file" />
      </label>
      {#if !payload}<button class="demo-button" disabled={loading} onclick={loadDemo}>{loading ? "Loading…" : "Open example analysis"}</button>{/if}
      <small>or drop your analysis results here</small>
    </div>
  </section>

  {#if error}<p class="error">{error}</p>{/if}

  {#if payload}
    <section class="dashboard-controls">
      <nav class="tabs" aria-label="Dashboard sections">
        {#each dashboardTabs as tab}
          {@const unavailable = tabUnavailableReason[tab.value]}
          <button
            class:active={activeTab === tab.value}
            disabled={Boolean(unavailable)}
            onclick={() => { activeTab = tab.value as DashboardTab; detailTab = null; closeInspector() }}
          >
            {tab.label}
            {#if unavailable}<small>{unavailable}</small>{/if}
          </button>
        {/each}
      </nav>
    </section>

    {#if activeTab !== "overview"}
      <Filters
        bind:subset
        bind:species
        bind:rangeQuantity
        bind:rangeLower
        bind:rangeUpper
        {subsets}
        {speciesOptions}
        {rangeOptions}
        {rangeMin}
        {rangeMax}
        {rangeStep}
        {rangeUnit}
        {filtering}
        onRangeCommit={applyRangeFilter}
        context={tabLabel}
      />
    {/if}

    {#if detailTab}
      <BucketScatterDetails
        title={`${(detailTab[0].toUpperCase() + detailTab.slice(1)).replace("_", " ")} parity and residuals by bucket`}
        description={detailDescription}
        groups={detailGroups}
        plotKey={`${detailTab}-bucket-${subset}-${species}-${forceView}-${rangePlotKey}`}
        onback={() => { detailTab = null; closeInspector() }}
        onselect={selectRecords}
      >
        {#snippet controls()}
          {#if detailTab === "forces" || detailTab === "magnetic_forces"}
            <label>Quantity<SelectControl id="force-detail-view" bind:value={forceView} options={FORCE_VIEWS} /></label>
          {/if}
          <div class="field">
            <span class="field-label">Split<button type="button" class="help" aria-label="How buckets are split">?<span class="help-tip"><strong>Equal width</strong> divides the total reference-value range into equal intervals, so each bucket covers the same reference-range width. <strong>Equal count</strong> puts approximately the same number of records in each bucket, so the reference-range widths vary.</span></button></span>
            <SelectControl
              id="detail-bucket-strategy"
              ariaLabel="Bucket split strategy"
              bind:value={detailBucketStrategy}
              options={[
                { value: "width", label: "Equal width" },
                { value: "count", label: "Equal count" },
              ]}
            />
          </div>
        {/snippet}
        {#snippet trailingControls()}
          <NumberSlider label="Buckets" bind:value={detailBucketCount} min={1} max={20} />
        {/snippet}
      </BucketScatterDetails>
    {:else if activeTab === "overview"}
      <MetricCards cards={[
        { label: "Structures", value: payload.provenance.structures_analyzed, format: "integer" },
        { label: "Atoms", value: payload.provenance.atoms_analyzed, format: "integer" },
        { label: ENERGY.metricLabel, value: metricFromRows(overviewEnergyMetrics, "Per atom"), unit: payload.units?.energy_per_atom },
        { label: "Forces MAE", value: metricFromRows(overviewForceMetrics, "All components"), unit: payload.units?.force },
        { label: "Stress MAE", value: metricFromRows(overviewStressMetrics, "All components"), unit: payload.units?.stress },
        { label: "Numerical health", value: (payload.numerical_health?.nan_inf_predicted_forces ?? 0) === 0 ? "Healthy" : "Needs attention" },
      ]} />
      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Ranked diagnosis</p><h2>Start with these findings</h2></div></div>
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
    {:else if activeTab === "data"}
      <DataAudit
        {payload}
        {subset}
        {species}
        rangeFilter={numericalRange}
        rangeQuantity={selectedDataRangeQuantity}
        hasSubsets={subsets.length > 0}
        bind:orders={outlierColumnOrders}
        onselect={selectRecords}
      />
    {:else if collinear}
      <section class="section-card">
        <h2>Collinear magnetic forces</h2>
        {#if collinear.metrics.length}
          <MetricsTable rows={collinear.metrics} unit={collinear.data.unit} firstHeader="Quantity" />
        {/if}
        <ScatterPair data={collinear.data} plotKey={`collinear-${subset}-${species}`} onselect={selectRecords} />
      </section>
    {:else if activeData}
      {#if tabMetrics.length}
        <section class="section-card">
          <div class="section-heading">
            <div><p class="eyebrow">{tabLabel} metrics</p><h2>Metrics summary</h2></div>
          </div>
          <MetricsTable rows={tabMetrics} unit={tabMetricsUnit} firstHeader={tabMetricsHeader} rowDefs={tabMetricsDefs} />
        </section>
      {/if}
      <section class="section-card">
        <div class="section-heading">
          <div><p class="eyebrow">{tabLabel} diagnosis</p><h2>{@html activeData.labelHtml ?? activeData.label}</h2></div>
          <button class="detail-link" onclick={() => { detailTab = activeTab as PropertyTab; closeInspector() }}>
            Explore parity and residuals by bucket →
          </button>
        </div>
        {#if activeTab === "forces" && payload.forces?.auto_note}<p class="auto-note">{payload.forces.auto_note.replaceAll("**", "")}</p>{/if}
        {#key `${activeTab}-${forceView}-${subset}-${species}-${rangePlotKey}`}
          <ScatterPair data={activeData} plotKey={`${activeTab}-${forceView}-${subset}-${species}-${rangePlotKey}`} onselect={selectRecords}>
            {#snippet controls()}
              {#if forceLike}
                <label>Quantity<SelectControl id="force-view" bind:value={forceView} options={FORCE_VIEWS} /></label>
              {/if}
            {/snippet}
          </ScatterPair>
        {/key}
        {#if histogramData}
          <DistributionHistogram data={histogramData}>
            {#snippet controls()}
              {#if forceLike}
                <label>Quantity<SelectControl id="force-histogram-quantity" bind:value={forceHistogramQuantity} options={FORCE_RESIDUAL_QUANTITIES} /></label>
              {/if}
            {/snippet}
          </DistributionHistogram>
        {/if}
      </section>

      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Error breakdowns</p><h2>Where errors concentrate</h2></div></div>
        {#key activeTab}
          <div class="bar-grid">
            {#if activeTab === "energy"}
              {@const energyByReference = energyBucketX === "reference"}
              <div class="full-span">
                <DiagnosticBars
                  title="Error by bucket"
                  xLabel={energyByReference ? ENERGY.referenceAxisLabel : "Structure size"}
                  rows={energyBuckets as unknown as Record<string, unknown>[]}
                  labelKey="label" seriesDefs={[{ key: "mae", label: "MAE" }, { key: "rmse", label: "RMSE" }, { key: "mbe", label: "MBE" }]}
                  yLabel={ENERGY.axisLabel} unit={payload.units?.energy_per_atom} colors={barColors}
                >
                  {#snippet controls()}
                    <label>Bin by<SelectControl id="energy-bin-by" bind:value={energyBucketX} options={ENERGY_BIN_OPTIONS} /></label>
                    <NumberSlider label="Buckets" bind:value={energyBucketCount} min={8} max={20} />
                  {/snippet}
                </DiagnosticBars>
              </div>
              <div class="full-span">
                <SpeciesPeriodicTable title="Error by species" rows={energySpecies} unit={payload.units?.energy_per_atom} onselect={selectEnergySpecies} />
              </div>
            {:else if forceLike}
              <div class="full-span">
                <DiagnosticBars title="Error by bucket" xLabel={forceBucketX === "distance" ? "Min. neighbor distance" : "Reference ‖F‖"} rows={forceBuckets as unknown as Record<string, unknown>[]} labelKey="label" seriesDefs={[{ key: "mae", label: "MAE" }, { key: "rmse", label: "RMSE" }, ...(forceQtyMeta.signed ? [{ key: "mbe", label: "MBE" }] : [])]} yLabel={forceQtyMeta.axisLabel ?? forceQtyMeta.label} unit={forceQtyMeta.unit === "deg" ? "deg" : forcePayload?.units?.force} colors={barColors}>
                  {#snippet controls()}
                    <label>Quantity<SelectControl id="force-breakdown-quantity" bind:value={forceQuantity} options={FORCE_QUANTITIES} /></label>
                    <label>Bin by<SelectControl id="force-bin-by" bind:value={forceBucketX} options={[{ value: "magnitude", label: "Reference force magnitude", tex: FORCE_REFERENCE_MAGNITUDE_TEX }, ...(forceHasDistance ? [{ value: "distance" as const, label: "Min. neighbor distance" }] : [])]} /></label>
                    <label>Color<SelectControl id="bar-palette" bind:value={barPalette} options={categoricalPalettes} /></label>
                    <NumberSlider label="Buckets" bind:value={forceBucketCount} min={8} max={20} />
                  {/snippet}
                </DiagnosticBars>
              </div>
              <div class="full-span">
                <SpeciesPeriodicTable title="Error by species" rows={speciesRows} unit={forceSpeciesUnit} metricOptions={forceSpeciesMetricOptions} onselect={selectForceSpecies}>
                  {#snippet controls()}
                    <label>Quantity<SelectControl id="force-species-quantity" bind:value={forceSpeciesQuantity} options={FORCE_QUANTITIES} /></label>
                  {/snippet}
                </SpeciesPeriodicTable>
              </div>
            {:else}
              <DiagnosticBars title="Error by component" xLabel="Stress tensor component" rows={stressBars} labelKey="label" seriesDefs={[{ key: "mae", label: "MAE" }, { key: "rmse", label: "RMSE" }, { key: "mbe", label: "MBE" }]} yLabel="Stress error" unit={payload.units?.stress} colors={barColors} />
            {/if}
          </div>
        {/key}
      </section>

      {#if correlationData && correlationList.length > 1}
        <section class="section-card">
          <div class="section-heading"><div><p class="eyebrow">{tabLabel} correlation</p><h2>Explore two quantities</h2></div></div>
          <p class="auto-note">Plot any two {tabLabel} quantities against each other — for example error versus reference value, or error versus minimum-neighbor distance.</p>
          <CorrelationScatter
            options={correlationOptions}
            bind:xValue={correlationX}
            bind:yValue={correlationY}
            data={correlationData}
            idPrefix="correlation"
            plotKey={`correlation-${activeTab}-${correlationX}-${correlationY}-${subset}-${species}-${rangePlotKey}`}
            onselect={selectRecords}
          />
        </section>
      {/if}

      <section class="section-card">
        <div class="section-heading"><div><p class="eyebrow">Outliers</p><h2>Largest errors</h2></div></div>
        <div class="outlier-block">
          <div class="outlier-controls">
            {#if forceLike}
              <div class="field">
                <span class="field-label">Rank by<button type="button" class="help" aria-label="How outliers are ranked">?<span class="help-tip">Outliers are ranked by the absolute value of the selected quantity — the atoms with the largest deviation appear first.</span></button></span>
                <SelectControl id="outlier-quantity" ariaLabel="Rank outliers by" bind:value={outlierField} options={FORCE_OUTLIER_QUANTITIES} />
              </div>
              <div class="field">
                <span class="field-label">Granularity<button type="button" class="help" aria-label="Outlier granularity">?<span class="help-tip">When several atoms in the same structure are high-error: "Per atom" lists each of them, while "Per structure" keeps only the worst-ranked atom from each structure.</span></button></span>
                <SelectControl id="outlier-scope" ariaLabel="Outlier granularity" bind:value={outlierScope} options={OUTLIER_SCOPE_OPTIONS} />
              </div>
            {/if}
            <NumberSlider label="Rows" bind:value={outlierRowCount} min={10} max={100} />
          </div>
          <OutlierTable
            property={activeTab as PropertyTab}
            records={sortedOutliers}
            columns={activeOutlierColumns}
            bind:orders={outlierColumnOrders}
            onselect={(record) => selectRecords("Selected outlier", [record])}
          />
        </div>
      </section>
    {/if}
  {:else}
    <section class="empty"><p class="eyebrow">Three-stage workflow</p><ol><li>Provide model predictions.</li><li><code>misfit analyze</code> creates analysis results.</li><li>Explore and diagnose model errors.</li></ol></section>
  {/if}
</main>

{#if payload && inspectorRecords.length}
  <Inspector {payload} title={inspectorTitle} records={inspectorRecords} onclose={closeInspector} />
{/if}

<footer>
  <a
    class="github-link"
    href="https://github.com/mjwen/misfit"
    rel="noreferrer"
    target="_blank"
    aria-label="Misfit repository on GitHub"
    title="Misfit repository on GitHub"
  >
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 2C6.48 2 2 6.58 2 12.23c0 4.52 2.87 8.35 6.84 9.71.5.1.68-.22.68-.49
        0-.24-.01-1.05-.02-1.9-2.78.62-3.37-1.21-3.37-1.21-.45-1.18-1.11-1.49-1.11-1.49
        -.91-.64.07-.63.07-.63 1 .07 1.53 1.06 1.53 1.06.89 1.56 2.34 1.11 2.91.85.09-.66
        .35-1.11.64-1.37-2.22-.26-4.56-1.14-4.56-5.06 0-1.12.39-2.03 1.03-2.75-.1-.26
        -.45-1.3.1-2.71 0 0 .84-.28 2.75 1.05A9.34 9.34 0 0 1 12 6.83a9.3 9.3 0 0 1
        2.5.35c1.91-1.33 2.75-1.05 2.75-1.05.55 1.41.2 2.45.1 2.71.64.72 1.03 1.63
        1.03 2.75 0 3.93-2.34 4.79-4.57 5.05.36.32.68.94.68 1.9 0 1.37-.01 2.47-.01
        2.81 0 .27.18.59.69.49A10.25 10.25 0 0 0 22 12.23C22 6.58 17.52 2 12 2Z"
      />
    </svg>
  </a>
  <div class="footer-credits">
    <span>Developed by <a href="https://github.com/wengroup" rel="noreferrer" target="_blank">WenGroup</a></span>
    <span>Supported by <a href="https://github.com/janosh/matterviz" rel="noreferrer" target="_blank">MatterViz</a></span>
  </div>
</footer>
