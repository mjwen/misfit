import type { AnalysisPayload, DashboardTab } from "./payload"
import { accStats, addError, bucketize, newAcc, type Accumulator, type BucketRow } from "./stats"

export type { BucketRow } from "./stats"

export type ForceView = "Magnitude" | "All components" | "Fx" | "Fy" | "Fz"

export interface PointMeta {
  [key: string]: unknown
  structure: number
  atom?: number
  component?: string
  species?: string
  subset?: string | null
  min_distance?: number | null
  reference: number
  prediction: number
  residual: number
}

export interface PlotData {
  label: string
  // Optional HTML rendering of the quantity name (e.g. "<i>F<sub>x</sub></i>"), used for
  // the section heading and parity-plot axis labels so they match the metrics table.
  // matterviz sanitizes axis labels and allows <sub>/<i> (but strips KaTeX), so this is
  // plain HTML rather than TeX. Falls back to `label` where absent.
  labelHtml?: string
  unit?: string
  points: PointMeta[]
}

export function plotData(
  payload: AnalysisPayload,
  tab: Exclude<DashboardTab, "overview">,
  forceView: ForceView,
  subset: string,
  species: string,
): PlotData {
  if (tab === "energy") return energyData(payload, subset, species)
  if (tab === "forces") return forceData(payload, forceView, subset, species)

  return stressData(payload, subset, species)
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
  for (const list of payload.energy?.plots?.species ?? []) {
    for (const symbol of list ?? []) if (symbol) symbols.add(symbol)
  }

  return [...symbols].sort()
}

function energyData(payload: AnalysisPayload, subset: string, species: string): PlotData {
  const plots = payload.energy?.plots
  if (!plots) return { label: "Energy per atom", unit: payload.units?.energy_per_atom, points: [] }
  const points = plots.ref_per_atom.map((reference, index) => ({
    structure: plots.structures?.[index] ?? index,
    subset: plots.subsets?.[index],
    reference,
    prediction: plots.pred_per_atom[index],
    residual: plots.pred_per_atom[index] - reference,
    speciesList: plots.species?.[index] ?? [],
  }))

  return {
    label: "Energy per atom",
    unit: payload.units?.energy_per_atom,
    points: points
      .filter((point) => (!subset || point.subset === subset) && (!species || point.speciesList.includes(species)))
      .map(({ speciesList: _, ...point }) => point),
  }
}

function forceData(
  payload: AnalysisPayload,
  view: ForceView,
  subset: string,
  species: string,
): PlotData {
  const plots = payload.forces?.plots
  if (!plots) return { label: "Force", unit: payload.units?.force, points: [] }
  const axisViews = ["Fx", "Fy", "Fz"]
  const components = view === "All components" ? [0, 1, 2] : view === "Magnitude" ? [-1] : [axisViews.indexOf(view)]
  const points = plots.ref.flatMap((referenceRow, index) =>
    components.map((component) => {
      const reference = component < 0 ? plots.ref_magnitude[index] : referenceRow[component]
      const prediction = component < 0 ? plots.pred_magnitude[index] : plots.pred[index][component]

      return {
        structure: plots.structures?.[index] ?? index,
        atom: plots.atoms?.[index] ?? index,
        species: plots.symbols?.[index],
        subset: plots.subsets?.[index],
        min_distance: plots.min_distances?.[index],
        component: component < 0 ? "magnitude" : ["Fx", "Fy", "Fz"][component],
        reference,
        prediction,
        residual: prediction - reference,
      }
    }),
  )

  return {
    label:
      view === "Magnitude"
        ? "Force magnitude"
        : view === "All components"
          ? "Force components"
          : `Force ${view[1]}-component`,
    // Quantity name as it appears in the metrics table: words stay plain; the Cartesian
    // components render F with a subscript (e.g. F_x).
    labelHtml:
      view === "Magnitude" || view === "All components"
        ? view
        : `<i>F<sub>${view[1]}</sub></i>`,
    unit: payload.units?.force,
    points: points.filter((point) => (!subset || point.subset === subset) && (!species || point.species === species)),
  }
}

function stressData(payload: AnalysisPayload, subset: string, species: string): PlotData {
  const plots = payload.stress?.plots
  if (!plots) return { label: "Stress component", unit: payload.units?.stress, points: [] }
  const records = payload.raw_data?.records ?? []
  const points = plots.ref_components.map((reference, index) => {
    const structure = plots.structures[index]
    const record = records[structure]

    return {
      structure,
      component: plots.components[index],
      subset: record?.subset,
      reference,
      prediction: plots.pred_components[index],
      residual: plots.pred_components[index] - reference,
      speciesList: record?.atomic_number ?? [],
    }
  })

  return {
    label: "Stress component",
    unit: payload.units?.stress,
    points: points
      .filter((point) => (!subset || point.subset === subset) && (!species || structureHasSpecies(payload, point.structure, species)))
      .map(({ speciesList: _, ...point }) => point),
  }
}

// Selectable force-error quantity for the breakdown plots. `signed` controls whether
// a signed bias is meaningful; `unit` distinguishes force-unit quantities from angle.
// Labels mirror the rows of the force metrics table.
export type ForceQuantity =
  | "magnitude"
  | "components"
  | "fx"
  | "fy"
  | "fz"
  | "parallel"
  | "perpendicular"
  | "angle"

