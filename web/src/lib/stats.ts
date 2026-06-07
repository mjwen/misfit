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
