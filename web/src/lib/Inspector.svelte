<script lang="ts">
  import { Structure } from "matterviz/structure"
  import type { AnyStructure, Site } from "matterviz/structure"
  import { element_data } from "matterviz/element"
  import type { ElementSymbol } from "matterviz/element"
  import { calc_lattice_params, create_cart_to_frac, det_3x3 } from "matterviz/math"
  import type { Matrix3x3, Vec3 } from "matterviz/math"
  import katex from "katex"
  import type { DashboardRecord } from "./records"
  import type { AnalysisPayload } from "./payload"
  import { recordLabelTex } from "./propertyPresentation"
  import SelectControl from "./SelectControl.svelte"

  let {
    payload,
    title,
    records,
    onclose,
  }: {
    payload: AnalysisPayload
    title: string
    records: DashboardRecord[]
    onclose: () => void
  } = $props()
  let structureControlsOpen = $state(false)
  let hoveredSiteIdx = $state<number | null>(null)
  // Atomic vector overlay: which quantity and which of reference/predicted to draw.
  type VectorType = "none" | "forces" | "magmom" | "magnetic_forces"
  let vectorType = $state<VectorType>("none")
  let showReference = $state(true)
  let showPredicted = $state(false)
  const REFERENCE_COLOR = "#1b9e77"
  const PREDICTED_COLOR = "#d95f02"
  type VectorOption = { value: VectorType; label: string }
  // matterviz site-property key base per vector quantity (see VECTOR_KEY_PREFIXES).
  const VECTOR_KEYS: Record<Exclude<VectorType, "none">, { ref: string; pred: string }> = {
    forces: { ref: "force_reference", pred: "force_predicted" },
    magmom: { ref: "magmom_reference", pred: "magmom_predicted" },
    magnetic_forces: { ref: "force_magnetic_reference", pred: "force_magnetic_predicted" },
  }
  // Display name and payload unit key per vector quantity, used by the hover readout below
  // (MatterViz's own atom tooltip is hardcoded and cannot show site properties).
  const VECTOR_LABELS: Record<Exclude<VectorType, "none">, string> = {
    forces: "Force",
    magmom: "Magmom",
    magnetic_forces: "Magnetic force",
  }
  const VECTOR_UNIT_KEYS: Record<Exclude<VectorType, "none">, string> = {
    forces: "force",
    magmom: "magmom",
    magnetic_forces: "magnetic_force",
  }

  const selected = $derived(records[0])
  const raw = $derived(selected ? payload.raw_data?.records?.[selected.structure] : undefined)
  const symbols = new Map(element_data.map((element) => [element.number, element.symbol]))
  const lattice = $derived(createLattice(raw?.cell, raw?.pbc))
  const forceVectorsAvailable = $derived(Boolean(payload.forces?.plots?.ref?.length))
  const magmomVectorsAvailable = $derived(payload.reference_magmom?.plots?.ref?.[0]?.length === 3)
  const magneticForceVectorsAvailable = $derived(isVec3(payload.magnetic_forces?.plots?.ref?.[0]))
  // Magmom is an input/reference quantity with no prediction, so its overlay offers no
  // predicted vectors.
  const selectedVectorHasPrediction = $derived(vectorType !== "magmom")
  const vectorOptions = $derived.by(() => {
    const options: VectorOption[] = [{ value: "none", label: "None" }]
    if (forceVectorsAvailable) options.push({ value: "forces", label: "Forces" })
    if (magmomVectorsAvailable) options.push({ value: "magmom", label: "Magmom" })
    if (magneticForceVectorsAvailable) options.push({ value: "magnetic_forces", label: "Magnetic forces" })

    return options
  })
  const vectorsAvailable = $derived(vectorOptions.length > 1)
  $effect(() => {
    if (!vectorOptions.some((option) => option.value === vectorType)) vectorType = "none"
    if (!selectedVectorHasPrediction) showPredicted = false
  })
  const INSPECTOR_LABELS: Record<string, string> = {
    structure: "Id",
    n_atoms: katex.renderToString(String.raw`N_a`, { displayMode: false, throwOnError: false }),
  }
  const INTEGER_KEYS = new Set(["structure", "atom", "atomic_number", "n_atoms"])
  const renderRecordLabel = (key: string) => {
    const label = INSPECTOR_LABELS[key]
    if (label) return label
    const tex = selected ? recordLabelTex(selected, key) : undefined

    return tex
      ? katex.renderToString(tex, { displayMode: false, throwOnError: false })
      : key.replaceAll("_", " ")
  }
  // A force record carries the view's generic reference/prediction/residual/component as
  // well as the full per-component decomposition (magnitude_*, fx_*, …). For magnitude-view
  // records the former just duplicate the magnitude_* rows, so hide them; the decomposition
  // fields already cover the same information. Energy/stress records have no decomposition,
  // so their reference/prediction/residual must stay.
  const HIDDEN_FORCE_KEYS = new Set(["component", "reference", "prediction", "residual"])
  const entries = $derived(
    selected
      ? Object.entries(selected).filter(([key]) => !("magnitude_reference" in selected) || !HIDDEN_FORCE_KEYS.has(key))
      : [],
  )

  // Explicit per-layer colors so each arrow matches its (same-colored) checkbox label.
  // vector_uniform_thickness keeps every arrow the same radius (only length encodes
  // magnitude). Include all known keys as invisible by default so MatterViz does not
  // auto-enable every vector property attached to the structure.
  const sceneProps = $derived.by(() => {
    const vector_configs: Record<string, { visible: boolean; color: string; scale: null }> = {}
    for (const keys of Object.values(VECTOR_KEYS)) {
      vector_configs[keys.ref] = { visible: false, color: REFERENCE_COLOR, scale: null }
      vector_configs[keys.pred] = { visible: false, color: PREDICTED_COLOR, scale: null }
    }
    if (vectorType !== "none") {
      const keys = VECTOR_KEYS[vectorType]
      vector_configs[keys.ref].visible = showReference
      vector_configs[keys.pred].visible = showPredicted
    }
    return { vector_configs, vector_uniform_thickness: true }
  })

  // Selected structure's reference/predicted vectors keyed by atom index. MatterViz uses
  // the same site properties both for vector arrows and for its internal vector controls.
  const vectorPropertiesByAtom = $derived.by(() => {
    const map = new Map<number, Record<string, Vec3>>()
    if (!selected) return map

    addVectorPlots(map, payload.forces?.plots, selected.structure, VECTOR_KEYS.forces)
    addVectorPlots(map, payload.magnetic_forces?.plots, selected.structure, VECTOR_KEYS.magnetic_forces)
    addVectorPlots(map, payload.reference_magmom?.plots, selected.structure, VECTOR_KEYS.magmom, false)

    return map
  })

  const structure: AnyStructure | undefined = $derived(
    raw?.coords &&
      raw.atomic_number &&
      raw.coords.length === raw.atomic_number.length &&
      raw.atomic_number.every((atomicNumber) => symbols.has(atomicNumber))
      ? {
          id: `structure-${selected?.structure}`,
          sites: raw.coords.map(
            (xyz, index): Site => {
              const symbol = symbols.get(raw.atomic_number?.[index] ?? 0) as ElementSymbol
              const cartesian = xyz as Vec3

              return {
                xyz: cartesian,
                abc: lattice ? create_cart_to_frac(lattice.matrix)(cartesian) : [0, 0, 0],
                label: `${symbol}${index + 1}`,
                properties: vectorPropertiesByAtom.get(index) ?? {},
                species: [{ element: symbol, occu: 1, oxidation_state: 0 }],
              }
            },
          ),
          ...(lattice ? { lattice } : {}),
        }
      : undefined,
  )

  // Per-atom vector site properties for the atom currently hovered in the 3D view. Shown as
  // a readout because MatterViz's atom tooltip is hardcoded and ignores site properties.
  const hoveredSiteLabel = $derived(
    hoveredSiteIdx == null ? undefined : structure?.sites?.[hoveredSiteIdx]?.label,
  )
  const hoveredAtomVectors = $derived.by(() => {
    if (hoveredSiteIdx == null) return []
    const index = hoveredSiteIdx
    const props = vectorPropertiesByAtom.get(index) ?? {}
    const rows: { label: string; vec: Vec3; magnitude: number; unit?: string }[] = []
    const push = (label: string, vec: unknown, unitKey: string) => {
      if (isVec3(vec)) rows.push({ label, vec, magnitude: norm(vec), unit: payload.units?.[unitKey] })
    }
    push(VECTOR_LABELS.forces, props[VECTOR_KEYS.forces.ref], VECTOR_UNIT_KEYS.forces)
    push(`${VECTOR_LABELS.forces} (predicted)`, props[VECTOR_KEYS.forces.pred], VECTOR_UNIT_KEYS.forces)
    // Magnetic moment comes straight from the structure's input record, so it shows whenever
    // the dataset carries magmom -- independent of the overlay's "magnetized" availability gate.
    push(VECTOR_LABELS.magmom, (raw?.magmom as number[][] | undefined)?.[index], VECTOR_UNIT_KEYS.magmom)
    push(VECTOR_LABELS.magnetic_forces, props[VECTOR_KEYS.magnetic_forces.ref], VECTOR_UNIT_KEYS.magnetic_forces)
    push(`${VECTOR_LABELS.magnetic_forces} (predicted)`, props[VECTOR_KEYS.magnetic_forces.pred], VECTOR_UNIT_KEYS.magnetic_forces)

    return rows
  })

  function createLattice(cell: number[][] | undefined, pbc: boolean[] | undefined) {
    if (
      !cell ||
      cell.length !== 3 ||
      !cell.every((vector) => vector.length === 3 && vector.every(Number.isFinite)) ||
      !pbc?.some(Boolean)
    ) {
      return undefined
    }
    const matrix = cell as Matrix3x3
    if (Math.abs(det_3x3(matrix)) < 1e-12) return undefined
    const periodicity = pbc?.length === 3 ? (pbc as [boolean, boolean, boolean]) : undefined
    if (!periodicity) return undefined

    return { matrix, ...calc_lattice_params(matrix), pbc: periodicity }
  }

  function addVectorPlots(
    map: Map<number, Record<string, Vec3>>,
    plots: { ref?: number[][]; pred?: number[][]; structures?: number[]; atoms?: number[] } | undefined,
    structureIndex: number,
    keys: { ref: string; pred: string },
    includePrediction = true,
  ) {
    if (!plots?.ref || !plots.structures || !plots.atoms) return
    for (let index = 0; index < plots.ref.length; index++) {
      if (plots.structures[index] !== structureIndex) continue
      const atomIndex = plots.atoms[index]
      const props = map.get(atomIndex) ?? {}
      const reference = plots.ref[index]
      const prediction = plots.pred?.[index]
      if (isVec3(reference)) props[keys.ref] = reference
      if (includePrediction && isVec3(prediction)) props[keys.pred] = prediction
      map.set(atomIndex, props)
    }
  }

  function norm(vec: Vec3): number {
    return Math.sqrt(vec[0] ** 2 + vec[1] ** 2 + vec[2] ** 2)
  }

  function isVec3(value: unknown): value is Vec3 {
    return (
      Array.isArray(value) &&
      value.length === 3 &&
      value.every((item) => typeof item === "number" && Number.isFinite(item))
    )
  }

  function renderRecordValue(key: string, value: unknown): string {
    if (typeof value !== "number") return String(value)
    // Atom indices are stored 0-based; display them 1-based.
    if (key === "atom") return (Math.round(value) + 1).toLocaleString()
    if (INTEGER_KEYS.has(key)) return Math.round(value).toLocaleString()

    return value.toPrecision(5)
  }
