import type { DistributionData } from "./distribution"
import type { AnalysisPayload } from "./payload"
import type { DashboardRecord } from "./records"
import { buildScatter, type ScatterData } from "./scatter"
import { structureHasSpecies } from "./adapters"
import { REFERENCE_QUANTITIES, type ReferenceBase, type ReferenceQuantity } from "./dataAuditPresentation"
import { median, minMax } from "./stats"

const referenceRecordCache = new WeakMap<
  AnalysisPayload,
  Map<ReferenceBase, DashboardRecord[]>
>()

export function availableReferenceQuantities(payload: AnalysisPayload): ReferenceQuantity[] {
  const hasForces = Boolean(payload.forces?.plots?.ref?.length)
  const hasDistance = (payload.forces?.plots?.min_distances ?? []).some((value) => typeof value === "number")
  const hasStress = payload.stress?.available === true && Boolean(payload.stress?.plots?.ref_components?.length)
  const hasMagmom = payload.reference_magmom?.available === true && Boolean(payload.reference_magmom?.plots?.ref?.length)
  const hasEnergy = Boolean(payload.energy?.plots?.ref_per_atom?.length)
  const hasAtomCounts =
    hasEnergy && payload.energy?.plots?.n_atoms?.length === payload.energy?.plots?.ref_per_atom.length

  return REFERENCE_QUANTITIES.filter((quantity) => {
    if (quantity.value === "min_distance") return hasDistance
    if (quantity.value === "n_atoms") return hasAtomCounts
    if (quantity.base === "force") return hasForces
    if (quantity.base === "stress") return hasStress
    if (quantity.base === "magmom") {
      const scalar = payload.reference_magmom?.plots?.ref?.[0]?.length === 1
      if (!hasMagmom || quantity.value === "magmom_magnitude") return hasMagmom
      return scalar ? quantity.value === "signed_magmom" : quantity.value !== "signed_magmom"
    }

    return hasEnergy
  })
}

export function referenceRecords(
  payload: AnalysisPayload,
  base: ReferenceBase,
  subset: string,
  species: string,
): DashboardRecord[] {
  const records = rawReferenceRecords(payload, base)
  if (base === "energy") {
    return records
      .filter(
        (record) =>
          (!subset || record.subset === subset) &&
          (!species || (record.speciesList as string[]).includes(species))
      )
      .map(({ speciesList: _, ...record }) => record)
  }
  if (base === "stress") {
    return records
      .filter(
        (record) =>
          (!subset || record.subset === subset) &&
          (!species || structureHasSpecies(payload, record.structure, species))
      )
  }

  return records.filter(
    (record) => (!subset || record.subset === subset) && (!species || record.species === species)
  )
}

function rawReferenceRecords(payload: AnalysisPayload, base: ReferenceBase): DashboardRecord[] {
  let cache = referenceRecordCache.get(payload)
  if (!cache) {
    cache = new Map()
    referenceRecordCache.set(payload, cache)
  }
  const cached = cache.get(base)
  if (cached) return cached

  let records: DashboardRecord[] = []
  if (base === "energy") {
    const plots = payload.energy?.plots
    records =
      plots?.ref_per_atom.map((reference, index) => ({
        structure: plots.structures?.[index] ?? index,
        subset: plots.subsets?.[index],
        reference,
        n_atoms: plots.n_atoms?.[index],
        speciesList: plots.species?.[index] ?? []
      })) ?? []
  } else if (base === "stress") {
    const plots = payload.stress?.plots
    const rawRecords = payload.raw_data?.records ?? []
    records =
      plots?.ref_components.map((reference, index) => ({
        structure: plots.structures[index],
        component: plots.components[index],
        subset: rawRecords[plots.structures[index]]?.subset,
        reference
      })) ?? []
  } else if (base === "magmom") {
    const plots = payload.reference_magmom?.plots
    records =
      plots?.ref.map((reference, index) => ({
        structure: plots.structures[index],
        atom: plots.atoms?.[index] ?? index,
        species: plots.symbols?.[index],
        subset: plots.subsets?.[index],
        min_distance: plots.min_distances?.[index],
        magmom_magnitude_reference: plots.ref_magnitude[index],
        ...(reference.length === 1
          ? { signed_magmom_reference: reference[0] }
          : { mx_reference: reference[0], my_reference: reference[1], mz_reference: reference[2] })
      })) ?? []
  } else {
    const plots = payload.forces?.plots
    records =
      plots?.ref.map((reference, index) => ({
        structure: plots.structures[index],
        atom: plots.atoms?.[index] ?? index,
        species: plots.symbols?.[index],
        subset: plots.subsets?.[index],
        min_distance: plots.min_distances?.[index],
        magnitude_reference: plots.ref_magnitude[index],
        fx_reference: reference[0],
        fy_reference: reference[1],
        fz_reference: reference[2]
      })) ?? []
  }
  cache.set(base, records)

  return records
}

