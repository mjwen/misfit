import type { OutlierColumn } from "./outliers"

// Property tabs that pair reference with prediction (parity/residual/error views). The
// "data" tab is reference-only and deliberately excluded from this set.
export type PropertyTab = "energy" | "forces" | "stress" | "magnetic_forces"
export type ForceView = "Magnitude" | "All components" | "Fx" | "Fy" | "Fz"
export type ForceQuantity =
  | "magnitude"
  | "components"
  | "fx"
  | "fy"
  | "fz"
  | "parallel"
  | "perpendicular"
  | "angle"

export const ENERGY = {
  label: "Atomic energy",
  metricLabel: "Energy per atom MAE",
  tex: String.raw`E_a`,
  referenceSelectTex: String.raw`\text{Reference } E_a`,
  axisLabel: "<i>E</i><sub>a</sub>",
  referenceAxisLabel: "Reference&nbsp;<i>E</i><sub>a</sub>",
  residualAxisLabel: "Δ<i>E</i><sub>a</sub>",
  referenceTex: String.raw`E_{a,\mathrm{ref}}`,
  predictionTex: String.raw`E_{a,\mathrm{pred}}`,
  residualTex: String.raw`\Delta E_a`,
}

export const FORCE_REFERENCE_MAGNITUDE_TEX = String.raw`\text{Reference }\lVert \mathbf{F} \rVert`

export const FORCE_QUANTITIES: {
  value: ForceQuantity
  label: string
  tex: string
  axisLabel: string
  signed: boolean
  unit: "force" | "deg"
}[] = [
  { value: "magnitude", label: "Force magnitude", tex: String.raw`\lVert \mathbf{F} \rVert`, axisLabel: "‖<b>F</b>‖", signed: true, unit: "force" },
  { value: "components", label: "Force component", tex: String.raw`F_\alpha`, axisLabel: "<i>F</i><sub>α</sub>", signed: true, unit: "force" },
  { value: "fx", label: "Fx", tex: String.raw`F_x`, axisLabel: "<i>F<sub>x</sub></i>", signed: true, unit: "force" },
  { value: "fy", label: "Fy", tex: String.raw`F_y`, axisLabel: "<i>F<sub>y</sub></i>", signed: true, unit: "force" },
  { value: "fz", label: "Fz", tex: String.raw`F_z`, axisLabel: "<i>F<sub>z</sub></i>", signed: true, unit: "force" },
  { value: "parallel", label: "Delta F parallel", tex: String.raw`\Delta F_{\parallel}`, axisLabel: "Δ<i>F</i><sub>∥</sub>", signed: true, unit: "force" },
  { value: "perpendicular", label: "Delta F perpendicular", tex: String.raw`\Delta F_{\perp}`, axisLabel: "Δ<i>F</i><sub>⊥</sub>", signed: false, unit: "force" },
  { value: "angle", label: "Force angle", tex: String.raw`\theta`, axisLabel: "θ", signed: false, unit: "deg" },
]

// Error-valued forms of the force quantities, shared by plots that display the
// residual itself rather than the underlying observable.
export const FORCE_RESIDUAL_QUANTITIES: {
  value: ForceQuantity
  label: string
  tex: string
  axisLabel: string
  unit: "force" | "deg"
}[] = [
  { value: "magnitude", label: "Delta force magnitude", tex: String.raw`\Delta \lVert \mathbf{F} \rVert`, axisLabel: "Δ‖<b>F</b>‖", unit: "force" },
  { value: "components", label: "Delta force component", tex: String.raw`\Delta F_\alpha`, axisLabel: "Δ<i>F</i><sub>α</sub>", unit: "force" },
  { value: "fx", label: "Delta Fx", tex: String.raw`\Delta F_x`, axisLabel: "Δ<i>F<sub>x</sub></i>", unit: "force" },
  { value: "fy", label: "Delta Fy", tex: String.raw`\Delta F_y`, axisLabel: "Δ<i>F<sub>y</sub></i>", unit: "force" },
  { value: "fz", label: "Delta Fz", tex: String.raw`\Delta F_z`, axisLabel: "Δ<i>F<sub>z</sub></i>", unit: "force" },
  { value: "parallel", label: "Delta F parallel", tex: String.raw`\Delta F_{\parallel}`, axisLabel: "Δ<i>F</i><sub>∥</sub>", unit: "force" },
  { value: "perpendicular", label: "Delta F perpendicular", tex: String.raw`\Delta F_{\perp}`, axisLabel: "Δ<i>F</i><sub>⊥</sub>", unit: "force" },
  { value: "angle", label: "Force angle", tex: String.raw`\theta`, axisLabel: "θ", unit: "deg" },
]

export const FORCE_VIEWS: { value: ForceView; label: string; tex: string; axisLabel: string }[] = [
  { value: "Magnitude", label: "Force magnitude", tex: String.raw`\lVert \mathbf{F} \rVert`, axisLabel: "‖<b>F</b>‖" },
  { value: "All components", label: "Force component", tex: String.raw`F_\alpha`, axisLabel: "<i>F</i><sub>α</sub>" },
  { value: "Fx", label: "Force x-component", tex: String.raw`F_x`, axisLabel: "<i>F<sub>x</sub></i>" },
  { value: "Fy", label: "Force y-component", tex: String.raw`F_y`, axisLabel: "<i>F<sub>y</sub></i>" },
  { value: "Fz", label: "Force z-component", tex: String.raw`F_z`, axisLabel: "<i>F<sub>z</sub></i>" },
]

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

const FORCE_RECORD_TEX: Record<string, string> = {
  magnitude_reference: String.raw`\lVert \mathbf{F}_{\mathrm{ref}} \rVert`,
  magnitude_prediction: String.raw`\lVert \mathbf{F}_{\mathrm{pred}} \rVert`,
  magnitude_residual: String.raw`\Delta \lVert \mathbf{F} \rVert`,
  fx_reference: String.raw`F_{x,\mathrm{ref}}`,
  fx_prediction: String.raw`F_{x,\mathrm{pred}}`,
  fx_residual: String.raw`\Delta F_x`,
  fy_reference: String.raw`F_{y,\mathrm{ref}}`,
  fy_prediction: String.raw`F_{y,\mathrm{pred}}`,
  fy_residual: String.raw`\Delta F_y`,
  fz_reference: String.raw`F_{z,\mathrm{ref}}`,
  fz_prediction: String.raw`F_{z,\mathrm{pred}}`,
  fz_residual: String.raw`\Delta F_z`,
  parallel: String.raw`\Delta F_{\parallel}`,
  perpendicular: String.raw`\Delta F_{\perp}`,
  angle: String.raw`\theta`,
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
