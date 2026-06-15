import assert from "node:assert/strict"
import { after, test } from "node:test"
import { createServer } from "vite"

const server = await createServer({
  configFile: false,
  server: { middlewareMode: true, hmr: false },
  appType: "custom",
})
const audit = await server.ssrLoadModule("/src/lib/dataAuditAdapters.ts")
const payloadModule = await server.ssrLoadModule("/src/lib/payload.ts")
const scatter = await server.ssrLoadModule("/src/lib/scatter.ts")

after(() => server.close())

const basePayload = {
  schema_version: 2,
  provenance: {},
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

test("atoms per structure is exposed only with aligned metadata", () => {
  const quantitiesWithoutCounts = audit.availableReferenceQuantities(basePayload)
  assert.equal(quantitiesWithoutCounts.some((quantity) => quantity.value === "n_atoms"), false)

  const payloadWithCounts = structuredClone(basePayload)
  payloadWithCounts.energy.plots.n_atoms = [2, 3]
  const quantitiesWithCounts = audit.availableReferenceQuantities(payloadWithCounts)
  assert.equal(quantitiesWithCounts.some((quantity) => quantity.value === "n_atoms"), true)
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
