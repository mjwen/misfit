import type { OutlierColumn } from "./outliers"
import { ENERGY } from "./propertyPresentation"

export type ReferenceBase = "energy" | "force" | "stress"

export interface ReferenceQuantity {
  value: string
  label: string
  tex: string
  axisLabel: string
  base: ReferenceBase
  valueKey: string
  level: "structure" | "atom"
  domain: string
  description: string
  unitKey?: "energy_per_atom" | "force" | "stress"
  unit?: string
}

export const REFERENCE_QUANTITIES: ReferenceQuantity[] = [
  { value: "energy_per_atom", label: "Atomic energy", tex: ENERGY.tex, axisLabel: ENERGY.axisLabel, base: "energy", valueKey: "reference", level: "structure", domain: "Energy", unitKey: "energy_per_atom", description: "Reference total energy of a structure divided by its number of atoms." },
  { value: "force_magnitude", label: "Force magnitude", tex: String.raw`\lVert \mathbf{F} \rVert`, axisLabel: "‖<b>F</b>‖", base: "force", valueKey: "magnitude_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Euclidean norm of the reference force vector on an atom." },
  { value: "fx", label: "Force x", tex: String.raw`F_x`, axisLabel: "<i>F<sub>x</sub></i>", base: "force", valueKey: "fx_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Cartesian x-component of the reference force on an atom." },
  { value: "fy", label: "Force y", tex: String.raw`F_y`, axisLabel: "<i>F<sub>y</sub></i>", base: "force", valueKey: "fy_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Cartesian y-component of the reference force on an atom." },
  { value: "fz", label: "Force z", tex: String.raw`F_z`, axisLabel: "<i>F<sub>z</sub></i>", base: "force", valueKey: "fz_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Cartesian z-component of the reference force on an atom." },
  { value: "stress_component", label: "Stress component", tex: String.raw`\sigma`, axisLabel: "σ", base: "stress", valueKey: "reference", level: "structure", domain: "Stress", unitKey: "stress", description: "An individual component of a structure's reference stress tensor." },
  { value: "n_atoms", label: "Atoms per structure", tex: String.raw`N_{\text{atoms}}`, axisLabel: "Atoms per structure", base: "energy", valueKey: "n_atoms", level: "structure", domain: "Geometry", unit: "", description: "Number of atoms in a structure." },
  { value: "min_distance", label: "Min neighbor distance", tex: String.raw`d_{\min}`, axisLabel: "<i>d</i><sub>min</sub>", base: "force", valueKey: "min_distance", level: "atom", domain: "Geometry", unit: "Å", description: "Distance from an atom to its nearest neighbor; small values flag overlapping atoms." },
]

export function referenceColumns(quantity: ReferenceQuantity, hasSubset: boolean): OutlierColumn[] {
  const columns: OutlierColumn[] = [
    { key: "structure", label: "Id" },
    ...(hasSubset ? [{ key: "subset", label: "Subset" }] : []),
  ]
  if (quantity.level === "atom") {
    columns.push({ key: "atom", label: "Atom" }, { key: "species", label: "Species" })
  }
  if (quantity.base === "stress") {
    columns.push({ key: "component", label: "Component" })
  }
  columns.push({ key: quantity.valueKey, label: quantity.label, labelTex: quantity.tex, numeric: true })
  if (quantity.level === "atom" && quantity.valueKey !== "min_distance") {
    columns.push({ key: "min_distance", label: "Min distance", numeric: true })
  }

  return columns
}
