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

export const STRESS = {
  label: "Stress component",
  tex: String.raw`\sigma`,
  axisLabel: "σ",
}

export const MAGMOM = {
  magnitude: {
    label: "Magmom magnitude",
    tex: String.raw`\lVert \mathbf{M} \rVert`,
    axisLabel: "‖<b>M</b>‖",
  },
  x: { label: "Magmom x", tex: String.raw`M_x`, axisLabel: "<i>M<sub>x</sub></i>" },
  y: { label: "Magmom y", tex: String.raw`M_y`, axisLabel: "<i>M<sub>y</sub></i>" },
  z: { label: "Magmom z", tex: String.raw`M_z`, axisLabel: "<i>M<sub>z</sub></i>" },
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

export const FORCE_RECORD_TEX: Record<string, string> = {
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

export const MAGMOM_RECORD_TEX: Record<string, string> = {
  magmom_magnitude_reference: String.raw`\lVert \mathbf{M}_{\mathrm{ref}} \rVert`,
  mx_reference: String.raw`M_{x,\mathrm{ref}}`,
  my_reference: String.raw`M_{y,\mathrm{ref}}`,
  mz_reference: String.raw`M_{z,\mathrm{ref}}`,
}

export const RECORD_TEX: Record<string, string> = {
  ...FORCE_RECORD_TEX,
  ...MAGMOM_RECORD_TEX,
  min_distance: String.raw`d_{\min}`,
}
