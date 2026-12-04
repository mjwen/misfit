import type { OutlierColumn } from "./outliers"
import { ENERGY, FORCE_QUANTITIES, MAGMOM, STRESS } from "./quantityPresentation"

export type ReferenceBase = "energy" | "force" | "stress" | "magmom"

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
  unitKey?: "energy_per_atom" | "force" | "stress" | "magmom"
  unit?: string
  integer?: boolean // integer-valued quantity (e.g. atom count); rendered without decimals
}

const forceByValue = new Map(FORCE_QUANTITIES.map((quantity) => [quantity.value, quantity]))

export const REFERENCE_QUANTITIES: ReferenceQuantity[] = [
  { value: "energy_per_atom", label: ENERGY.label, tex: ENERGY.tex, axisLabel: ENERGY.axisLabel, base: "energy", valueKey: "reference", level: "structure", domain: "Energy", unitKey: "energy_per_atom", description: "Reference total energy of a structure divided by its number of atoms." },
  { value: "force_magnitude", ...referenceForceQuantity("magnitude"), base: "force", valueKey: "magnitude_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Euclidean norm of the reference force vector on an atom." },
  { value: "fx", ...referenceForceQuantity("fx", "Force x"), base: "force", valueKey: "fx_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Cartesian x-component of the reference force on an atom." },
  { value: "fy", ...referenceForceQuantity("fy", "Force y"), base: "force", valueKey: "fy_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Cartesian y-component of the reference force on an atom." },
  { value: "fz", ...referenceForceQuantity("fz", "Force z"), base: "force", valueKey: "fz_reference", level: "atom", domain: "Forces", unitKey: "force", description: "Cartesian z-component of the reference force on an atom." },
  { value: "stress_component", label: STRESS.label, tex: STRESS.tex, axisLabel: STRESS.axisLabel, base: "stress", valueKey: "reference", level: "structure", domain: "Stress", unitKey: "stress", description: "An individual component of a structure's reference stress tensor." },
  { value: "magmom_magnitude", ...MAGMOM.magnitude, base: "magmom", valueKey: "magmom_magnitude_reference", level: "atom", domain: "Magnetism", unitKey: "magmom", description: "Euclidean norm of an atom's input magnetic-moment vector." },
  { value: "signed_magmom", label: "Signed magnetic moment", tex: "m", axisLabel: "Signed magnetic moment", base: "magmom", valueKey: "signed_magmom_reference", level: "atom", domain: "Magnetism", unitKey: "magmom", description: "Signed input moment along the collinear axis." },
  { value: "mx", ...MAGMOM.x, base: "magmom", valueKey: "mx_reference", level: "atom", domain: "Magnetism", unitKey: "magmom", description: "Cartesian x-component of an atom's input magnetic moment." },
  { value: "my", ...MAGMOM.y, base: "magmom", valueKey: "my_reference", level: "atom", domain: "Magnetism", unitKey: "magmom", description: "Cartesian y-component of an atom's input magnetic moment." },
  { value: "mz", ...MAGMOM.z, base: "magmom", valueKey: "mz_reference", level: "atom", domain: "Magnetism", unitKey: "magmom", description: "Cartesian z-component of an atom's input magnetic moment." },
  { value: "n_atoms", label: "Atoms per structure", tex: String.raw`N_{\text{atoms}}`, axisLabel: "Atoms per structure", base: "energy", valueKey: "n_atoms", level: "structure", domain: "Geometry", unit: "", integer: true, description: "Number of atoms in a structure." },
  { value: "min_distance", label: "Min neighbor distance", tex: String.raw`d_{\min}`, axisLabel: "<i>d</i><sub>min</sub>", base: "force", valueKey: "min_distance", level: "atom", domain: "Geometry", unit: "Å", description: "Distance from an atom to its nearest neighbor; small values flag overlapping atoms." },
]

function referenceForceQuantity(value: "magnitude" | "fx" | "fy" | "fz", label?: string) {
  const quantity = forceByValue.get(value)
  if (!quantity) throw new Error(`Unknown force quantity: ${value}`)

  return {
    label: label ?? quantity.label,
    tex: quantity.tex,
    axisLabel: quantity.axisLabel,
  }
}

// Columns for an outlier table covering a group of same-granularity reference quantities:
// every quantity contributes its own value column, so the table shows all reference values
// at that granularity at once (e.g. all per-atom force and magmom components together).
export function referenceGroupColumns(quantities: ReferenceQuantity[], hasSubset: boolean): OutlierColumn[] {
  const columns: OutlierColumn[] = [
    { key: "structure", label: "Id" },
    ...(hasSubset ? [{ key: "subset", label: "Subset" }] : []),
  ]
  const level = quantities[0]?.level
  const base = quantities[0]?.base
  if (level === "atom") {
    columns.push({ key: "atom", label: "Atom" }, { key: "species", label: "Species" })
  }
  if (base === "stress") {
    columns.push({ key: "component", label: "Component" })
  }
  for (const quantity of quantities) {
    columns.push({ key: quantity.valueKey, label: quantity.label, labelTex: quantity.tex, numeric: true, integer: quantity.integer })
  }

  return columns
}
