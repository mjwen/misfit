import type { AnalysisPayload } from "./payload"
import { ENERGY, FORCE_RESIDUAL_QUANTITIES, FORCE_VIEWS, type ForceQuantity, type ForceView, type PropertyTab } from "./propertyPresentation"
import { FORCE_RECORD_TEX } from "./quantityPresentation"
import type { DistributionData } from "./distribution"
import type { DashboardRecord, PointMeta } from "./records"
import { buildScatter, type ScatterData } from "./scatter"
import { accStats, addError, bucketize, minMax, newAcc, type Accumulator, type BucketRow } from "./stats"

export type { BucketRow } from "./stats"
export type { ForceQuantity, ForceView } from "./propertyPresentation"
export type { PointMeta } from "./records"

export interface PlotData {
  label: string
  // Optional HTML rendering of the quantity name (e.g. "<i>F<sub>x</sub></i>"), used for
  // the section heading and parity-plot axis labels so they match the metrics table.
  // matterviz sanitizes axis labels and allows <sub>/<i> (but strips KaTeX), so this is
  // plain HTML rather than TeX. Falls back to `label` where absent.
  labelHtml?: string
  residualLabelHtml?: string
  unit?: string
  points: PointMeta[]
}

export interface NumericalRangeFilter {
  valueKey: string
  min: number
  max: number
}

const energyRecordCache = new WeakMap<object, (PointMeta & { speciesList: string[] })[]>()
const forceRecordCache = new WeakMap<object, DashboardRecord[]>()
const stressRecordCache = new WeakMap<AnalysisPayload, PointMeta[]>()
const structureSpeciesCache = new WeakMap<object, Map<number, string[] | undefined>>()

export interface BucketPlotGroup {
  label: string
  lo: number
  hi: number
  count: number
  data: PlotData
}

export type BucketStrategy = "width" | "count"

export function bucketPlotData(
  data: PlotData,
  count: number,
  dimension: (point: PointMeta) => number | null | undefined,
  strategy: BucketStrategy = "width",
  digits = 2,
): BucketPlotGroup[] {
  const points = data.points
    .map((point) => ({ point, dim: dimension(point) }))
    .filter((entry): entry is { point: PointMeta; dim: number } => typeof entry.dim === "number" && Number.isFinite(entry.dim))
  if (!points.length || count < 1) return []
  if (strategy === "count") {
    const sorted = points.toSorted((left, right) => left.dim - right.dim)
    const bucketCount = Math.min(count, sorted.length)

    return Array.from({ length: bucketCount }, (_, bucket) => {
      const start = Math.floor((sorted.length * bucket) / bucketCount)
      const end = Math.floor((sorted.length * (bucket + 1)) / bucketCount)
      const entries = sorted.slice(start, end)
      const lo = entries[0].dim
      const hi = entries.at(-1)?.dim ?? lo

      return {
        label: `[${lo.toFixed(digits)}, ${hi.toFixed(digits)}]`,
        lo,
        hi,
        count: entries.length,
        data: { ...data, points: entries.map(({ point }) => point) },
      }
    })
  }
  const [min, max] = minMax(points.map((entry) => entry.dim))
  const span = max - min || 1

  return Array.from({ length: count }, (_, bucket) => {
    const lo = min + (span * bucket) / count
    const hi = min + (span * (bucket + 1)) / count
    const last = bucket === count - 1
    const bucketPoints = points
      .filter(({ dim }) => dim >= lo && (last ? dim <= hi : dim < hi))
      .map(({ point }) => point)

    return {
      label: `[${lo.toFixed(digits)}, ${hi.toFixed(digits)}${last ? "]" : ")"}`,
      lo,
      hi,
      count: bucketPoints.length,
      data: { ...data, points: bucketPoints },
    }
  }).filter((group) => group.count > 0)
}

export function plotData(
  payload: AnalysisPayload,
  tab: PropertyTab,
  forceView: ForceView,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): PlotData {
  if (tab === "energy") return energyData(payload, subset, species, range)
  if (tab === "forces") return forceData(payload, forceView, subset, species, range)

  return stressData(payload, subset, species, range)
}