export function filterReferenceRecordsBySelection(
  records: DashboardRecord[],
  matches: DashboardRecord[],
  quantity: ReferenceQuantity
): DashboardRecord[] {
  const structures = new Set(matches.map((record) => record.structure))
  const atoms = new Set(
    matches
      .filter((record) => record.atom !== undefined)
      .map((record) => `${record.structure}-${record.atom}`)
  )
  const components = new Set(
    matches
      .filter((record) => record.component !== undefined)
      .map((record) => `${record.structure}-${record.component}`)
  )

  return records.filter((record) => {
    if (quantity.level === "atom" && record.atom !== undefined) {
      return atoms.has(`${record.structure}-${record.atom}`)
    }
    if (quantity.base === "stress" && record.component !== undefined) {
      return components.has(`${record.structure}-${record.component}`)
    }

    return structures.has(record.structure)
  })
}

export const referenceValue = (record: DashboardRecord, quantity: ReferenceQuantity): number => {
  const raw = record[quantity.valueKey]

  return typeof raw === "number" ? raw : NaN
}

export function referenceUnit(payload: AnalysisPayload, quantity: ReferenceQuantity): string | undefined {
  if (quantity.unit !== undefined) return quantity.unit || undefined

  return quantity.unitKey ? payload.units?.[quantity.unitKey] : undefined
}

export function referenceDistribution(
  payload: AnalysisPayload,
  quantity: ReferenceQuantity,
  records: DashboardRecord[],
): DistributionData {
  const values = records
    .map((record) => referenceValue(record, quantity))
    .filter(Number.isFinite)

  return { label: quantity.label, labelHtml: quantity.axisLabel, unit: referenceUnit(payload, quantity), values }
}

export interface ReferenceStats {
  count: number
  min: number
  max: number
  mean: number
  median: number
  std: number
}

export function referenceStats(values: number[]): ReferenceStats {
  if (!values.length) return { count: 0, min: 0, max: 0, mean: 0, median: 0, std: 0 }
  const [min, max] = minMax(values)
  const mean = values.reduce((sum, value) => sum + value, 0) / values.length
  const variance = values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / values.length

  return { count: values.length, min, max, mean, median: median(values), std: Math.sqrt(variance) }
}

export function referenceOutliers(
  records: DashboardRecord[],
  quantity: ReferenceQuantity,
  count: number,
): DashboardRecord[] {
  const points = records.filter((record) => Number.isFinite(referenceValue(record, quantity)))
  if (quantity.value === "min_distance") {
    return points
      .toSorted((left, right) => referenceValue(left, quantity) - referenceValue(right, quantity))
      .slice(0, count)
  }
  const mean = referenceStats(points.map((point) => referenceValue(point, quantity))).mean

  return points
    .toSorted(
      (left, right) =>
        Math.abs(referenceValue(right, quantity) - mean) - Math.abs(referenceValue(left, quantity) - mean),
    )
    .slice(0, count)
}

export interface CoverageRow {
  symbol: string
  count: number
  structures: number
  mean: number
  median: number
  mean_magmom?: number
  median_magmom?: number
}

// Group a per-atom magnitude value by element symbol, skipping non-finite entries.
function magnitudesBySymbol(records: DashboardRecord[], key: string): Map<string, number[]> {
  const bySymbol = new Map<string, number[]>()
  for (const record of records) {
    const symbol = record.species
    const magnitude = Number(record[key])
    if (!symbol || !Number.isFinite(magnitude)) continue
    const values = bySymbol.get(symbol) ?? []
    values.push(magnitude)
    bySymbol.set(symbol, values)
  }

  return bySymbol
}

// Per-element coverage from force records, optionally enriched with mean/median input
// magmom magnitude (‖M‖) when reference magmom records are supplied.
export function referenceCoverageRows(
  records: DashboardRecord[],
  magmomRecords: DashboardRecord[] = [],
): CoverageRow[] {
  const aggregate = new Map<string, { magnitudes: number[]; structures: Set<number> }>()
  for (const record of records) {
    const symbol = record.species
    const magnitude = Number(record.magnitude_reference)
    if (!symbol || !Number.isFinite(magnitude)) continue
    const entry = aggregate.get(symbol) ?? { magnitudes: [], structures: new Set<number>() }
    entry.magnitudes.push(magnitude)
    entry.structures.add(record.structure)
    aggregate.set(symbol, entry)
  }
  const magmomBySymbol = magnitudesBySymbol(magmomRecords, "magmom_magnitude_reference")

  return [...aggregate.entries()].map(([symbol, { magnitudes, structures }]) => {
    const magmoms = magmomBySymbol.get(symbol)

    return {
      symbol,
      count: magnitudes.length,
      structures: structures.size,
      mean: magnitudes.reduce((sum, value) => sum + value, 0) / magnitudes.length,
      median: median(magnitudes),
      ...(magmoms?.length
        ? { mean_magmom: magmoms.reduce((sum, value) => sum + value, 0) / magmoms.length, median_magmom: median(magmoms) }
        : {}),
    }
  })
}

export function referenceScatter(
  payload: AnalysisPayload,
  records: DashboardRecord[],
  xQuantity: ReferenceQuantity,
  yQuantity: ReferenceQuantity,
): ScatterData {
  const axis = (quantity: ReferenceQuantity) => ({
    valueKey: quantity.valueKey,
    label: quantity.label,
    axisLabel: quantity.axisLabel,
    unit: referenceUnit(payload, quantity),
  })

  return buildScatter(records, axis(xQuantity), axis(yQuantity))
}
