<script lang="ts">
  import { Structure } from "matterviz/structure"
  import type { AnyStructure, Site } from "matterviz/structure"
  import { element_data } from "matterviz/element"
  import type { ElementSymbol } from "matterviz/element"
  import { calc_lattice_params, create_cart_to_frac, det_3x3 } from "matterviz/math"
  import type { Matrix3x3, Vec3 } from "matterviz/math"
  import type { PointMeta } from "./adapters"
  import type { AnalysisPayload } from "./payload"

  let {
    payload,
    title,
    records,
    onclose,
  }: {
    payload: AnalysisPayload
    title: string
    records: PointMeta[]
    onclose: () => void
  } = $props()
  let structureControlsOpen = $state(false)
  const selected = $derived(records[0])
  const raw = $derived(selected ? payload.raw_data?.records?.[selected.structure] : undefined)
  const symbols = new Map(element_data.map((element) => [element.number, element.symbol]))
  const lattice = $derived(createLattice(raw?.cell, raw?.pbc))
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
                properties: {},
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
    <div class="structure-viewer">
      <Structure
        {structure}
        height={structureControlsOpen ? 680 : 270}
        show_controls="hover"
        bind:controls_open={structureControlsOpen}
        show_image_atoms={false}
        lattice_props={{ show_cell_vectors: false }}
      />
    </div>
  {/if}
  {#if selected}
    <dl>
      {#each Object.entries(selected) as [key, value]}
        {#if value !== undefined && value !== null}
          <dt>{key.replaceAll("_", " ")}</dt><dd>{typeof value === "number" ? value.toPrecision(5) : value}</dd>
        {/if}
      {/each}
    </dl>
  {/if}
  {#if records.length > 1}
    <h3>Highest-error records in selection</h3>
    <ol class="inspector-records">
      {#each records.slice(0, 12) as record}
        <li>Structure {record.structure}: residual {record.residual.toPrecision(4)}</li>
      {/each}
    </ol>
  {/if}
  <button class="reset-button" onclick={onclose}>Reset active selection</button>
</aside>