// Three representations of each quantity name, so every surface shows the same thing as
// the metrics-summary table:
//   • label    — plain text, for places that can only hold text (the inspector, a11y).
//   • tex       — KaTeX, for the QuantitySelect dropdown (renders identically to the table).
//   • axisLabel — lightweight HTML, for the matterviz plot y-axis (its sanitizer allows
//     <sub>/<i> but strips KaTeX), an approximation of the same F_x/F_y/F_z typesetting.
export const FORCE_QUANTITIES: {
  value: ForceQuantity
  label: string
  tex?: string
  axisLabel?: string
  signed: boolean
  unit: "force" | "deg"
}[] = [
  { value: "magnitude", label: "Magnitude", signed: true, unit: "force" },
  { value: "components", label: "All components", signed: true, unit: "force" },
  { value: "fx", label: "Fx", tex: String.raw`F_x`, axisLabel: "<i>F<sub>x</sub></i>", signed: true, unit: "force" },
  { value: "fy", label: "Fy", tex: String.raw`F_y`, axisLabel: "<i>F<sub>y</sub></i>", signed: true, unit: "force" },
  { value: "fz", label: "Fz", tex: String.raw`F_z`, axisLabel: "<i>F<sub>z</sub></i>", signed: true, unit: "force" },
  { value: "parallel", label: "Parallel", signed: true, unit: "force" },
  { value: "perpendicular", label: "Perpendicular", signed: false, unit: "force" },
  { value: "angle", label: "Angle", signed: false, unit: "deg" },
]

// Quantities offered by the parity/scatter view (no parallel/perpendicular/angle there).
// Same naming and KaTeX as the bar-plot quantities and the metrics table above.
export const FORCE_VIEWS: { value: ForceView; label: string; tex?: string }[] = [
  { value: "Magnitude", label: "Magnitude" },
  { value: "All components", label: "All components" },
  { value: "Fx", label: "Fx", tex: String.raw`F_x` },
  { value: "Fy", label: "Fy", tex: String.raw`F_y` },
  { value: "Fz", label: "Fz", tex: String.raw`F_z` },
]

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
export function forceMetricsRows(payload: AnalysisPayload): MetricRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length) return []
  const mag = newAcc(), comp = newAcc()
  const axes = [newAcc(), newAcc(), newAcc()]
  const parallel = newAcc(), perpendicular = newAcc(), angle = newAcc()
  for (let index = 0; index < plots.ref.length; index++) {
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

// MAE, RMSE and signed bias of energy per atom (a single quantity).
export function energyMetricsRows(payload: AnalysisPayload): MetricRow[] {
  const plots = payload.energy?.plots
  if (!plots?.ref_per_atom?.length) return []
  const acc = newAcc()
  for (let index = 0; index < plots.ref_per_atom.length; index++) {
    const error = plots.pred_per_atom[index] - plots.ref_per_atom[index]
    if (Number.isFinite(error)) addError(acc, error)
  }

  return acc.n ? [toRow("Per atom", acc)] : []
}

// MAE, RMSE and signed bias per stress-tensor component, plus an all-components row.
export function stressMetricsRows(payload: AnalysisPayload): MetricRow[] {
  const plots = payload.stress?.plots
  if (!plots?.residual_components?.length) return []
  const groups = new Map<string, Accumulator>()
  const all = newAcc()
  for (let index = 0; index < plots.residual_components.length; index++) {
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
export function energySpeciesRows(payload: AnalysisPayload): SpeciesRow[] {
  const plots = payload.energy?.plots
  if (!plots?.species || !plots.ref_per_atom?.length) return []
  const agg = new Map<string, Accumulator>()
  for (let index = 0; index < plots.species.length; index++) {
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

// Per-species force-error rows for the periodic-table heatmap. Per-component error
// (F_pred - F_ref) aggregated over all atoms of each species; count is the number of
// atoms.
export function forceSpeciesRows(payload: AnalysisPayload): SpeciesRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length || !plots.symbols) return []
  const agg = new Map<string, { acc: Accumulator; atoms: number }>()
  for (let index = 0; index < plots.ref.length; index++) {
    const symbol = plots.symbols[index]
    if (!symbol) continue
    const ref = plots.ref[index], pred = plots.pred[index]
    if (!isFiniteVec(ref) || !isFiniteVec(pred)) continue
    const entry = agg.get(symbol) ?? { acc: newAcc(), atoms: 0 }
    for (let component = 0; component < 3; component++) addError(entry.acc, pred[component] - ref[component])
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
): BucketRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length) return []
  const items: { dim: number; values: number[] }[] = []
  for (let index = 0; index < plots.ref.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && plots.symbols?.[index] !== species) continue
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
): BucketRow[] {
  const plots = payload.energy?.plots
  if (!plots?.ref_per_atom?.length) return []
  const items: { dim: number; values: number[] }[] = []
  for (let index = 0; index < plots.ref_per_atom.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    const ref = plots.ref_per_atom[index]
    const pred = plots.pred_per_atom[index]
    const dim = mode === "size" ? Number(plots.n_atoms?.[index]) : ref
    if (!Number.isFinite(dim) || !Number.isFinite(ref) || !Number.isFinite(pred)) continue
    items.push({ dim, values: [pred - ref] })
  }

  return bucketize(items, count, mode === "size" ? 0 : 2)
}

function structureHasSpecies(payload: AnalysisPayload, structure: number, species: string): boolean {
  const energy = payload.energy?.plots
  const index = energy?.structures?.indexOf(structure) ?? structure

  return energy?.species?.[index]?.includes(species) ?? true
}
