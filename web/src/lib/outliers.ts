export type OutlierTableKey =
  | "data"
  | "data_structure"
  | "data_stress"
  | "energy"
  | "forces"
  | "stress"
  | "magnetic_forces"

export interface OutlierColumn {
  key: string
  label: string
  labelTex?: string
  numeric?: boolean
  integer?: boolean // render as a plain integer (e.g. atom counts) rather than a decimal
}