export function residualData(
  payload: AnalysisPayload,
  tab: PropertyTab,
  forceQuantity: ForceQuantity,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): DistributionData {
  if (tab === "energy") {
    const data = energyData(payload, subset, species, range)

    return {
      label: "Delta atomic energy",
      labelHtml: ENERGY.residualAxisLabel,
      unit: data.unit,
      values: data.points.map((point) => point.residual),
    }
  }
  if (tab === "stress") {
    const data = stressData(payload, subset, species, range)

    return {
      label: "Delta stress component",
      labelHtml: "Δ stress component",
      unit: data.unit,
      values: data.points.map((point) => point.residual),
    }
  }

  return forceResidualData(payload, forceQuantity, subset, species, range)
}

/** Signed per-atom comparison for a collinear model's single magnetic-force component. */
export function collinearForceComparison(payload: AnalysisPayload, subset: string, species: string) {
  const plots = payload.magnetic_forces?.plots
  if (!plots?.pred || plots.ref[0]?.length !== 1) return null

  const points: PointMeta[] = []
  const errors = newAcc()
  for (let i = 0; i < plots.ref.length; i++) {
    if (subset && plots.subsets?.[i] !== subset) continue
    if (species && plots.symbols?.[i] !== species) continue
    const reference = plots.ref[i][0], prediction = plots.pred[i][0]
    if (!Number.isFinite(reference) || !Number.isFinite(prediction)) continue
    const residual = prediction - reference
    points.push({
      reference, prediction, residual, structure: plots.structures[i],
      atom: plots.atoms?.[i], species: plots.symbols?.[i], subset: plots.subsets?.[i],
    })
    addError(errors, residual)
  }

  const data: PlotData = { label: "Signed magnetic force", unit: payload.units?.magnetic_force, points }
  return { data, metrics: errors.n ? [toRow(data.label, errors)] : [] }
}

export function availableSubsets(payload: AnalysisPayload): string[] {
  return (payload.subsets?.rows ?? [])
    .map((row) => row.subset)
    .filter((value): value is string => typeof value === "string")
}

// Distinct species symbols for the filter dropdown, derived from the plot arrays
// (per-atom force symbols and per-structure energy species).
export function availableSpecies(payload: AnalysisPayload): string[] {
  const symbols = new Set<string>()
  for (const symbol of payload.forces?.plots?.symbols ?? []) {
    if (symbol) symbols.add(symbol)
  }
  for (const symbol of payload.magnetic_forces?.plots?.symbols ?? []) {
    if (symbol) symbols.add(symbol)
  }
  for (const list of payload.energy?.plots?.species ?? []) {
    for (const symbol of list ?? []) if (symbol) symbols.add(symbol)
  }

  return [...symbols].sort()
}

function recordMatchesRange(record: DashboardRecord, range?: NumericalRangeFilter): boolean {
  if (!range) return true
  const value = record[range.valueKey]

  return typeof value === "number" && Number.isFinite(value) && value >= range.min && value <= range.max
}

function energyRecord(payload: AnalysisPayload, index: number): PointMeta & { speciesList: string[] } {
  const plots = payload.energy?.plots
  if (!plots) {
    return {
      structure: index,
      reference: NaN,
      prediction: NaN,
      residual: NaN,
      speciesList: []
    }
  }
  let records = energyRecordCache.get(plots)
  if (!records) {
    records = plots.ref_per_atom.map((reference, recordIndex) => {
      const prediction = plots.pred_per_atom?.[recordIndex] ?? NaN

      return {
        structure: plots.structures?.[recordIndex] ?? recordIndex,
        subset: plots.subsets?.[recordIndex],
        n_atoms: plots.n_atoms?.[recordIndex],
        reference,
        prediction,
        residual: prediction - reference,
        speciesList: plots.species?.[recordIndex] ?? []
      }
    })
    energyRecordCache.set(plots, records)
  }

  return records[index]
}

function forceRecord(payload: AnalysisPayload, index: number): DashboardRecord {
  const plots = payload.forces?.plots
  if (!plots) return { structure: index }
  let records = forceRecordCache.get(plots)
  if (!records) {
    records = plots.ref.map((reference, recordIndex) => {
      const prediction = plots.pred?.[recordIndex] ?? [NaN, NaN, NaN]
      const referenceMagnitude = plots.ref_magnitude[recordIndex]
      const predictionMagnitude = plots.pred_magnitude?.[recordIndex] ?? NaN
      const decomp = decomposeForceError(
        reference,
        prediction,
        referenceMagnitude,
        predictionMagnitude
      )

      return {
        structure: plots.structures?.[recordIndex] ?? recordIndex,
        atom: plots.atoms?.[recordIndex] ?? recordIndex,
        species: plots.symbols?.[recordIndex],
        subset: plots.subsets?.[recordIndex],
        min_distance: plots.min_distances?.[recordIndex],
        magnitude_reference: referenceMagnitude,
        magnitude_prediction: predictionMagnitude,
        magnitude_residual: predictionMagnitude - referenceMagnitude,
        fx_reference: reference[0],
        fx_prediction: prediction[0],
        fx_residual: decomp.error[0],
        fy_reference: reference[1],
        fy_prediction: prediction[1],
        fy_residual: decomp.error[1],
        fz_reference: reference[2],
        fz_prediction: prediction[2],
        fz_residual: decomp.error[2],
        parallel: decomp.parallel,
        perpendicular: decomp.perpendicular,
        angle: decomp.angle
      }
    })
    forceRecordCache.set(plots, records)
  }

  return records[index]
}

