export interface DashboardRecord {
  [key: string]: unknown
  structure: number
  atom?: number
  component?: string
  species?: string
  subset?: string | null
  min_distance?: number | null
}

export interface PointMeta extends DashboardRecord {
  reference: number
  prediction: number
  residual: number
}
