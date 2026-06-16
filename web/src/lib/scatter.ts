import type { DashboardRecord } from "./records"
import { minMax } from "./stats"

export interface ScatterPoint {
  x: number
  y: number
  record: DashboardRecord
}

export interface ScatterData {
  points: ScatterPoint[]
  label: string
  xLabel: string
  yLabel: string
  xUnit?: string
  yUnit?: string
  xRange?: [number, number]
  yRange?: [number, number]
  referenceLine?: "diagonal" | "zero"
  colorBar?: boolean
  rankSelection?: (record: DashboardRecord) => number
}

export const scatterGridStyle = {
  stroke: "#c2ccc3",
  "stroke-width": 0.8,
  "stroke-dasharray": "3",
}

// One axis of a correlation scatter: which record field to read plus its display metadata.
export interface ScatterAxis {
  valueKey: string
  label: string
  axisLabel: string
  unit?: string
}

// Build a correlation scatter from records and two axis specs. Rows where either value is
// not a finite number are dropped (record fields may be null, e.g. force angle for near-zero
// forces; Number(null) is 0, so a typeof check is used rather than Number()).
export function buildScatter(records: DashboardRecord[], x: ScatterAxis, y: ScatterAxis): ScatterData {
  const points = records.flatMap((record) => {
    const xRaw = record[x.valueKey]
    const yRaw = record[y.valueKey]
    const xValue = typeof xRaw === "number" ? xRaw : NaN
    const yValue = typeof yRaw === "number" ? yRaw : NaN

    return Number.isFinite(xValue) && Number.isFinite(yValue) ? [{ x: xValue, y: yValue, record }] : []
  })

  return {
    points,
    label: `${y.label} vs ${x.label}`,
    xLabel: x.axisLabel,
    yLabel: y.axisLabel,
    xUnit: x.unit,
    yUnit: y.unit,
  }
}

export function paddedExtent(values: number[]): [number, number] {
  if (!values.length) return [0, 1]
  const [min, max] = minMax(values)
  const padding = Math.max((max - min) * 0.06, Math.abs(max) * 0.005, 1e-6)

  return [min - padding, max + padding]
}

export function recordsInScatterBin(
  data: ScatterData,
  xRange: [number, number],
  yRange: [number, number],
  limit = 30,
): DashboardRecord[] {
  const [x0, x1] = xRange
  const [y0, y1] = yRange
  const records = data.points
    .filter((point) => point.x >= x0 && point.x <= x1 && point.y >= y0 && point.y <= y1)
    .map((point) => point.record)
  if (data.rankSelection) {
    records.sort((left, right) => data.rankSelection!(right) - data.rankSelection!(left))
  }

  return records.slice(0, limit)
}
