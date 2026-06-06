<script lang="ts">
  import { Structure } from "matterviz/structure"
  import type { AnyStructure, Site } from "matterviz/structure"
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
  const selected = $derived(records[0])
  const raw = $derived(selected ? payload.raw_data?.records?.[selected.structure] : undefined)
  const symbols = "X H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe".split(" ")
  const structure: AnyStructure | undefined = $derived(
    raw?.coords && raw.atomic_number
      ? {
          id: `structure-${selected?.structure}`,
          sites: raw.coords.map(
            (xyz, index): Site => ({
              xyz: xyz as [number, number, number],
              abc: xyz as [number, number, number],
              label: `${symbols[raw.atomic_number?.[index] ?? 0]}${index + 1}`,
              properties: {},
              species: [
                {
                  element: symbols[raw.atomic_number?.[index] ?? 0] as Site["species"][number]["element"],
                  occu: 1,
                  oxidation_state: 0,
                },
              ],
            }),
          ),
        }
      : undefined,
  )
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
      <Structure {structure} height={270} show_controls="hover" />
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