function stressRecord(payload: AnalysisPayload, index: number): PointMeta {
  const plots = payload.stress?.plots
  if (!plots) {
    return { structure: index, reference: NaN, prediction: NaN, residual: NaN }
  }
  let records = stressRecordCache.get(payload)
  if (!records) {
    records = plots.ref_components.map((reference, recordIndex) => {
      const structure = plots.structures[recordIndex]
      const prediction = plots.pred_components?.[recordIndex] ?? NaN

      return {
        structure,
        component: plots.components[recordIndex],
        subset: payload.raw_data?.records?.[structure]?.subset,
        reference,
        prediction,
        residual: prediction - reference
      }
    })
    stressRecordCache.set(payload, records)
  }

  return records[index]
}

function energyData(
  payload: AnalysisPayload,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): PlotData {
  const plots = payload.energy?.plots
  if (!plots) return { label: ENERGY.label, labelHtml: ENERGY.axisLabel, residualLabelHtml: ENERGY.residualAxisLabel, unit: payload.units?.energy_per_atom, points: [] }
  const points: PointMeta[] = []
  for (let index = 0; index < plots.ref_per_atom.length; index++) {
    const record = energyRecord(payload, index)
    if (subset && record.subset !== subset) continue
    if (species && !record.speciesList.includes(species)) continue
    if (!recordMatchesRange(record, range)) continue
    const { speciesList: _, ...point } = record
    points.push(point)
  }

  return {
    label: ENERGY.label,
    labelHtml: ENERGY.axisLabel,
    residualLabelHtml: ENERGY.residualAxisLabel,
    unit: payload.units?.energy_per_atom,
    points
  }
}

function forceData(
  payload: AnalysisPayload,
  view: ForceView,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): PlotData {
  const plots = payload.forces?.plots
  if (!plots?.pred || !plots.pred_magnitude) {
    return { label: "Force", unit: payload.units?.force, points: [] }
  }
  const axisViews = ["Fx", "Fy", "Fz"]
  const components = view === "All components" ? [0, 1, 2] : view === "Magnitude" ? [-1] : [axisViews.indexOf(view)]
  const points: PointMeta[] = []
  for (let index = 0; index < plots.ref.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && plots.symbols?.[index] !== species) continue
    const base = forceRecord(payload, index)
    if (!recordMatchesRange(base, range)) continue
    const referenceRow = plots.ref[index]
    for (const component of components) {
      const reference = component < 0 ? plots.ref_magnitude[index] : referenceRow[component]
      const prediction = component < 0 ? plots.pred_magnitude[index] : plots.pred[index][component]
      points.push({
        ...base,
        component: component < 0 ? "magnitude" : ["Fx", "Fy", "Fz"][component],
        reference,
        prediction,
        residual: prediction - reference
      } as PointMeta)
    }
  }

  return {
    label: FORCE_VIEWS.find((option) => option.value === view)?.label ?? "Force",
    labelHtml: FORCE_VIEWS.find((option) => option.value === view)?.axisLabel,
    unit: payload.units?.force,
    points
  }
}

function forceResidualData(
  payload: AnalysisPayload,
  quantity: ForceQuantity,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): DistributionData {
  const plots = payload.forces?.plots
  const meta = FORCE_RESIDUAL_QUANTITIES.find((option) => option.value === quantity) ?? FORCE_RESIDUAL_QUANTITIES[0]
  if (!plots?.pred || !plots.pred_magnitude) return { label: meta.label, labelHtml: meta.axisLabel, unit: payload.units?.force, values: [] }
  const values: number[] = []
  for (let index = 0; index < plots.ref.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && plots.symbols?.[index] !== species) continue
    if (range && !recordMatchesRange(forceRecord(payload, index), range)) continue
    values.push(
      ...forceQuantityValues(
        plots.ref[index],
        plots.pred[index],
        plots.ref_magnitude[index],
        plots.pred_magnitude[index],
        quantity,
      ),
    )
  }

  return {
    label: meta.label,
    labelHtml: meta.axisLabel,
    unit: meta.unit === "deg" ? "deg" : payload.units?.force,
    values,
  }
}

