<script lang="ts">
  import katex from "katex"
  import type { DashboardRecord } from "./records"
  import { formatMetric } from "./payload"
  import type { OutlierColumn, OutlierTableKey } from "./outliers"

  let {
    property,
    records,
    columns,
    orders = $bindable({ data: [], data_structure: [], data_stress: [], energy: [], forces: [], stress: [], magnetic_forces: [] }),
    onselect,
  }: {
    // Identifies which tab's column order to persist (e.g. "energy", "data"); not constrained
    // to the prediction tabs so the reference-only audit table can reuse this component.
    property: OutlierTableKey
    records: DashboardRecord[]
    columns: OutlierColumn[]
    orders?: Record<OutlierTableKey, string[]>
    onselect: (record: DashboardRecord) => void
  } = $props()

  let dragged = $state("")
  let dropTarget = $state("")
  let dropAfter = $state(false)
  let dragDx = $state(0)
  let startX = 0
  let headRow: HTMLTableRowElement | undefined
  const orderedColumns = $derived.by(() => {
    const order = orders[property] ?? []
    const ordered = order
      .map((key) => columns.find((column) => column.key === key))
      .filter((column) => column !== undefined)
    const unordered = columns.filter((column) => !order.includes(column.key))

    return [...ordered, ...unordered]
  })
  const renderTex = (tex: string) => katex.renderToString(tex, { displayMode: false, throwOnError: false })

  function value(record: DashboardRecord, column: OutlierColumn): string {
    const raw = record[column.key]
    // Atom indices are stored 0-based; show them 1-based everywhere they appear.
    if (column.key === "atom") return typeof raw === "number" ? (raw + 1).toLocaleString() : "—"
    if (column.integer) return typeof raw === "number" ? Math.round(raw).toLocaleString() : "—"
    if (column.numeric) return formatMetric(typeof raw === "number" ? raw : undefined)

    return raw == null || raw === "" ? "—" : String(raw)
  }

  // Pointer-based reordering (not native HTML5 drag) so the real header and body cells of
  // the grabbed column translate with the cursor — the actual values move, rather than a
  // snapshot/clone. dragDx is the live horizontal offset applied to that column's cells.
  function startDrag(event: PointerEvent, key: string) {
    if (event.button !== 0) return
    dragged = key
    startX = event.clientX
    dragDx = 0
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
    event.preventDefault()
  }

  function onMove(event: PointerEvent) {
    if (!dragged) return
    dragDx = event.clientX - startX
    // Insert before the first non-dragged column whose midpoint is right of the cursor;
    // past the last one, drop after it.
    const cells = headRow ? Array.from(headRow.querySelectorAll("th")) : []
    for (let index = 0; index < cells.length; index++) {
      const column = orderedColumns[index]
      if (!column || column.key === dragged) continue
      const rect = cells[index].getBoundingClientRect()
      if (event.clientX < rect.left + rect.width / 2) {
        dropTarget = column.key
        dropAfter = false

        return
      }
    }
    const last = [...orderedColumns].reverse().find((column) => column.key !== dragged)
    dropTarget = last?.key ?? ""
    dropAfter = Boolean(last)
  }

  function endDrag() {
    if (dragged && dropTarget && dropTarget !== dragged) {
      const keys = orderedColumns.map((column) => column.key).filter((key) => key !== dragged)
      const targetIndex = keys.indexOf(dropTarget)
      keys.splice(targetIndex + (dropAfter ? 1 : 0), 0, dragged)
      orders[property] = keys
    }
    dragged = ""
    dropTarget = ""
    dropAfter = false
    dragDx = 0
  }

  // Keyboard path for the same reorder: Arrow Left/Right move the focused column. Svelte's
  // keyed #each moves the existing <th> node, so focus stays on the column as it shifts.
  function moveColumn(key: string, direction: -1 | 1) {
    const keys = orderedColumns.map((column) => column.key)
    const from = keys.indexOf(key)
    const to = from + direction
    if (to < 0 || to >= keys.length) return
    keys.splice(from, 1)
    keys.splice(to, 0, key)
    orders[property] = keys
  }
</script>

<div class="table-wrap outlier-table-wrap">
  <table>
    <thead>
      <tr bind:this={headRow}>
        {#each orderedColumns as column (column.key)}
          <th
            tabindex="0"
            aria-label={`${column.label}; drag or press arrow keys to reorder`}
            class="draggable-column"
            class:numeric-column={column.numeric}
            class:dragging-column={dragged === column.key}
            class:drop-before={dropTarget === column.key && !dropAfter}
            class:drop-after={dropTarget === column.key && dropAfter}
            style:transform={dragged === column.key ? `translateX(${dragDx}px)` : null}
            onpointerdown={(event) => startDrag(event, column.key)}
            onpointermove={onMove}
            onpointerup={endDrag}
            onpointercancel={endDrag}
            onkeydown={(event) => {
              if (event.key === "ArrowLeft") (event.preventDefault(), moveColumn(column.key, -1))
              else if (event.key === "ArrowRight") (event.preventDefault(), moveColumn(column.key, 1))
            }}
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
            <td
              class:numeric-column={column.numeric}
              class:column-selected={dragged === column.key}
              style:transform={dragged === column.key ? `translateX(${dragDx}px)` : null}
            >{value(record, column)}</td>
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
    touch-action: none;
  }
  th.draggable-column:focus-visible {
    outline: 2px solid #48725f;
    outline-offset: -2px;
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
  /* The grabbed column's real cells translate with the pointer (see dragDx). Raising them
     above their neighbors and tinting them makes the actual values read as a lifted,
     selected column moving together — no clone. */
  th.dragging-column {
    z-index: 2;
    cursor: grabbing;
    background: #d7e6dd;
    box-shadow:
      inset 0 0 0 1px #9cc1ac,
      0 8px 18px rgba(26, 41, 33, 0.18);
  }
  td.column-selected {
    position: relative;
    z-index: 2;
    cursor: grabbing;
    background: #eef4f0;
  }
  th.drop-before {
    box-shadow: inset 3px 0 #48725f;
  }
  th.drop-after {
    box-shadow: inset -3px 0 #48725f;
  }
</style>
