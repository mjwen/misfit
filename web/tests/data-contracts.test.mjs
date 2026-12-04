import assert from "node:assert/strict"
import { after, test } from "node:test"
import { createServer } from "vite"

const server = await createServer({
  configFile: false,
  server: { middlewareMode: true, hmr: false },
  appType: "custom",
})
const audit = await server.ssrLoadModule("/src/lib/dataAuditAdapters.ts")
const adapters = await server.ssrLoadModule("/src/lib/adapters.ts")
const presentation = await server.ssrLoadModule("/src/lib/dataAuditPresentation.ts")
const payloadModule = await server.ssrLoadModule("/src/lib/payload.ts")
const scatter = await server.ssrLoadModule("/src/lib/scatter.ts")

after(() => server.close())

const basePayload = {
  provenance: {
    structures_analyzed: 2,
    atoms_analyzed: 3,
    prediction_properties: {
      energy: true,
      forces: true,
      stress: false,
      magnetic_forces: false,
    },
  },
  energy: {
    plots: {
      ref_per_atom: [-1, -2],
      pred_per_atom: [-0.9, -2.1],
      structures: [10, 11],
      subsets: ["train", "test"],
      species: [["Si"], ["O"]],
    },
  },
  forces: {
    plots: {
      ref: [[1, 0, 0], [0, 2, 0], [0, 0, 3]],
      pred: [[1, 0, 0], [0, 2, 0], [0, 0, 3]],
      ref_magnitude: [1, 2, 3],
      pred_magnitude: [1, 2, 3],
      structures: [10, 10, 11],
      atoms: [0, 1, 0],
      symbols: ["Si", "O", "O"],
      subsets: ["train", "train", "test"],
      min_distances: [2, 1.5, 1],
    },
  },
}

test("scatter selection keeps coordinates and records intrinsically aligned", () => {
  const records = [{ structure: 1, residual: 0.1 }, { structure: 2, residual: 0.8 }]
  const data = {
    label: "test",
    xLabel: "x",
    yLabel: "y",
    points: [
      { x: 1, y: 1, record: records[0] },
      { x: 2, y: 2, record: records[1] },
    ],
    rankSelection: (record) => Math.abs(record.residual),
  }

  assert.deepEqual(scatter.recordsInScatterBin(data, [0, 3], [0, 3]), [records[1], records[0]])
  assert.deepEqual(scatter.recordsInScatterBin(data, [0, 1.5], [0, 1.5]), [records[0]])
})

test("reference coverage honors subset and species filters", () => {
  const trainRecords = audit.referenceRecords(basePayload, "force", "train", "")
  assert.deepEqual(audit.referenceCoverageRows(trainRecords), [
    { symbol: "Si", count: 1, structures: 1, mean: 1, median: 1 },
    { symbol: "O", count: 1, structures: 1, mean: 2, median: 2 },
  ])

  const oxygenRecords = audit.referenceRecords(basePayload, "force", "", "O")
  assert.deepEqual(audit.referenceCoverageRows(oxygenRecords), [
    { symbol: "O", count: 2, structures: 2, mean: 2.5, median: 2.5 },
  ])
})

test("global filters apply to metric and breakdown summaries", () => {
  const forceRows = adapters.forceMetricsRows(basePayload, "train", "O")
  assert.equal(forceRows.find((row) => row.label === "All components")?.mae, 0)

  const filteredEnergy = adapters.energyMetricsRows(basePayload, "test", "O")
  assert.equal(filteredEnergy.length, 1)
  assert.equal(filteredEnergy[0].mae, 0.10000000000000009)

  const filteredEnergySpecies = adapters.energySpeciesRows(basePayload, "test", "O")
  assert.deepEqual(filteredEnergySpecies.map((row) => row.symbol), ["O"])

  const filteredForceSpecies = adapters.forceSpeciesRows(basePayload, "train", "O")
  assert.deepEqual(filteredForceSpecies.map((row) => row.symbol), ["O"])
  assert.equal(filteredForceSpecies[0].count, 1)
})

test("numerical range filters apply across records, metrics, and breakdowns", () => {
  const energyRange = { valueKey: "reference", min: -1.1, max: -0.9 }
  const energyRecords = adapters.correlationRecords(basePayload, "energy", "", "", energyRange)
  assert.deepEqual(energyRecords.map((record) => record.structure), [10])
  assert.deepEqual(
    adapters.energySpeciesRows(basePayload, "", "", energyRange).map((row) => row.symbol),
    ["Si"]
  )
  assert.equal(adapters.energyErrorBuckets(basePayload, 2, "reference", "", "", energyRange).reduce(
    (total, bucket) => total + bucket.count,
    0
  ), 1)

  const forcePayload = structuredClone(basePayload)
  forcePayload.forces.plots.pred[1] = [0, 3, 0]
  forcePayload.forces.plots.pred_magnitude[1] = 3
  const forceRange = { valueKey: "min_distance", min: 1.4, max: 1.6 }
  const forceMetrics = adapters.forceMetricsRows(forcePayload, "", "", forceRange)
  assert.equal(forceMetrics.find((row) => row.label === "Magnitude")?.mae, 1)
  assert.deepEqual(
    adapters.forceSpeciesRows(forcePayload, "", "", "magnitude", forceRange).map(
      (row) => [row.symbol, row.count]
    ),
    [["O", 1]]
  )
})

