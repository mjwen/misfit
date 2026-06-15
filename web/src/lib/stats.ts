// Loop-based min/max. Math.min(...arr)/Math.max(...arr) spread the array as
// function arguments, which throws "Maximum call stack size exceeded" once the
// array has ~10^5 elements — exactly the regime of large analysis payloads.
export function minMax(values: ArrayLike<number>): [number, number] {
  if (values.length === 0) return [0, 0]
  let min = Infinity
  let max = -Infinity
  for (let index = 0; index < values.length; index++) {
    const value = values[index]
    if (value < min) min = value
    if (value > max) max = value
  }
  return [min, max]
}

// Median of a numeric array (copies before sorting, so the input is untouched).
export function median(values: number[]): number {
  if (!values.length) return 0
  const sorted = [...values].sort((left, right) => left - right)
  const mid = Math.floor(sorted.length / 2)

  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2
}

// Running tallies for the three error metrics, accumulated in a single pass.
export interface Accumulator {
  abs: number // Σ|error|        → MAE
  sq: number //  Σ error²        → RMSE
  sum: number // Σ error         → MBE (mean bias error)
  n: number //   sample count
}

export const newAcc = (): Accumulator => ({ abs: 0, sq: 0, sum: 0, n: 0 })

export const addError = (acc: Accumulator, error: number) => {
  acc.abs += Math.abs(error)
  acc.sq += error * error
  acc.sum += error
  acc.n += 1
}

// The three scalar error metrics. `mbe` (mean bias error) is the signed mean.
export interface Stats {
  mae: number
  rmse: number
  mbe: number
}

export const accStats = (acc: Accumulator): Stats => ({
  mae: acc.n ? acc.abs / acc.n : 0,
  rmse: acc.n ? Math.sqrt(acc.sq / acc.n) : 0,
  mbe: acc.n ? acc.sum / acc.n : 0,
})

// One bar in a breakdown chart: the [lo, hi) range it covers, how many items
// fell in it, and the error metrics over those items' values.
export interface BucketRow {
  label: string
  lo: number
  hi: number
  count: number
  metrics: Stats
}

// Split `items` into `count` equal-width buckets along `dim` and aggregate each
// item's `values` into per-bucket error metrics. The final bucket includes its
// upper edge. `digits` controls how the [lo, hi) label is rounded.
export function bucketize(
  items: { dim: number; values: number[] }[],
  count: number,
  digits: number,
): BucketRow[] {
  if (!items.length || count < 1) return []
  const [min, max] = minMax(items.map((item) => item.dim))
  const span = max - min || 1

  return Array.from({ length: count }, (_, bucket) => {
    const lo = min + (span * bucket) / count
    const hi = min + (span * (bucket + 1)) / count
    const last = bucket === count - 1
    const acc = newAcc()
    let members = 0
    for (const item of items) {
      if (item.dim < lo || (last ? item.dim > hi : item.dim >= hi)) continue
      members += 1
      for (const value of item.values) addError(acc, value)
    }

    return { label: `[${lo.toFixed(digits)}, ${hi.toFixed(digits)})`, lo, hi, count: members, metrics: accStats(acc) }
  })
}
