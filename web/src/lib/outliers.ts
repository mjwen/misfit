export type OutlierTableKey = "data" | "energy" | "forces" | "stress" | "magnetic_forces"

export interface OutlierColumn {
  key: string
  label: string
  labelTex?: string
  numeric?: boolean
}