test("subset, species, and numerical range filters intersect", () => {
  const matchingRange = { valueKey: "min_distance", min: 1.4, max: 1.6 }
  const excludedRange = { valueKey: "min_distance", min: 1.9, max: 2.1 }

  assert.deepEqual(
    adapters
      .correlationRecords(basePayload, "forces", "train", "O", matchingRange)
      .map((record) => [record.structure, record.atom]),
    [[10, 1]]
  )
  assert.equal(
    adapters.correlationRecords(basePayload, "forces", "train", "O", excludedRange).length,
    0
  )
})

test("data-audit range selections propagate across record granularities", () => {
  const quantities = audit.availableReferenceQuantities(basePayload)
  const energyQuantity = quantities.find((quantity) => quantity.value === "energy_per_atom")
  const forceQuantity = quantities.find((quantity) => quantity.value === "force_magnitude")
  const energyRecords = audit.referenceRecords(basePayload, "energy", "", "")
  const forceRecords = audit.referenceRecords(basePayload, "force", "", "")

  const matchingStructures = energyRecords.filter((record) => record.reference > -1.5)
  assert.deepEqual(
    audit
      .filterReferenceRecordsBySelection(forceRecords, matchingStructures, energyQuantity)
      .map((record) => [record.structure, record.atom]),
    [[10, 0], [10, 1]]
  )

  const matchingAtoms = forceRecords.filter((record) => record.min_distance === 1)
  assert.deepEqual(
    audit
      .filterReferenceRecordsBySelection(energyRecords, matchingAtoms, forceQuantity)
      .map((record) => record.structure),
    [11]
  )
})

test("force species rows aggregate the selected quantity", () => {
  const magnitudeRows = adapters.forceSpeciesRows(basePayload, "", "", "magnitude")
  assert.deepEqual(magnitudeRows.map((row) => row.symbol).sort(), ["O", "Si"])
  // Predictions equal references in basePayload, so every quantity's error is zero, and the
  // count is the number of contributing atoms (1 Si, 2 O).
  assert.ok(magnitudeRows.every((row) => row.mae === 0))
  assert.equal(magnitudeRows.find((row) => row.symbol === "O")?.count, 2)
})

test("correlation scatter pairs two tab quantities", () => {
  const quantities = adapters.correlationQuantities(basePayload, "energy")
  assert.deepEqual(quantities.map((q) => q.value), ["reference", "prediction", "residual", "n_atoms"])

  const records = adapters.correlationRecords(basePayload, "energy", "", "")
  const data = adapters.correlationScatter(
    records,
    quantities.find((q) => q.value === "reference"),
    quantities.find((q) => q.value === "residual"),
  )
  assert.equal(data.points.length, 2)
  // residual = prediction − reference; structure 10: -0.9 − (-1) = 0.1, x = reference = -1.
  const point = data.points.find((pt) => pt.record.structure === 10)
  assert.equal(point.x, -1)
  assert.ok(Math.abs(point.y - 0.1) < 1e-9)

  // Forces expose ‖F‖/Fx/Fy/Fz as reference/prediction/error plus min-neighbor distance.
  const forceQuantities = adapters.correlationQuantities(basePayload, "forces").map((q) => q.value)
  assert.ok(forceQuantities.includes("magnitude_residual"))
  assert.ok(forceQuantities.includes("min_distance"))
})

test("input magmom is exposed as reference quantities and enriches coverage", () => {
  const withMagmom = structuredClone(basePayload)
  withMagmom.reference_magmom = {
    available: true,
    plots: {
      ref: [[0, 0, 3], [0, 0, 1], [0, 0, 5]],
      ref_magnitude: [3, 1, 5],
      structures: [10, 10, 11],
      atoms: [0, 1, 0],
      symbols: ["Si", "O", "O"],
      subsets: ["train", "train", "test"],
      min_distances: [2, 1.5, 1],
    },
  }

  const quantities = audit.availableReferenceQuantities(withMagmom)
  assert.deepEqual(
    quantities.filter((quantity) => quantity.base === "magmom").map((quantity) => quantity.value),
    ["magmom_magnitude", "mx", "my", "mz"],
  )

  const magmomRecords = audit.referenceRecords(withMagmom, "magmom", "", "")
  assert.equal(magmomRecords.length, 3)
  assert.deepEqual(magmomRecords[2], {
    structure: 11,
    atom: 0,
    species: "O",
    subset: "test",
    min_distance: 1,
    magmom_magnitude_reference: 5,
    mx_reference: 0,
    my_reference: 0,
    mz_reference: 5,
  })

  const forceRecords = audit.referenceRecords(withMagmom, "force", "", "")
  assert.deepEqual(audit.referenceCoverageRows(forceRecords, magmomRecords), [
    { symbol: "Si", count: 1, structures: 1, mean: 1, median: 1, mean_magmom: 3, median_magmom: 3 },
    { symbol: "O", count: 2, structures: 2, mean: 2.5, median: 2.5, mean_magmom: 3, median_magmom: 3 },
  ])
})

