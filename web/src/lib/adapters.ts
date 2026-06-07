import type { AnalysisPayload, DashboardTab } from "./payload"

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
        ? "Force-vector magnitude"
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
  metrics: { mae: number; mag_bias: number }
}

// Recompute reference-force-magnitude buckets client-side so the bucket count is
// adjustable in the UI. Honors the active subset/species filters for consistency
// with the records the bars select into.
export function forceMagnitudeBuckets(
  payload: AnalysisPayload,
  count: number,
  subset: string,
  species: string,
): BucketRow[] {
  const points = forceData(payload, "Magnitude", subset, species).points
  if (!points.length || count < 1) return []
  const references = points.map((point) => point.reference)
  const min = Math.min(...references)
  const max = Math.max(...references)
  const span = max - min || 1

  return Array.from({ length: count }, (_, bucket) => {
    const lo = min + (span * bucket) / count
    const hi = min + (span * (bucket + 1)) / count
    const last = bucket === count - 1
    const selected = points.filter(
      (point) => point.reference >= lo && (last ? point.reference <= hi : point.reference < hi),
    )
    const n = selected.length
    const mae = n ? selected.reduce((sum, point) => sum + Math.abs(point.residual), 0) / n : 0
    const mag_bias = n ? selected.reduce((sum, point) => sum + point.residual, 0) / n : 0

    return { label: `[${lo.toFixed(2)}, ${hi.toFixed(2)})`, lo, hi, count: n, metrics: { mae, mag_bias } }
  })
}

function structureHasSpecies(payload: AnalysisPayload, structure: number, species: string): boolean {
  const energy = payload.energy?.plots
  const index = energy?.structures?.indexOf(structure) ?? structure

  return energy?.species?.[index]?.includes(species) ?? true
}