function stressData(
  payload: AnalysisPayload,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): PlotData {
  const plots = payload.stress?.plots
  if (!plots) return { label: "Stress component", unit: payload.units?.stress, points: [] }
  const points: PointMeta[] = []
  for (let index = 0; index < plots.ref_components.length; index++) {
    const point = stressRecord(payload, index)
    if (subset && point.subset !== subset) continue
    if (species && !structureHasSpecies(payload, point.structure, species)) continue
    if (!recordMatchesRange(point, range)) continue
    points.push(point)
  }

  return {
    label: "Stress component",
    unit: payload.units?.stress,
    points
  }
}

// A pickable axis quantity for the per-tab correlation scatter. `valueKey` is the record
// field it reads (see correlationRecords); `axisLabel` is HTML (sub/superscripts allowed).
export interface CorrelationQuantity {
  value: string
  label: string
  axisLabel: string
  tex: string
  valueKey: string
  unit?: string
  group?: string // dropdown grouping (e.g. Reference / Prediction / Error / Geometry)
}

// Quantities offered on the correlation scatter for a prediction tab: reference, predicted,
// and error of the tab's observable, plus geometry (atom count, min-neighbor distance) where
// available. For forces/magnetic forces pass the (possibly remapped) force-shaped payload so
// `units.force` already carries the right unit.
export function correlationQuantities(payload: AnalysisPayload, tab: PropertyTab): CorrelationQuantity[] {
  const units = payload.units ?? {}
  if (tab === "energy") {
    const unit = units.energy_per_atom
    return [
      { value: "reference", label: "Reference atomic energy", axisLabel: ENERGY.referenceAxisLabel, tex: ENERGY.referenceTex, valueKey: "reference", unit },
      { value: "prediction", label: "Predicted atomic energy", axisLabel: `Predicted&nbsp;${ENERGY.axisLabel}`, tex: ENERGY.predictionTex, valueKey: "prediction", unit },
      { value: "residual", label: "Error in atomic energy", axisLabel: ENERGY.residualAxisLabel, tex: ENERGY.residualTex, valueKey: "residual", unit },
      { value: "n_atoms", label: "Atoms per structure", axisLabel: "Atoms per structure", tex: String.raw`N_{\text{atoms}}`, valueKey: "n_atoms" },
    ]
  }
  if (tab === "stress") {
    const unit = units.stress
    return [
      { value: "reference", label: "Reference stress", axisLabel: "Reference&nbsp;σ", tex: String.raw`\sigma_{\mathrm{ref}}`, valueKey: "reference", unit },
      { value: "prediction", label: "Predicted stress", axisLabel: "Predicted&nbsp;σ", tex: String.raw`\sigma_{\mathrm{pred}}`, valueKey: "prediction", unit },
      { value: "residual", label: "Error in stress", axisLabel: "Δσ", tex: String.raw`\Delta\sigma`, valueKey: "residual", unit },
    ]
  }
  const unit = units.force
  const axis = (label: string) => `<i>F<sub>${label}</sub></i>`
  // Grouped Reference / Prediction / Error so the long force list reads as three blocks; the
  // Error group also carries the directional decomposition (parallel, perpendicular, angle).
  const quantities: CorrelationQuantity[] = [
    { value: "magnitude_reference", label: "Reference force magnitude", axisLabel: "Reference&nbsp;‖<i>F</i>‖", tex: FORCE_RECORD_TEX.magnitude_reference, valueKey: "magnitude_reference", unit, group: "Reference" },
    { value: "fx_reference", label: "Reference force x", axisLabel: `Reference&nbsp;${axis("x")}`, tex: FORCE_RECORD_TEX.fx_reference, valueKey: "fx_reference", unit, group: "Reference" },
    { value: "fy_reference", label: "Reference force y", axisLabel: `Reference&nbsp;${axis("y")}`, tex: FORCE_RECORD_TEX.fy_reference, valueKey: "fy_reference", unit, group: "Reference" },
    { value: "fz_reference", label: "Reference force z", axisLabel: `Reference&nbsp;${axis("z")}`, tex: FORCE_RECORD_TEX.fz_reference, valueKey: "fz_reference", unit, group: "Reference" },
    { value: "magnitude_prediction", label: "Predicted force magnitude", axisLabel: "Predicted&nbsp;‖<i>F</i>‖", tex: FORCE_RECORD_TEX.magnitude_prediction, valueKey: "magnitude_prediction", unit, group: "Prediction" },
    { value: "fx_prediction", label: "Predicted force x", axisLabel: `Predicted&nbsp;${axis("x")}`, tex: FORCE_RECORD_TEX.fx_prediction, valueKey: "fx_prediction", unit, group: "Prediction" },
    { value: "fy_prediction", label: "Predicted force y", axisLabel: `Predicted&nbsp;${axis("y")}`, tex: FORCE_RECORD_TEX.fy_prediction, valueKey: "fy_prediction", unit, group: "Prediction" },
    { value: "fz_prediction", label: "Predicted force z", axisLabel: `Predicted&nbsp;${axis("z")}`, tex: FORCE_RECORD_TEX.fz_prediction, valueKey: "fz_prediction", unit, group: "Prediction" },
    { value: "magnitude_residual", label: "Error in force magnitude", axisLabel: "Δ‖<i>F</i>‖", tex: FORCE_RECORD_TEX.magnitude_residual, valueKey: "magnitude_residual", unit, group: "Error" },
    { value: "fx_residual", label: "Error in force x", axisLabel: `Δ${axis("x")}`, tex: FORCE_RECORD_TEX.fx_residual, valueKey: "fx_residual", unit, group: "Error" },
    { value: "fy_residual", label: "Error in force y", axisLabel: `Δ${axis("y")}`, tex: FORCE_RECORD_TEX.fy_residual, valueKey: "fy_residual", unit, group: "Error" },
    { value: "fz_residual", label: "Error in force z", axisLabel: `Δ${axis("z")}`, tex: FORCE_RECORD_TEX.fz_residual, valueKey: "fz_residual", unit, group: "Error" },
    { value: "parallel", label: "Parallel error", axisLabel: "Δ<i>F</i><sub>∥</sub>", tex: FORCE_RECORD_TEX.parallel, valueKey: "parallel", unit, group: "Error" },
    { value: "perpendicular", label: "Perpendicular error", axisLabel: "Δ<i>F</i><sub>⊥</sub>", tex: FORCE_RECORD_TEX.perpendicular, valueKey: "perpendicular", unit, group: "Error" },
    { value: "angle", label: "Angle error", axisLabel: "θ", tex: FORCE_RECORD_TEX.angle, valueKey: "angle", unit: "deg", group: "Error" },
  ]
  if ((payload.forces?.plots?.min_distances ?? []).some((value) => typeof value === "number")) {
    quantities.push({ value: "min_distance", label: "Min neighbor distance", axisLabel: "<i>d</i><sub>min</sub>", tex: String.raw`d_{\min}`, valueKey: "min_distance", unit: "Å", group: "Geometry" })
  }

  return quantities
}

