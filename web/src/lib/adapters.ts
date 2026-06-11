import type { AnalysisPayload, DashboardTab } from "./payload"
import { minMax } from "./stats"

export type ForceView = "Magnitude" | "All components" | "X component" | "Y component" | "Z component"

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

export function availableSpecies(payload: AnalysisPayload): string[] {
  return (payload.species?.rows ?? [])
    .map((row) => row.symbol)
    .filter((value): value is string => typeof value === "string")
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
  const axisViews = ["X component", "Y component", "Z component"]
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
          : `Force ${view[0]}`,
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

export interface BucketRow {
  label: string
  lo: number
  hi: number
  count: number
  metrics: { mae: number; rmse: number; bias: number }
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

export const FORCE_QUANTITIES: { value: ForceQuantity; label: string; signed: boolean; unit: "force" | "deg" }[] = [
  { value: "magnitude", label: "Magnitude", signed: true, unit: "force" },
  { value: "components", label: "All components", signed: true, unit: "force" },
  { value: "fx", label: "Fx", signed: true, unit: "force" },
  { value: "fy", label: "Fy", signed: true, unit: "force" },
  { value: "fz", label: "Fz", signed: true, unit: "force" },
  { value: "parallel", label: "Parallel", signed: true, unit: "force" },
  { value: "perpendicular", label: "Perpendicular", signed: false, unit: "force" },
  { value: "angle", label: "Angle", signed: false, unit: "deg" },
]

// Per-atom error value(s) for a force quantity, given the reference/predicted vectors
// and precomputed magnitudes. Returns an empty array when the quantity is undefined
// for that atom (e.g. angle for |F_ref| <= 0.1). Mirrors analyze_errors definitions.
export function forceQuantityValues(
  ref: number[],
  pred: number[],
  refMag: number,
  predMag: number,
  quantity: ForceQuantity,
): number[] {
  const eps = 1e-9
  if (quantity === "magnitude") return Number.isFinite(predMag) ? [predMag - refMag] : []
  if (ref.some((v) => !Number.isFinite(v)) || pred.some((v) => !Number.isFinite(v))) return []
  const error = [pred[0] - ref[0], pred[1] - ref[1], pred[2] - ref[2]]
  if (quantity === "components") return error
  if (quantity === "fx") return [error[0]]
  if (quantity === "fy") return [error[1]]
  if (quantity === "fz") return [error[2]]
  const inv = 1 / Math.max(refMag, eps)
  const hat = [ref[0] * inv, ref[1] * inv, ref[2] * inv]
  const par = error[0] * hat[0] + error[1] * hat[1] + error[2] * hat[2]
  if (quantity === "parallel") return [par]
  if (quantity === "perpendicular") {
    const perp = [error[0] - par * hat[0], error[1] - par * hat[1], error[2] - par * hat[2]]
    return [Math.hypot(perp[0], perp[1], perp[2])]
  }
  // angle (deg), only meaningful for non-tiny reference forces
  if (refMag <= 0.1) return []
  const cos = (pred[0] * hat[0] + pred[1] * hat[1] + pred[2] * hat[2]) / Math.max(predMag, eps)
  return [(Math.acos(Math.min(1, Math.max(-1, cos))) * 180) / Math.PI]
}

export interface SpeciesRow {
  symbol: string
  mae: number
  rmse: number
  bias: number
  count: number
}

export interface MetricRow {
  label: string
  mae: number
  rmse: number
  bias: number | null // null when the quantity is non-negative (no meaningful sign)
  unit?: string // per-row unit override (e.g. degrees for the angle row)
}

interface Accumulator {
  abs: number
  sq: number
  sum: number
  n: number
}

const newAcc = (): Accumulator => ({ abs: 0, sq: 0, sum: 0, n: 0 })
const addError = (acc: Accumulator, error: number) => {
  acc.abs += Math.abs(error)
  acc.sq += error * error
  acc.sum += error
  acc.n += 1
}
const toRow = (label: string, acc: Accumulator): MetricRow => ({
  label,
  mae: acc.n ? acc.abs / acc.n : 0,
  rmse: acc.n ? Math.sqrt(acc.sq / acc.n) : 0,
  bias: acc.n ? acc.sum / acc.n : 0,
})
// Non-negative quantities (perpendicular error, angle): "MAE" is just the mean and
// signed bias is not meaningful.
const magnitudeRow = (label: string, acc: Accumulator, unit?: string): MetricRow => ({
  label,
  mae: acc.n ? acc.abs / acc.n : 0,
  rmse: acc.n ? Math.sqrt(acc.sq / acc.n) : 0,
  bias: null,
  unit,
})

// MAE, RMSE and signed bias broken down by force view. Includes the directional
// decomposition relative to the reference force: parallel error (err·F̂_ref),
// perpendicular error magnitude, and angle (deg, only for |F_ref| > 0.1). Mirrors the
// definitions in the Python analyze_errors. Single pass over the (global) force arrays.
export function forceMetricsRows(payload: AnalysisPayload): MetricRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length) return []
  const eps = 1e-9
  const mag = newAcc(), comp = newAcc()
  const axes = [newAcc(), newAcc(), newAcc()]
  const parallel = newAcc(), perpendicular = newAcc(), angle = newAcc()
  for (let index = 0; index < plots.ref.length; index++) {
    const refMag = plots.ref_magnitude[index], predMag = plots.pred_magnitude[index]
    if (Number.isFinite(refMag) && Number.isFinite(predMag)) addError(mag, predMag - refMag)
    const ref = plots.ref[index], pred = plots.pred[index]
    if (ref.some((v) => !Number.isFinite(v)) || pred.some((v) => !Number.isFinite(v))) continue
    const error = [pred[0] - ref[0], pred[1] - ref[1], pred[2] - ref[2]]
    for (let component = 0; component < 3; component++) {
      addError(axes[component], error[component])
      addError(comp, error[component])
    }
    // Decompose the error relative to the reference-force direction.
    const rMag = Math.hypot(ref[0], ref[1], ref[2])
    const inv = 1 / Math.max(rMag, eps)
    const hat = [ref[0] * inv, ref[1] * inv, ref[2] * inv]
    const errPar = error[0] * hat[0] + error[1] * hat[1] + error[2] * hat[2]
    addError(parallel, errPar)
    const perp = [error[0] - errPar * hat[0], error[1] - errPar * hat[1], error[2] - errPar * hat[2]]
    addError(perpendicular, Math.hypot(perp[0], perp[1], perp[2]))
    if (rMag > 0.1) {
      const pMag = Math.hypot(pred[0], pred[1], pred[2])
      const cos = (pred[0] * hat[0] + pred[1] * hat[1] + pred[2] * hat[2]) / Math.max(pMag, eps)
      addError(angle, (Math.acos(Math.min(1, Math.max(-1, cos))) * 180) / Math.PI)
    }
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

  return [...agg.entries()].map(([symbol, acc]) => ({
    symbol,
    mae: acc.abs / acc.n,
    rmse: Math.sqrt(acc.sq / acc.n),
    bias: acc.sum / acc.n,
    count: acc.n,
  }))
}

// Per-species force-error rows for the periodic-table heatmap. Per-component error
// (F_pred - F_ref) aggregated over all atoms of each species; count is the number of
// atoms. The precomputed payload.species.rows lack RMSE, so compute client-side.
export function forceSpeciesRows(payload: AnalysisPayload): SpeciesRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length || !plots.symbols) return []
  const agg = new Map<string, { acc: Accumulator; atoms: number }>()
  for (let index = 0; index < plots.ref.length; index++) {
    const symbol = plots.symbols[index]
    if (!symbol) continue
    const ref = plots.ref[index], pred = plots.pred[index]
    if (ref.some((v) => !Number.isFinite(v)) || pred.some((v) => !Number.isFinite(v))) continue
    const entry = agg.get(symbol) ?? { acc: newAcc(), atoms: 0 }
    for (let component = 0; component < 3; component++) addError(entry.acc, pred[component] - ref[component])
    entry.atoms += 1
    agg.set(symbol, entry)
  }

  return [...agg.entries()].map(([symbol, { acc, atoms }]) => ({
    symbol,
    mae: acc.abs / acc.n,
    rmse: Math.sqrt(acc.sq / acc.n),
    bias: acc.sum / acc.n,
    count: atoms,
  }))
}

