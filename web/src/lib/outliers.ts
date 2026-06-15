export type OutlierTableKey = "data" | "energy" | "forces" | "stress"

export interface OutlierColumn {
  key: string
  label: string
  labelTex?: string
  numeric?: boolean
}