// One record per scatter point for the correlation plot, carrying every candidate field:
// per-structure for energy, per-component for stress, per-atom for forces (Magnitude view
// yields one row per atom; the explicit component fields are view-independent).
export function correlationRecords(
  payload: AnalysisPayload,
  tab: PropertyTab,
  subset: string,
  species: string,
  range?: NumericalRangeFilter
): DashboardRecord[] {
  if (tab === "energy") return energyData(payload, subset, species, range).points as DashboardRecord[]
  if (tab === "stress") return stressData(payload, subset, species, range).points as DashboardRecord[]

  return forceData(payload, "Magnitude", subset, species, range).points as DashboardRecord[]
}

// Build scatter points from two correlation quantities (a CorrelationQuantity is a valid
// ScatterAxis: it carries valueKey/label/axisLabel/unit).
export function correlationScatter(
  records: DashboardRecord[],
  xQuantity: CorrelationQuantity,
  yQuantity: CorrelationQuantity,
): ScatterData {
  return buildScatter(records, xQuantity, yQuantity)
}

// Selectable force-error quantity for the breakdown plots. `signed` controls whether
// a signed bias is meaningful; `unit` distinguishes force-unit quantities from angle.
// Labels mirror the rows of the force metrics table.
const EPS = 1e-9

const isFiniteVec = (vec: number[]) => vec.every((value) => Number.isFinite(value))