// Bucket a chosen force-error quantity by reference-force magnitude, client-side, so
// both the quantity and the bucket count are adjustable in the UI. Honors the active
// subset/species filters. MAE is the mean |value|; bias the mean value (only used when
// the quantity is signed).
export function forceErrorBuckets(
  payload: AnalysisPayload,
  count: number,
  subset: string,
  species: string,
  quantity: ForceQuantity,
): BucketRow[] {
  const plots = payload.forces?.plots
  if (!plots?.ref?.length || count < 1) return []
  const atoms: { refMag: number; values: number[] }[] = []
  for (let index = 0; index < plots.ref.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    if (species && plots.symbols?.[index] !== species) continue
    const refMag = plots.ref_magnitude[index]
    if (!Number.isFinite(refMag)) continue
    const values = forceQuantityValues(plots.ref[index], plots.pred[index], refMag, plots.pred_magnitude[index], quantity)
    atoms.push({ refMag, values })
  }
  if (!atoms.length) return []
  const [min, max] = minMax(atoms.map((atom) => atom.refMag))
  const span = max - min || 1

  return Array.from({ length: count }, (_, bucket) => {
    const lo = min + (span * bucket) / count
    const hi = min + (span * (bucket + 1)) / count
    const last = bucket === count - 1
    let absSum = 0, sqSum = 0, sum = 0, nValues = 0, nAtoms = 0
    for (const atom of atoms) {
      if (atom.refMag < lo || (last ? atom.refMag > hi : atom.refMag >= hi)) continue
      nAtoms += 1
      for (const value of atom.values) {
        absSum += Math.abs(value); sqSum += value * value; sum += value; nValues += 1
      }
    }
    const mae = nValues ? absSum / nValues : 0
    const rmse = nValues ? Math.sqrt(sqSum / nValues) : 0
    const bias = nValues ? sum / nValues : 0

    return { label: `[${lo.toFixed(2)}, ${hi.toFixed(2)})`, lo, hi, count: nAtoms, metrics: { mae, rmse, bias } }
  })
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
  if (!plots?.ref_per_atom?.length || count < 1) return []
  const items: { dim: number; error: number }[] = []
  for (let index = 0; index < plots.ref_per_atom.length; index++) {
    if (subset && plots.subsets?.[index] !== subset) continue
    const ref = plots.ref_per_atom[index]
    const pred = plots.pred_per_atom[index]
    const dim = mode === "size" ? Number(plots.n_atoms?.[index]) : ref
    if (!Number.isFinite(dim) || !Number.isFinite(ref) || !Number.isFinite(pred)) continue
    items.push({ dim, error: pred - ref })
  }
  if (!items.length) return []
  const [min, max] = minMax(items.map((item) => item.dim))
  const span = max - min || 1
  const digits = mode === "size" ? 0 : 2

  return Array.from({ length: count }, (_, bucket) => {
    const lo = min + (span * bucket) / count
    const hi = min + (span * (bucket + 1)) / count
    const last = bucket === count - 1
    let absSum = 0, sqSum = 0, sum = 0, n = 0
    for (const item of items) {
      if (item.dim < lo || (last ? item.dim > hi : item.dim >= hi)) continue
      absSum += Math.abs(item.error); sqSum += item.error * item.error; sum += item.error; n += 1
    }
    const mae = n ? absSum / n : 0
    const rmse = n ? Math.sqrt(sqSum / n) : 0
    const bias = n ? sum / n : 0

    return { label: `[${lo.toFixed(digits)}, ${hi.toFixed(digits)})`, lo, hi, count: n, metrics: { mae, rmse, bias } }
  })
}

function structureHasSpecies(payload: AnalysisPayload, structure: number, species: string): boolean {
  const energy = payload.energy?.plots
  const index = energy?.structures?.indexOf(structure) ?? structure

  return energy?.species?.[index]?.includes(species) ?? true
}
