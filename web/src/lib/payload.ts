import { minMax } from "./stats"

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

export type DashboardTab = "overview" | "energy" | "forces" | "stress"

export interface EnergyPlots {
  pred_per_atom: number[]
  ref_per_atom: number[]
  n_atoms?: number[]
  structures?: number[]
  subsets?: (string | null)[]
  species?: string[][]
}

export interface ForcePlots {
  ref: number[][]
  pred: number[][]
  ref_magnitude: number[]
  pred_magnitude: number[]
  structures?: number[]
  atoms?: number[]
  atomic_numbers?: number[]
  symbols?: string[]
  subsets?: (string | null)[]
  min_distances?: (number | null)[]
}

export interface StressPlots {
  ref_components: number[]
  pred_components: number[]
  residual_components: number[]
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
  schema_version: 2
  config?: Record<string, unknown>
  provenance: {
    atoms_analyzed?: number
    structures_analyzed?: number
    [key: string]: unknown
  }
  units?: Record<string, string>
  findings?: Finding[]
  energy?: {
    metrics?: Metric[]
    plots?: EnergyPlots
    reference_buckets?: Bucket[]
    structure_size_buckets?: Bucket[]
    outliers?: Record<string, unknown>[]
  }
  forces?: {
    metrics?: Metric[]
    plots?: ForcePlots
    reference_magnitude_buckets?: Bucket[]
    auto_note?: string
    outliers?: Record<string, unknown>[]
  }
  species?: {
    rows?: Record<string, unknown>[]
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
    component_rows?: Record<string, unknown>[]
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

export async function readPayload(file: File): Promise<AnalysisPayload> {
  let payload: unknown
  try {
    payload = JSON.parse(await file.text())
  } catch {
    throw new Error(`"${file.name}" is not valid JSON.`)
  }
  if (!isAnalysisPayload(payload)) {
    throw new Error(`"${file.name}" must be a Misfit schema-version-2 analysis payload.`)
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

export function createDemoPayload(): AnalysisPayload {
  const structures = Array.from({ length: 600 }, (_, index) => index)
  const ref = structures.map((index) => -8.2 + (index % 80) / 18 + Math.sin(index) * 0.12)
  const pred = ref.map((value, index) => value + Math.sin(index * 1.7) * 0.07)
  const error = pred.map((value, index) => value - ref[index])
  const mae = error.reduce((sum, value) => sum + Math.abs(value), 0) / error.length
  const atomStructures = structures.flatMap((index) => [index, index])
  const forceRef = atomStructures.map((_, index) => [
    Math.sin(index * 0.13),
    Math.cos(index * 0.21),
    Math.sin(index * 0.31),
  ])
  const forcePred = forceRef.map((row, index) =>
    row.map((value, component) => value * 0.94 + Math.sin(index + component) * 0.04),
  )
  const magnitude = (row: number[]) => Math.sqrt(row.reduce((sum, value) => sum + value ** 2, 0))
  const refMagnitude = forceRef.map(magnitude)
  const predMagnitude = forcePred.map(magnitude)
  const species = atomStructures.map((_, index) => (index % 3 ? "Si" : "O"))
  const subsets = structures.map((index) => (index % 2 ? "validation" : "test"))
  const stressComponents = ["xx", "xy", "xz", "yx", "yy", "yz", "zx", "zy", "zz"]
  const stressStructures = structures.flatMap((structure) => stressComponents.map(() => structure))
  const stressLabels = structures.flatMap(() => stressComponents)
  const stressRef = stressStructures.map((structure, index) => Math.sin(structure * 0.09 + index % 9) * 0.8)
  const stressPred = stressRef.map((value, index) => value + Math.cos(index * 0.37) * 0.045)
  const stressResidual = stressPred.map((value, index) => value - stressRef[index])

  return {
    schema_version: 2,
    provenance: { atoms_analyzed: atomStructures.length, structures_analyzed: structures.length },
    units: { energy_per_atom: "eV/atom", force: "eV/Å", stress: "eV/Å³" },
    findings: [
      {
        severity: "warning",
        title: "Force magnitude shrinkage",
        detail: "Large reference forces are systematically underestimated.",
        tab: "forces",
        target: { kind: "force_magnitude" },
      },
      {
        severity: "info",
        title: "Stress coverage",
        detail: "Reference stress is available for every demo structure.",
        tab: "stress",
        target: { kind: "stress_coverage" },
      },
    ],
    energy: {
      metrics: [{ name: "MAE/atom", value: mae, unit: "eV/atom" }],
      plots: {
        ref_per_atom: ref,
        pred_per_atom: pred,
        n_atoms: structures.map((index) => 2 + (index % 24)),
        structures,
        subsets,
        species: structures.map((index) => (index % 3 ? ["Si"] : ["O", "Si"])),
      },
      reference_buckets: makeBuckets(ref, error, "mae_per_atom", "bias", "rmse_per_atom"),
      structure_size_buckets: makeBuckets(
        structures.map((index) => 2 + (index % 24)),
        error,
        "mae_per_atom",
        "bias",
        "rmse_per_atom",
      ),
      outliers: topIndices(error).map((index) => ({
        structure: index,
        n_atoms: 2 + (index % 24),
        ref_energy_per_atom: ref[index],
        error_per_atom: error[index],
      })),
    },
    forces: {
      metrics: [
        {
          name: "per-component MAE",
          value:
            forcePred.flat().reduce((sum, value, index) => sum + Math.abs(value - forceRef.flat()[index]), 0) /
            forcePred.flat().length,
          unit: "eV/Å",
        },
      ],
      auto_note: "Magnitude bias indicates mild shrinkage at large reference forces.",
      plots: {
        ref: forceRef,
        pred: forcePred,
        ref_magnitude: refMagnitude,
        pred_magnitude: predMagnitude,
        structures: atomStructures,
        atoms: atomStructures.map((_, index) => index % 2),
        atomic_numbers: species.map((symbol) => (symbol === "Si" ? 14 : 8)),
        symbols: species,
        subsets: atomStructures.map((structure) => subsets[structure]),
        min_distances: atomStructures.map((_, index) => 1.4 + (index % 80) / 40),
      },
      reference_magnitude_buckets: makeBuckets(
        refMagnitude,
        predMagnitude.map((value, index) => value - refMagnitude[index]),
        "mae",
        "mag_bias",
      ),
      outliers: topIndices(predMagnitude.map((value, index) => value - refMagnitude[index])).map(
        (index) => ({
          structure: atomStructures[index],
          atom: index % 2,
          symbol: species[index],
          ref_force_magnitude: refMagnitude[index],
          force_error_magnitude: Math.abs(predMagnitude[index] - refMagnitude[index]),
        }),
      ),
    },
    species: {
      rows: ["O", "Si"].map((symbol, atomicNumber) => ({
        symbol,
        atomic_number: atomicNumber ? 14 : 8,
        count: species.filter((value) => value === symbol).length,
        mae: symbol === "O" ? 0.052 : 0.039,
        bias: symbol === "O" ? -0.012 : -0.006,
      })),
    },
    subsets: {
      rows: ["test", "validation"].map((subset, index) => ({
        subset,
        structures: 300,
        atoms: 600,
        energy_mae_per_atom: mae * (index ? 1.08 : 0.92),
        force_mae: index ? 0.046 : 0.039,
      })),
    },
    stress: {
      available: true,
      reference_count: structures.length,
      total_structures: structures.length,
      metrics: [
        {
          name: "per-component MAE",
          value: stressResidual.reduce((sum, value) => sum + Math.abs(value), 0) / stressResidual.length,
          unit: "eV/Å³",
        },
      ],
      plots: {
        ref_components: stressRef,
        pred_components: stressPred,
        residual_components: stressResidual,
        structures: stressStructures,
        components: stressLabels,
      },
      component_rows: stressComponents.map((component, componentIndex) => {
        const values = stressResidual.filter((_, index) => index % 9 === componentIndex)

        return {
          component,
          count: values.length,
          mae: values.reduce((sum, value) => sum + Math.abs(value), 0) / values.length,
          rmse: Math.sqrt(values.reduce((sum, value) => sum + value * value, 0) / values.length),
          bias: values.reduce((sum, value) => sum + value, 0) / values.length,
        }
      }),
      outliers: topIndices(stressResidual).map((index) => ({
        structure: stressStructures[index],
        component: stressLabels[index],
        reference: stressRef[index],
        residual: stressResidual[index],
      })),
    },
    numerical_health: {
      nan_inf_predicted_forces: 0,
      min_distance_buckets: makeBuckets(
        atomStructures.map((_, index) => 1.4 + (index % 80) / 40),
        predMagnitude.map((value, index) => value - refMagnitude[index]),
        "force_mae",
        "force_mae",
      ),
    },
    raw_data: {
      records: structures.map((index) => ({
        subset: subsets[index],
        atomic_number: index % 3 ? [14, 14] : [8, 14],
        coords: [[0, 0, 0], [1.8, 0, 0]],
      })),
    },
  }
}

function makeBuckets(
  values: number[],
  errors: number[],
  maeKey: string,
  biasKey: string,
  rmseKey?: string,
): Bucket[] {
  const [min, max] = minMax(values)

  return Array.from({ length: 6 }, (_, bucket) => {
    const lo = min + ((max - min) * bucket) / 6
    const hi = min + ((max - min) * (bucket + 1)) / 6
    const selected = errors.filter((_, index) => values[index] >= lo && (bucket === 5 ? values[index] <= hi : values[index] < hi))
    const bias = selected.reduce((sum, value) => sum + value, 0) / selected.length

    return {
      label: `[${lo.toFixed(2)}, ${hi.toFixed(2)})`,
      lo,
      hi,
      count: selected.length,
      metrics: {
        [maeKey]: selected.reduce((sum, value) => sum + Math.abs(value), 0) / selected.length,
        ...(rmseKey ? { [rmseKey]: Math.sqrt(selected.reduce((sum, value) => sum + value * value, 0) / selected.length) } : {}),
        [biasKey]: bias,
      },
    }
  })
}

function topIndices(values: number[]): number[] {
  return values
    .map((value, index) => ({ index, value: Math.abs(value) }))
    .sort((left, right) => right.value - left.value)
    .slice(0, 12)
    .map(({ index }) => index)
}

function isAnalysisPayload(value: unknown): value is AnalysisPayload {
  if (typeof value !== "object" || value === null) return false
  const payload = value as Record<string, unknown>

  return payload.schema_version === 2 && typeof payload.provenance === "object"
}

function validateAlignedPlots(payload: AnalysisPayload) {
  const energy = payload.energy?.plots
  if (energy && energy.ref_per_atom.length !== energy.pred_per_atom.length) {
    throw new Error("Energy reference and prediction arrays are misaligned.")
  }
  const forces = payload.forces?.plots
  if (forces && forces.ref.length !== forces.pred.length) {
    throw new Error("Force reference and prediction arrays are misaligned.")
  }
  const stress = payload.stress?.plots
  if (
    stress &&
    [stress.pred_components, stress.structures, stress.components].some(
      (values) => values.length !== stress.ref_components.length,
    )
  ) {
    throw new Error("Stress plot arrays are misaligned.")
  }
}