interface ForceErrorDecomp {
  error: [number, number, number] // predicted − reference, per component
  parallel: number // signed error component along the reference-force direction
  perpendicular: number // magnitude of the error component ⟂ to the reference force
  angle: number | null // deg between vectors; null when |F_ref| ≤ 0.1 (too noisy)
}

// Decompose a single atom's force error relative to the reference-force direction.
// The shared source of truth for the parallel/perpendicular/angle definitions, used by
// both forceQuantityValues (breakdown buckets) and forceMetricsRows (metrics table).
export function decomposeForceError(
  ref: number[],
  pred: number[],
  refMag: number,
  predMag: number,
): ForceErrorDecomp {
  const error: [number, number, number] = [pred[0] - ref[0], pred[1] - ref[1], pred[2] - ref[2]]
  const inv = 1 / Math.max(refMag, EPS)
  const hat = [ref[0] * inv, ref[1] * inv, ref[2] * inv]
  const parallel = error[0] * hat[0] + error[1] * hat[1] + error[2] * hat[2]
  const perp = [error[0] - parallel * hat[0], error[1] - parallel * hat[1], error[2] - parallel * hat[2]]
  const perpendicular = Math.hypot(perp[0], perp[1], perp[2])
  let angle: number | null = null
  if (refMag > 0.1) {
    const cos = (pred[0] * hat[0] + pred[1] * hat[1] + pred[2] * hat[2]) / Math.max(predMag, EPS)
    angle = (Math.acos(Math.min(1, Math.max(-1, cos))) * 180) / Math.PI
  }

  return { error, parallel, perpendicular, angle }
}

// Per-atom error value(s) for a force quantity, given the reference/predicted vectors
// and precomputed magnitudes. Returns an empty array when the quantity is undefined
// for that atom (e.g. angle for |F_ref| ≤ 0.1). Mirrors analyze_errors definitions.
export function forceQuantityValues(
  ref: number[],
  pred: number[],
  refMag: number,
  predMag: number,
  quantity: ForceQuantity,
): number[] {
  if (quantity === "magnitude") return Number.isFinite(predMag) ? [predMag - refMag] : []
  if (!isFiniteVec(ref) || !isFiniteVec(pred)) return []
  const { error, parallel, perpendicular, angle } = decomposeForceError(ref, pred, refMag, predMag)
  switch (quantity) {
    case "components":
      return error
    case "fx":
      return [error[0]]
    case "fy":
      return [error[1]]
    case "fz":
      return [error[2]]
    case "parallel":
      return [parallel]
    case "perpendicular":
      return [perpendicular]
    case "angle":
      return angle === null ? [] : [angle]
  }
}

export interface SpeciesRow {
  symbol: string
  mae: number
  rmse: number
  mbe: number
  count: number
}

export interface MetricRow {
  label: string
  mae: number
  rmse: number
  mbe: number | null // null when the quantity is non-negative (no meaningful sign)
  unit?: string // per-row unit override (e.g. degrees for the angle row)
}

const toRow = (label: string, acc: Accumulator): MetricRow => ({ label, ...accStats(acc) })
// Non-negative quantities (perpendicular error, angle): "MAE" is just the mean and
// signed bias (MBE) is not meaningful.
const magnitudeRow = (label: string, acc: Accumulator, unit?: string): MetricRow => ({
  label,
  ...accStats(acc),
  mbe: null,
  unit,
})

// MAE, RMSE and signed bias broken down by force view. Includes the directional
// decomposition relative to the reference force: parallel error (err·F̂_ref),
// perpendicular error magnitude, and angle (deg, only for |F_ref| > 0.1). Mirrors the
// definitions in the Python analyze_errors. Single pass over the (global) force arrays.
export function forceMetricsRows(
  payload: AnalysisPayload,
  subset = "",
  species = "",
  range?: NumericalRangeFilter
): MetricRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length || !plots.pred || !plots.pred_magnitude) return []
  const mag = newAcc(), comp = newAcc()
  const axes = [newAcc(), newAcc(), newAcc()]
  const parallel = newAcc(), perpendicular = newAcc(), angle = newAcc()
  for (let index = 0; index < plots.ref.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && plots.symbols?.[index] !== species) continue
    if (range && !recordMatchesRange(forceRecord(payload, index), range)) continue
    const refMag = plots.ref_magnitude[index], predMag = plots.pred_magnitude[index]
    if (Number.isFinite(refMag) && Number.isFinite(predMag)) addError(mag, predMag - refMag)
    const ref = plots.ref[index], pred = plots.pred[index]
    if (!isFiniteVec(ref) || !isFiniteVec(pred)) continue
    const decomp = decomposeForceError(ref, pred, refMag, predMag)
    for (let component = 0; component < 3; component++) {
      addError(axes[component], decomp.error[component])
      addError(comp, decomp.error[component])
    }
    addError(parallel, decomp.parallel)
    addError(perpendicular, decomp.perpendicular)
    if (decomp.angle !== null) addError(angle, decomp.angle)
  }

  return [
    toRow("Magnitude", mag),
    toRow("All components", comp),
    ...["Fx", "Fy", "Fz"].map((label, c) => toRow(label, axes[c])),
    toRow("Parallel", parallel),
    magnitudeRow("Perpendicular", perpendicular),
    magnitudeRow("Angle", angle, "deg"),
  ]
}

