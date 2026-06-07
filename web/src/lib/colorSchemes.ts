// Color scheme + scale options shared by every plot that renders a color bar
// (the per-species periodic table and the density scatter plots).
import { DEFAULT_SERIES_COLORS } from "matterviz/plot"

export type ColorScale = "linear" | "log"

export interface SchemeOption {
  value: string
  label: string
}

// d3-scale-chromatic interpolator names, validated against matterviz/colors.
export const sequentialSchemes: SchemeOption[] = [
  { value: "interpolateMagma", label: "Magma" },
  { value: "interpolateViridis", label: "Viridis" },
  { value: "interpolatePlasma", label: "Plasma" },
  { value: "interpolateInferno", label: "Inferno" },
  { value: "interpolateCividis", label: "Cividis" },
  { value: "interpolateTurbo", label: "Turbo" },
  { value: "interpolateBlues", label: "Blues" },
  { value: "interpolateBuGn", label: "Seagreen" },
]

// Qualitative color sequences for multi-series bar charts. Each provides a full
// sequence so charts with two, three, or more series stay consistently themed.
export interface Palette {
  value: string
  label: string
  colors: string[]
}

export const categoricalPalettes: Palette[] = [
  {
    value: "set2",
    label: "Set2",
    colors: ["#66c2a5", "#fc8d62", "#8da0cb", "#e78ac3", "#a6d854", "#ffd92f", "#e5c494", "#b3b3b3"],
  },
  // matterviz's own default series palette (Tableau10), kept in sync via import.
  { value: "tableau10", label: "Tableau10", colors: [...DEFAULT_SERIES_COLORS] },
  {
    value: "category10",
    label: "Category10",
    colors: ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"],
  },
  {
    value: "observable10",
    label: "Observable10",
    colors: ["#4269d0", "#efb118", "#ff725c", "#6cc5b0", "#3ca951", "#ff8ab7", "#a463f2", "#97bbf5", "#9c6b4e", "#9498a0"],
  },
  {
    value: "dark2",
    label: "Dark2",
    colors: ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02", "#a6761d", "#666666"],
  },
]

export const divergingSchemes: SchemeOption[] = [
  { value: "interpolateRdBu", label: "RdBu" },
  { value: "interpolateRdYlBu", label: "RdYlBu" },
  { value: "interpolateBrBG", label: "BrBG" },
  { value: "interpolatePuOr", label: "PuOr" },
  { value: "interpolateSpectral", label: "Spectral" },
]
