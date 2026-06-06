export interface Metric {
  name: string
  unit: string
  value: number
}

export interface EnergyPlots {
  error_per_atom: number[]
  pred_per_atom: number[]
  ref_per_atom: number[]
}

export interface AnalysisPayload {
  schema_version: number
  provenance: {
    atoms_analyzed?: number
    structures_analyzed?: number
    [key: string]: unknown
  }
  units?: {
    energy_per_atom?: string
    [key: string]: unknown
  }
  energy?: {
    metrics?: Metric[]
    plots?: EnergyPlots
    [key: string]: unknown
  }
  forces?: {
    metrics?: Metric[]
    [key: string]: unknown
  }
  stress?: {
    metrics?: Metric[]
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
    throw new Error(`"${file.name}" is not a supported Misfit analysis payload.`)
  }

  return payload
}

export function createDemoPayload(): AnalysisPayload {
  const refPerAtom = Array.from({ length: 2400 }, (_, index) => {
    const band = (index % 120) / 24

    return -8.2 + band + Math.sin(index * 0.17) * 0.18
  })
  const predPerAtom = refPerAtom.map((reference, index) => {
    const noise = Math.sin(index * 1.73) * 0.055 + Math.cos(index * 0.41) * 0.025
    const outlier = index % 311 === 0 ? 0.38 : 0

    return reference + noise + outlier
  })
  const errors = predPerAtom.map((prediction, index) => prediction - refPerAtom[index])
  const mae = errors.reduce((sum, value) => sum + Math.abs(value), 0) / errors.length

  return {
    schema_version: 1,
    provenance: {
      atoms_analyzed: 154320,
      structures_analyzed: refPerAtom.length,
    },
    units: {
      energy_per_atom: "eV/atom",
    },
    energy: {
      metrics: [{ name: "MAE/atom", unit: "eV/atom", value: mae }],
      plots: {
        error_per_atom: errors,
        pred_per_atom: predPerAtom,
        ref_per_atom: refPerAtom,
      },
    },
  }
}

function isAnalysisPayload(value: unknown): value is AnalysisPayload {
  if (typeof value !== "object" || value === null) return false

  const payload = value as Record<string, unknown>

  return (
    typeof payload.schema_version === "number" &&
    typeof payload.provenance === "object" &&
    payload.provenance !== null
  )
}