// MAE, RMSE and signed bias of atomic energy E_a (a single quantity).
export function energyMetricsRows(
  payload: AnalysisPayload,
  subset = "",
  species = "",
  range?: NumericalRangeFilter
): MetricRow[] {
  const plots = payload.energy?.plots
  if (!plots?.ref_per_atom?.length || !plots.pred_per_atom) return []
  const acc = newAcc()
  for (let index = 0; index < plots.ref_per_atom.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && !(plots.species?.[index] ?? []).includes(species)) continue
    if (range && !recordMatchesRange(energyRecord(payload, index), range)) continue
    const error = plots.pred_per_atom[index] - plots.ref_per_atom[index]
    if (Number.isFinite(error)) addError(acc, error)
  }

  return acc.n ? [toRow("Per atom", acc)] : []
}

// MAE, RMSE and signed bias per stress-tensor component, plus an all-components row.
export function stressMetricsRows(
  payload: AnalysisPayload,
  subset = "",
  species = "",
  range?: NumericalRangeFilter
): MetricRow[] {
  const plots = payload.stress?.plots
  if (!plots?.residual_components?.length) return []
  const records = payload.raw_data?.records ?? []
  const groups = new Map<string, Accumulator>()
  const all = newAcc()
  for (let index = 0; index < plots.residual_components.length; index++) {
    const structure = plots.structures[index]
    const record = records[structure]
    if (subset && record?.subset !== subset) continue
    if (species && !structureHasSpecies(payload, structure, species)) continue
    if (range && !recordMatchesRange(stressRecord(payload, index), range)) continue
    const residual = plots.residual_components[index]
    if (!Number.isFinite(residual)) continue
    const label = plots.components[index]
    const group = groups.get(label) ?? newAcc()
    addError(group, residual)
    groups.set(label, group)
    addError(all, residual)
  }
  const rows = [...groups.entries()].map(([label, group]) => toRow(label, group))

  return all.n ? [toRow("All components", all), ...rows] : rows
}

// Per-species energy-error rows for the periodic-table heatmap. Energy errors are
// per structure, so each structure's per-atom error is attributed to every species
// it contains; a species' count is the number of structures containing it.
export function energySpeciesRows(
  payload: AnalysisPayload,
  subset = "",
  species = "",
  range?: NumericalRangeFilter
): SpeciesRow[] {
  const plots = payload.energy?.plots
  if (!plots?.species || !plots.ref_per_atom?.length || !plots.pred_per_atom) return []
  const agg = new Map<string, Accumulator>()
  for (let index = 0; index < plots.species.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && !(plots.species[index] ?? []).includes(species)) continue
    if (range && !recordMatchesRange(energyRecord(payload, index), range)) continue
    const error = plots.pred_per_atom[index] - plots.ref_per_atom[index]
    if (!Number.isFinite(error)) continue
    for (const symbol of new Set(plots.species[index] ?? [])) {
      const entry = agg.get(symbol) ?? newAcc()
      addError(entry, error)
      agg.set(symbol, entry)
    }
  }

  return [...agg.entries()].map(([symbol, acc]) => ({ symbol, ...accStats(acc), count: acc.n }))
}

