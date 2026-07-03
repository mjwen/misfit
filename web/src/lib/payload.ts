export interface Metric {
  name: string
  unit?: string | null
  value: number | null
}

export interface Bucket {
  [key: string]: unknown
  label: string
  lo: number
  hi: number
  count: number
  metrics: Record<string, number | null>
}

export interface Finding {
  severity: "critical" | "warning" | "info"
  title: string
  detail: string
  tab: DashboardTab
  target: Record<string, unknown>
}

export type DashboardTab = "overview" | "data" | "energy" | "forces" | "stress" | "magnetic_forces"

export interface EnergyPlots {
  pred_per_atom?: number[]
  ref_per_atom: number[]
  n_atoms?: number[]
  structures?: number[]
  subsets?: (string | null)[]
  species?: string[][]
}

export interface ForcePlots {
  ref: number[][]
  pred?: number[][]
  ref_magnitude: number[]
  pred_magnitude?: number[]
  structures: number[]
  atoms?: number[]
  atomic_numbers?: number[]
  symbols?: string[]
  subsets?: (string | null)[]
  min_distances?: (number | null)[]
}

// Input magmom M is a reference-only per-atom vector field (no prediction), so it shares
// the force per-atom shape minus the prediction arrays.
export interface MagmomPlots {
  ref: number[][]
  ref_magnitude: number[]
  structures: number[]
  atoms?: number[]
  atomic_numbers?: number[]
  symbols?: string[]
  subsets?: (string | null)[]
  min_distances?: (number | null)[]
}

export interface StressPlots {
  ref_components: number[]
  pred_components?: number[]
  residual_components?: number[]
  structures: number[]
  components: string[]
}

export interface RawRecord {
  coords?: number[][]
  atomic_number?: number[]
  cell?: number[][]
  pbc?: boolean[]
  subset?: string
  [key: string]: unknown
}

export interface AnalysisPayload {
  config?: Record<string, unknown>
  provenance: {
    atoms_analyzed?: number
    structures_analyzed?: number
    prediction_properties?: Partial<Record<PropertyTabName, boolean>>
    [key: string]: unknown
  }
  units?: Record<string, string>
  findings?: Finding[]
  energy?: {
    metrics?: Metric[]
    plots?: EnergyPlots
    outliers?: Record<string, unknown>[]
  }
  forces?: {
    metrics?: Metric[]
    plots?: ForcePlots
    auto_note?: string
    outliers?: Record<string, unknown>[]
  }
  // Magnetic forces (−dE/dmagmom) are an optional per-atom vector field with the same
  // shape as forces, present only when the dataset carries reference magnetic forces.
  magnetic_forces?: {
    available?: boolean
    metrics?: Metric[]
    plots?: ForcePlots
    auto_note?: string
    outliers?: Record<string, unknown>[]
  }
  // Input magmom M, analyzed as reference-only data for the data-audit views.
  reference_magmom?: {
    available?: boolean
    plots?: MagmomPlots
  }
  subsets?: {
    rows?: Record<string, unknown>[]
  } | null
  stress?: {
    available?: boolean
    reference_count?: number
    total_structures?: number
    metrics?: Metric[]
    plots?: StressPlots
    outliers?: Record<string, unknown>[]
  }
  numerical_health?: {
    nan_inf_predicted_forces?: number
    min_distance_buckets?: Bucket[]
  }
  raw_data?: {
    records?: RawRecord[]
    [key: string]: unknown
  }
  [key: string]: unknown
}

export type PropertyTabName = "energy" | "forces" | "stress" | "magnetic_forces"

export async function readPayload(file: File): Promise<AnalysisPayload> {
  let payload: unknown
  try {
    payload = JSON.parse(await file.text())
  } catch {
    throw new Error(`"${file.name}" is not valid JSON.`)
  }
  if (!isAnalysisPayload(payload)) {
    throw new Error(`"${file.name}" must be a Misfit analysis payload.`)
  }
  validateAlignedPlots(payload)

  return payload
}

export function metricValue(metrics: Metric[] | undefined, name: string): number | null {
  const value = metrics?.find((metric) => metric.name === name)?.value

  return typeof value === "number" ? value : null
}

export function formatMetric(value: number | null | undefined): string {
  if (typeof value !== "number") return "Not available"

  return Math.abs(value) >= 1000 || (Math.abs(value) > 0 && Math.abs(value) < 0.001)
    ? value.toExponential(3)
    : value.toPrecision(4)
}

