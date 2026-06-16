import type { OutlierColumn } from "./outliers"
import {
  ENERGY,
  FORCE_QUANTITIES,
  FORCE_RECORD_TEX,
  FORCE_REFERENCE_MAGNITUDE_TEX,
  FORCE_RESIDUAL_QUANTITIES,
  FORCE_VIEWS,
  type ForceQuantity,
  type ForceView,
} from "./quantityPresentation"

export {
  ENERGY,
  FORCE_QUANTITIES,
  FORCE_REFERENCE_MAGNITUDE_TEX,
  FORCE_RESIDUAL_QUANTITIES,
  FORCE_VIEWS,
  type ForceQuantity,
  type ForceView,
} from "./quantityPresentation"

// Property tabs that pair reference with prediction (parity/residual/error views). The
// "data" tab is reference-only and deliberately excluded from this set.
export type PropertyTab = "energy" | "forces" | "stress" | "magnetic_forces"

export const FORCE_METRIC_ROW_TEX: Record<string, string> = {
  Magnitude: forceQuantityTex("magnitude"),
  "All components": forceQuantityTex("components"),
  Fx: forceQuantityTex("fx"),
  Fy: forceQuantityTex("fy"),
  Fz: forceQuantityTex("fz"),
  Parallel: forceQuantityTex("parallel"),
  Perpendicular: forceQuantityTex("perpendicular"),
  Angle: forceQuantityTex("angle"),
}

// Quantities the force outlier table can rank by. Each `value` is the per-atom record
// field holding that error, so the selector binds straight to the sort key. Only signed/
// unsigned *errors* belong here (Δ‖F‖, ΔFx…, ΔF∥, ΔF⊥, θ) — not raw component values.
export const FORCE_OUTLIER_QUANTITIES: { value: string; label: string; tex: string }[] = [
  { value: "magnitude_residual", label: "Delta force magnitude", tex: FORCE_RECORD_TEX.magnitude_residual },
  { value: "fx_residual", label: "Delta Fx", tex: FORCE_RECORD_TEX.fx_residual },
  { value: "fy_residual", label: "Delta Fy", tex: FORCE_RECORD_TEX.fy_residual },
  { value: "fz_residual", label: "Delta Fz", tex: FORCE_RECORD_TEX.fz_residual },
  { value: "parallel", label: "Delta F parallel", tex: FORCE_RECORD_TEX.parallel },
  { value: "perpendicular", label: "Delta F perpendicular", tex: FORCE_RECORD_TEX.perpendicular },
  { value: "angle", label: "Force angle", tex: FORCE_RECORD_TEX.angle },
]

export function outlierColumns(tab: PropertyTab, hasSubset: boolean): OutlierColumn[] {
  const columns: OutlierColumn[] = [
    { key: "structure", label: "Id" },
    ...(hasSubset ? [{ key: "subset", label: "Subset" }] : []),
  ]
  if (tab === "energy") {
    return [
      ...columns,
      { key: "reference", label: "Ea,ref", labelTex: ENERGY.referenceTex, numeric: true },
      { key: "prediction", label: "Ea,pred", labelTex: ENERGY.predictionTex, numeric: true },
      { key: "residual", label: "Delta Ea", labelTex: ENERGY.residualTex, numeric: true },
    ]
  }
  if (tab === "stress") {
    return [
      ...columns,
      { key: "component", label: "Component" },
      { key: "reference", label: "Reference", numeric: true },
      { key: "prediction", label: "Prediction", numeric: true },
      { key: "residual", label: "Residual", numeric: true },
    ]
  }

  return [
    ...columns,
    { key: "atom", label: "Atom" },
    { key: "species", label: "Species" },
    ...Object.entries(FORCE_RECORD_TEX).map(([key, labelTex]) => ({
      key,
      label: key.replaceAll("_", " "),
      labelTex,
      numeric: true,
    })),
  ]
}

export function recordLabelTex(record: Record<string, unknown>, key: string): string | undefined {
  // Force records (identified by `atom`) label their per-component decomposition fields.
  if (record.atom !== undefined) return FORCE_RECORD_TEX[key]
  // Energy records have neither `atom` nor `component`; stress records carry `component`
  // and fall through to their plain text labels.
  if (record.component === undefined) {
    return { reference: ENERGY.referenceTex, prediction: ENERGY.predictionTex, residual: ENERGY.residualTex }[key]
  }

  return undefined
}

function forceQuantityTex(value: ForceQuantity): string {
  return FORCE_QUANTITIES.find((quantity) => quantity.value === value)?.tex ?? value
}