</script>

<aside class="inspector">
  <div class="inspector-heading">
    <div>
      <p class="eyebrow">Linked inspector</p>
      <h2>{title}</h2>
    </div>
    <button class="icon-button" aria-label="Close inspector" onclick={onclose}>×</button>
  </div>
  {#if structure}
    {#if vectorsAvailable}
      <div class="plot-controls">
        <label>Atomic vector<SelectControl id="atomic-vector" bind:value={vectorType} options={vectorOptions} /></label>
        {#if vectorType !== "none"}
          <label style="color:{REFERENCE_COLOR}; accent-color:{REFERENCE_COLOR}"><input type="checkbox" bind:checked={showReference} /> Reference</label>
          {#if selectedVectorHasPrediction}
            <label style="color:{PREDICTED_COLOR}; accent-color:{PREDICTED_COLOR}"><input type="checkbox" bind:checked={showPredicted} /> Predicted</label>
          {/if}
        {/if}
      </div>
    {/if}
    <div class="structure-viewer">
      <Structure
        {structure}
        height={structureControlsOpen ? 680 : 270}
        show_controls="hover"
        bind:controls_open={structureControlsOpen}
        bind:hovered_site_idx={hoveredSiteIdx}
        show_image_atoms={false}
        scene_props={sceneProps}
        lattice_props={{ show_cell_vectors: false }}
      />
    </div>
    {#if hoveredAtomVectors.length}
      <dl class="hover-readout">
        <div class="hover-atom"><dt>Atom</dt><dd>{hoveredSiteLabel ?? (hoveredSiteIdx ?? 0) + 1}</dd></div>
        {#each hoveredAtomVectors as row}
          <div>
            <dt>{row.label}</dt>
            <dd>({row.vec[0].toPrecision(4)}, {row.vec[1].toPrecision(4)}, {row.vec[2].toPrecision(4)}){row.unit ? ` ${row.unit}` : ""} · ‖·‖ = {row.magnitude.toPrecision(4)}{row.unit ? ` ${row.unit}` : ""}</dd>
          </div>
        {/each}
      </dl>
    {/if}
  {/if}
  {#if selected}
    <dl>
      {#each entries as [key, value]}
        {#if value !== undefined && value !== null}
          <dt class:math-label={Boolean(recordLabelTex(selected, key)) || key === "n_atoms"}>{@html renderRecordLabel(key)}</dt><dd>{renderRecordValue(key, value)}</dd>
        {/if}
      {/each}
    </dl>
  {/if}
  {#if records.length > 1}
    <h3>Selected records</h3>
    <ol class="inspector-records">
      {#each records.slice(0, 12) as record}
        <li>
          Id {renderRecordValue("structure", record.structure)}
          {#if typeof record.residual === "number"}: residual {record.residual.toPrecision(4)}{/if}
        </li>
      {/each}
    </ol>
  {/if}
  <button class="reset-button" onclick={onclose}>Reset active selection</button>
</aside>

<style>
  .hover-readout {
    margin: 0.5rem 0 0;
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    font-size: 0.8rem;
    line-height: 1.35;
  }
  .hover-readout div {
    display: flex;
    gap: 0.5rem;
  }
  .hover-readout dt {
    flex: 0 0 9rem;
    color: #52635b;
  }
  .hover-readout dd {
    margin: 0;
    font-variant-numeric: tabular-nums;
  }
  .hover-readout .hover-atom dd {
    font-weight: 600;
  }
</style>