// Prediction availability prefers the explicit provenance flag, but falls back to
// detecting the predicted arrays so a payload works even without the flag map.
export function hasEnergyPredictions(payload: AnalysisPayload): boolean {
  return (
    payload.provenance.prediction_properties?.energy ??
    payload.energy?.plots?.pred_per_atom != null
  )
}

export function hasForcePredictions(payload: AnalysisPayload): boolean {
  return (
    payload.provenance.prediction_properties?.forces ??
    payload.forces?.plots?.pred != null
  )
}

export function hasStressPredictions(payload: AnalysisPayload): boolean {
  return (
    payload.provenance.prediction_properties?.stress ??
    payload.stress?.plots?.pred_components != null
  )
}

export function hasMagneticForcePredictions(payload: AnalysisPayload): boolean {
  return (
    payload.provenance.prediction_properties?.magnetic_forces ??
    payload.magnetic_forces?.plots?.pred != null
  )
}

export async function loadDemoPayload(): Promise<AnalysisPayload> {
  const response = await fetch(`${import.meta.env.BASE_URL}demo/analysis_payload.json.gz`)
  if (!response.ok) throw new Error("Could not load the demo analysis payload.")
  const bytes = new Uint8Array(await response.arrayBuffer())
  if (!bytes.length) throw new Error("The demo analysis payload is empty.")
  // Some static servers mark .gz files with Content-Encoding: gzip, causing fetch() to
  // transparently decompress the body. GitHub Pages may instead return the gzip bytes
  // directly. Detect the gzip magic bytes so both response styles load correctly.
  const text =
    bytes[0] === 0x1f && bytes[1] === 0x8b
      ? await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text()
      : new TextDecoder().decode(bytes)
  const payload: unknown = JSON.parse(text)
  if (!isAnalysisPayload(payload)) {
    throw new Error("The demo file is not a Misfit analysis payload.")
  }
  validateAlignedPlots(payload)

  return payload
}

function isAnalysisPayload(value: unknown): value is AnalysisPayload {
  if (typeof value !== "object" || value === null) return false
  const payload = value as Record<string, unknown>

  return typeof payload.provenance === "object" && payload.provenance !== null
}

function validateAlignedPlots(payload: AnalysisPayload) {
  const energy = payload.energy?.plots
  if (
    energy?.pred_per_atom &&
    energy.ref_per_atom.length !== energy.pred_per_atom.length
  ) {
    throw new Error("Energy reference and prediction arrays are misaligned.")
  }
  if (
    energy &&
    [energy.n_atoms, energy.structures, energy.subsets, energy.species].some(
      (values) => values && values.length !== energy.ref_per_atom.length,
    )
  ) {
    throw new Error("Energy metadata and reference arrays are misaligned.")
  }
  // Forces and magnetic forces share the same per-atom plot shape.
  const checkForcePlots = (plots: ForcePlots | undefined, label: string) => {
    if (
      plots &&
      (!plots.structures ||
        [
          plots.pred,
          plots.ref_magnitude,
          plots.pred_magnitude,
          plots.structures,
          plots.atoms,
          plots.atomic_numbers,
          plots.symbols,
          plots.subsets,
          plots.min_distances,
        ].some((values) => values && values.length !== plots.ref.length))
    ) {
      throw new Error(`${label} plot and metadata arrays are misaligned.`)
    }
  }
  checkForcePlots(payload.forces?.plots, "Force")
  checkForcePlots(payload.magnetic_forces?.plots, "Magnetic-force")
  const magmom = payload.reference_magmom?.plots
  if (
    magmom &&
    [magmom.ref_magnitude, magmom.structures, magmom.atoms, magmom.atomic_numbers, magmom.symbols, magmom.subsets, magmom.min_distances].some(
      (values) => values && values.length !== magmom.ref.length,
    )
  ) {
    throw new Error("Magmom plot and metadata arrays are misaligned.")
  }
  const stress = payload.stress?.plots
  if (
    stress &&
    [stress.pred_components, stress.residual_components, stress.structures, stress.components].some(
      (values) => values && values.length !== stress.ref_components.length,
    )
  ) {
    throw new Error("Stress plot arrays are misaligned.")
  }
}
