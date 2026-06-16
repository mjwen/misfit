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
  // Atomic vector overlay: which quantity (none/forces; magmom etc. can be added
  // later) and which of reference/predicted to draw (either, both, or neither).
  type VectorType = "none" | "forces"
  let vectorType = $state<VectorType>("none")
  let showReference = $state(true)
  let showPredicted = $state(false)
  const REFERENCE_COLOR = "#1b9e77"
  const PREDICTED_COLOR = "#d95f02"
  // matterviz site-property key base per vector quantity (see VECTOR_KEY_PREFIXES).
  const VECTOR_KEYS: Record<Exclude<VectorType, "none">, string> = { forces: "force" }
  const refKey = $derived(vectorType === "none" ? "" : `${VECTOR_KEYS[vectorType]}_reference`)
  const predKey = $derived(vectorType === "none" ? "" : `${VECTOR_KEYS[vectorType]}_predicted`)

  const selected = $derived(records[0])
  const raw = $derived(selected ? payload.raw_data?.records?.[selected.structure] : undefined)
  const symbols = new Map(element_data.map((element) => [element.number, element.symbol]))
  const lattice = $derived(createLattice(raw?.cell, raw?.pbc))
  const vectorsAvailable = $derived(Boolean(payload.forces?.plots?.ref?.length))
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
      ? Object.entries(selected).filter(([key]) => selected.atom === undefined || !HIDDEN_FORCE_KEYS.has(key))
      : [],
  )

  // Explicit per-layer colors so each arrow matches its (same-colored) checkbox label.
  // vector_uniform_thickness keeps every arrow the same radius (only length encodes
  // magnitude).
  const sceneProps = $derived.by(() => {
    const vector_configs: Record<string, { visible: boolean; color: string; scale: null }> = {}
    if (showReference && refKey) vector_configs[refKey] = { visible: true, color: REFERENCE_COLOR, scale: null }
    if (showPredicted && predKey) vector_configs[predKey] = { visible: true, color: PREDICTED_COLOR, scale: null }
    return { vector_configs, vector_uniform_thickness: true }
  })

  // Selected structure's reference/predicted vectors keyed by atom index (forces.plots
  // is flattened over all atoms of all structures). Only scanned when an overlay is on,
  // so large payloads pay nothing while it is off.
  const vectorByAtom = $derived.by(() => {
    const map = new Map<number, { ref?: Vec3; pred?: Vec3 }>()
    if (vectorType === "none" || (!showReference && !showPredicted) || !selected) return map
    const plots = payload.forces?.plots
    if (!plots?.ref || !plots.structures || !plots.atoms) return map
    for (let index = 0; index < plots.structures.length; index++) {
      if (plots.structures[index] !== selected.structure) continue
      map.set(plots.atoms[index], { ref: plots.ref[index] as Vec3, pred: plots.pred?.[index] as Vec3 })
    }
    return map
  })

  function vectorProperties(atomIndex: number): Record<string, Vec3> {
    if (vectorType === "none") return {}
    const vectors = vectorByAtom.get(atomIndex)
    if (!vectors) return {}
    const props: Record<string, Vec3> = {}
    if (showReference && vectors.ref) props[refKey] = vectors.ref
    if (showPredicted && vectors.pred) props[predKey] = vectors.pred

    return props
  }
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
                properties: vectorProperties(index),
                species: [{ element: symbol, occu: 1, oxidation_state: 0 }],
              }
            },
          ),
          ...(lattice ? { lattice } : {}),
        }
      : undefined,
  )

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

  function renderRecordValue(key: string, value: unknown): string {
    if (typeof value !== "number") return String(value)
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
        <label>Atomic vector<SelectControl id="atomic-vector" bind:value={vectorType} options={[
          { value: "none", label: "None" },
          { value: "forces", label: "Forces" },
        ]} /></label>
        {#if vectorType !== "none"}
          <label style="color:{REFERENCE_COLOR}; accent-color:{REFERENCE_COLOR}"><input type="checkbox" bind:checked={showReference} /> Reference</label>
          <label style="color:{PREDICTED_COLOR}; accent-color:{PREDICTED_COLOR}"><input type="checkbox" bind:checked={showPredicted} /> Predicted</label>
        {/if}
      </div>
    {/if}
    <div class="structure-viewer">
      <Structure
        {structure}
        height={structureControlsOpen ? 680 : 270}
        show_controls="hover"
        bind:controls_open={structureControlsOpen}
        show_image_atoms={false}
        scene_props={sceneProps}
        lattice_props={{ show_cell_vectors: false }}
      />
    </div>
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
