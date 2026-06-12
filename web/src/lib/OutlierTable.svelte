<script lang="ts">
  import katex from "katex"
  import type { PointMeta } from "./adapters"
  import { formatMetric } from "./payload"
  import type { OutlierColumn, PropertyTab } from "./propertyPresentation"

  let {
    property,
    records,
    columns,
    orders = $bindable({ energy: [], forces: [], stress: [] }),
    onselect,
  }: {
    property: PropertyTab
    records: PointMeta[]
    columns: OutlierColumn[]
    orders?: Record<PropertyTab, string[]>
    onselect: (record: PointMeta) => void
  } = $props()

  let dragged = $state("")
  let dropTarget = $state("")
  let dropAfter = $state(false)
  const orderedColumns = $derived.by(() => {
    const order = orders[property]
    const ordered = order
      .map((key) => columns.find((column) => column.key === key))
      .filter((column) => column !== undefined)
    const unordered = columns.filter((column) => !order.includes(column.key))

    return [...ordered, ...unordered]
  })
  const renderTex = (tex: string) => katex.renderToString(tex, { displayMode: false, throwOnError: false })

  function value(record: PointMeta, column: OutlierColumn): string {
    const raw = record[column.key]
    if (column.numeric) return formatMetric(typeof raw === "number" ? raw : undefined)

    return raw == null || raw === "" ? "—" : String(raw)
  }

  function startDrag(event: DragEvent, key: string) {
    dragged = key
    event.dataTransfer?.setData("text/plain", key)
    if (event.dataTransfer) event.dataTransfer.effectAllowed = "move"
  }

  function moveOver(event: DragEvent, key: string) {
    if (!dragged || key === dragged) return
    event.preventDefault()
    const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
    dropTarget = key
    dropAfter = event.clientX > rect.left + rect.width / 2
    if (event.dataTransfer) event.dataTransfer.dropEffect = "move"
  }

  function drop(event: DragEvent, targetKey: string) {
    event.preventDefault()
    if (!dragged) return
    const keys = orderedColumns.map((column) => column.key).filter((key) => key !== dragged)
    const targetIndex = keys.indexOf(targetKey)
    keys.splice(targetIndex + (dropAfter ? 1 : 0), 0, dragged)
    orders[property] = keys
    finishDrag()
  }

  function finishDrag() {
    dragged = ""
    dropTarget = ""
    dropAfter = false
  }
</script>

<div class="table-wrap outlier-table-wrap">
  <table>
    <thead>
      <tr>
        {#each orderedColumns as column (column.key)}
          <th
            draggable="true"
            aria-label={`${column.label}; drag to reorder`}
            class="draggable-column"
            class:numeric-column={column.numeric}
            class:dragging-column={dragged === column.key}
            class:drop-before={dropTarget === column.key && !dropAfter}
            class:drop-after={dropTarget === column.key && dropAfter}
            ondragstart={(event) => startDrag(event, column.key)}
            ondragover={(event) => moveOver(event, column.key)}
            ondrop={(event) => drop(event, column.key)}
            ondragend={finishDrag}
          >
            {#if column.labelTex}{@html renderTex(column.labelTex)}{:else}{column.label}{/if}
          </th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each records as record}
        <tr onclick={() => onselect(record)}>
          {#each orderedColumns as column}
            <td class:numeric-column={column.numeric}>{value(record, column)}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  .outlier-table-wrap {
    width: fit-content;
    max-width: 62rem;
    margin-inline: auto;
  }
  table {
    width: max-content;
  }
  th,
  td {
    white-space: nowrap;
  }
  thead {
    background: #f3f6f2;
  }
  th {
    position: sticky;
    top: 0;
    z-index: 1;
    border-bottom-color: #cbd5cd;
    padding-block: 0.65rem;
    background: #f3f6f2;
    color: #34473e;
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0;
    text-transform: none;
  }
  th.draggable-column {
    cursor: grab;
    user-select: none;
  }
  th.draggable-column::after {
    content: "⋮⋮";
    margin-left: 0.45rem;
    color: #a4b0a8;
    font-size: 0.65rem;
    letter-spacing: -0.18rem;
    opacity: 0;
    transition: opacity 120ms ease;
  }
  th.draggable-column:hover::after {
    opacity: 1;
  }
  .numeric-column {
    text-align: right;
  }
  th :global(.katex),
  th :global(.katex *) {
    text-transform: none;
  }
  th.dragging-column {
    opacity: 0.35;
  }
  th.drop-before {
    box-shadow: inset 3px 0 #48725f;
  }
  th.drop-after {
    box-shadow: inset -3px 0 #48725f;
  }
</style>
