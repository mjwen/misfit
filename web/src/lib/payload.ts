export interface MetricSummary {
  bias?: number
  mae?: number
  rmse?: number
}

export interface AnalysisPayload {
  schema_version: number
  provenance: {
    atoms_analyzed?: number
    structures_analyzed?: number
    [key: string]: unknown
  }
  energy?: {
    metrics?: MetricSummary
    [key: string]: unknown
  }
  forces?: {
    metrics?: MetricSummary
    [key: string]: unknown
  }
  stress?: {
    metrics?: MetricSummary
    [key: string]: unknown
  }
  [key: string]: unknown
}

export async function readPayload(file: File): Promise<AnalysisPayload> {
  const payload: unknown = JSON.parse(await file.text())

  if (!isAnalysisPayload(payload)) {
    throw new Error("This file is not a supported Misfit analysis payload.")
  }

  return payload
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