test("per-atom outlier columns expose every per-atom reference value at once", () => {
  const atomQuantities = presentation.REFERENCE_QUANTITIES.filter((quantity) => quantity.level === "atom")
  const columns = presentation.referenceGroupColumns(atomQuantities, true)
  const keys = columns.map((column) => column.key)

  // Leading identity columns, then one value column per per-atom quantity (force, magmom,
  // min distance) so the table shows all per-atom reference values together.
  assert.deepEqual(keys.slice(0, 4), ["structure", "subset", "atom", "species"])
  for (const quantity of atomQuantities) assert.ok(keys.includes(quantity.valueKey), `missing ${quantity.valueKey}`)
})

test("atoms per structure is exposed only with aligned metadata", () => {
  const quantitiesWithoutCounts = audit.availableReferenceQuantities(basePayload)
  assert.equal(quantitiesWithoutCounts.some((quantity) => quantity.value === "n_atoms"), false)

  const payloadWithCounts = structuredClone(basePayload)
  payloadWithCounts.energy.plots.n_atoms = [2, 3]
  const quantitiesWithCounts = audit.availableReferenceQuantities(payloadWithCounts)
  assert.equal(quantitiesWithCounts.some((quantity) => quantity.value === "n_atoms"), true)
})

test("reference-only payloads keep counts but expose no prediction analysis", () => {
  const referenceOnly = structuredClone(basePayload)
  delete referenceOnly.energy.plots.pred_per_atom
  delete referenceOnly.forces.plots.pred
  delete referenceOnly.forces.plots.pred_magnitude
  referenceOnly.provenance.prediction_properties = {
    energy: false,
    forces: false,
    stress: false,
    magnetic_forces: false,
  }
  referenceOnly.energy.plots.n_atoms = [2, 1]
  referenceOnly.stress = {
    available: true,
    plots: {
      ref_components: [1, 2],
      structures: [10, 11],
      components: ["xx", "xx"],
    },
  }

  assert.equal(referenceOnly.provenance.structures_analyzed, 2)
  assert.equal(referenceOnly.provenance.atoms_analyzed, 3)
  assert.equal(payloadModule.hasEnergyPredictions(referenceOnly), false)
  assert.equal(payloadModule.hasForcePredictions(referenceOnly), false)
  assert.equal(payloadModule.hasStressPredictions(referenceOnly), false)
  assert.equal(audit.referenceRecords(referenceOnly, "force", "", "").length, 3)
})

test("payload loading rejects missing force structure mappings and misaligned atom counts", async () => {
  const missingStructures = structuredClone(basePayload)
  delete missingStructures.forces.plots.structures
  await assert.rejects(
    payloadModule.readPayload({ name: "missing.json", text: async () => JSON.stringify(missingStructures) }),
    /Force plot and metadata arrays are misaligned/,
  )

  const misalignedCounts = structuredClone(basePayload)
  misalignedCounts.energy.plots.n_atoms = [2]
  await assert.rejects(
    payloadModule.readPayload({ name: "misaligned.json", text: async () => JSON.stringify(misalignedCounts) }),
    /Energy metadata and reference arrays are misaligned/,
  )
})

test("collinear magnetic forces retain their sign and atom identity after filtering", () => {
  const payload = { magnetic_forces: { plots: {
    ref: [[2], [-1]], pred: [[3], [1]], structures: [0, 1], atoms: [3, 0],
    symbols: ["Fe", "Ni"], subsets: ["a", "b"],
  } }, units: { magnetic_force: "eV/μB" } }
  const { data, metrics } = adapters.collinearForceComparison(payload, "b", "Ni")
  assert.deepEqual(data.points, [{
    reference: -1, prediction: 1, residual: 2, structure: 1, atom: 0, species: "Ni", subset: "b",
  }])
  assert.equal(metrics[0].mbe, 2)
})

test("collinear moment audits expose the signed scalar and its magnitude", () => {
  const payload = { reference_magmom: { available: true, plots: {
    ref: [[-2]], ref_magnitude: [2], structures: [0],
  } } }
  const quantities = audit.availableReferenceQuantities(payload).map(q => q.value)
  assert.deepEqual(quantities.sort(), ["magmom_magnitude", "signed_magmom"])
  assert.equal(audit.referenceRecords(payload, "magmom", "", "")[0].signed_magmom_reference, -2)
})