// Per-species force-error rows for the periodic-table heatmap. The chosen force quantity's
// error is aggregated over all atoms of each species; count is the number of contributing
// atoms (atoms for which the quantity is defined, e.g. angle needs |F_ref| > 0.1). Honors
// the active subset/species filters.
export function forceSpeciesRows(
  payload: AnalysisPayload,
  subset = "",
  species = "",
  quantity: ForceQuantity = "components",
  range?: NumericalRangeFilter
): SpeciesRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length || !plots.symbols || !plots.pred || !plots.pred_magnitude) return []
  const agg = new Map<string, { acc: Accumulator; atoms: number }>()
  for (let index = 0; index < plots.ref.length; index++) {
    const symbol = plots.symbols[index]
    if (!symbol) continue
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && symbol !== species) continue
    if (range && !recordMatchesRange(forceRecord(payload, index), range)) continue
    const values = forceQuantityValues(
      plots.ref[index], plots.pred[index], plots.ref_magnitude[index], plots.pred_magnitude[index], quantity,
    )
    if (!values.length) continue
    const entry = agg.get(symbol) ?? { acc: newAcc(), atoms: 0 }
    for (const value of values) addError(entry.acc, value)
    entry.atoms += 1
    agg.set(symbol, entry)
  }

  return [...agg.entries()].map(([symbol, { acc, atoms }]) => ({ symbol, ...accStats(acc), count: atoms }))
}

export type ForceBinBy = "magnitude" | "distance"

// Bucket a chosen force-error quantity client-side along the chosen x-axis dimension
// (reference-force magnitude or minimum-neighbor distance), so the quantity, the
// binning dimension, and the bucket count are all adjustable in the UI. Honors the
// active subset/species filters.
export function forceErrorBuckets(
  payload: AnalysisPayload,
  count: number,
  subset: string,
  species: string,
  quantity: ForceQuantity,
  binBy: ForceBinBy,
  range?: NumericalRangeFilter
): BucketRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length || !plots.pred || !plots.pred_magnitude) return []
  const items: { dim: number; values: number[] }[] = []
  for (let index = 0; index < plots.ref.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && plots.symbols?.[index] !== species) continue
    if (range && !recordMatchesRange(forceRecord(payload, index), range)) continue
    const refMag = plots.ref_magnitude[index]
    if (!Number.isFinite(refMag)) continue
    // min_distances is null for atoms with no neighbor in the cutoff; Number(null) is 0
    // (a valid-looking distance), so read the raw value and require a finite number.
    const distance = plots.min_distances?.[index]
    const dim = binBy === "distance" ? (typeof distance === "number" ? distance : NaN) : refMag
    if (!Number.isFinite(dim)) continue
    const values = forceQuantityValues(plots.ref[index], plots.pred[index], refMag, plots.pred_magnitude[index], quantity)
    items.push({ dim, values })
  }

  return bucketize(items, count, 2)
}

// Bucket the per-atom energy error by either reference energy per atom or structure
// size (atom count), client-side, so the bucket count is adjustable in the UI. Honors
// the active subset filter. Mirrors forceErrorBuckets.
export function energyErrorBuckets(
  payload: AnalysisPayload,
  count: number,
  mode: "reference" | "size",
  subset: string,
  species = "",
  range?: NumericalRangeFilter
): BucketRow[] {
  const plots = payload.energy?.plots
  if (!plots?.ref_per_atom?.length || !plots.pred_per_atom) return []
  const items: { dim: number; values: number[] }[] = []
  for (let index = 0; index < plots.ref_per_atom.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && !(plots.species?.[index] ?? []).includes(species)) continue
    if (range && !recordMatchesRange(energyRecord(payload, index), range)) continue
    const ref = plots.ref_per_atom[index]
    const pred = plots.pred_per_atom[index]
    const dim = mode === "size" ? Number(plots.n_atoms?.[index]) : ref
    if (!Number.isFinite(dim) || !Number.isFinite(ref) || !Number.isFinite(pred)) continue
    items.push({ dim, values: [pred - ref] })
  }

  return bucketize(items, count, mode === "size" ? 0 : 2)
}

// True when the structure contains the species, defaulting to true when species data
// is unavailable. Backed by a cached structure->species map so the lookup is O(1):
// callers invoke this once per record, and a linear `indexOf` here would be O(N^2).
export function structureHasSpecies(
  payload: AnalysisPayload,
  structure: number,
  species: string
): boolean {
  const energy = payload.energy?.plots
  if (!energy?.species) return true
  // Without a structures array, the species list is indexed by structure id directly.
  if (!energy.structures) return energy.species[structure]?.includes(species) ?? true

  let byStructure = structureSpeciesCache.get(energy)
  if (!byStructure) {
    byStructure = new Map()
    energy.structures.forEach((id, index) => byStructure!.set(id, energy.species![index]))
    structureSpeciesCache.set(energy, byStructure)
  }
  const list = byStructure.get(structure)

  return list ? list.includes(species) : true
}
