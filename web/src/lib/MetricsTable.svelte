<script lang="ts">
  import { formatMetric } from "./payload"
  import type { MetricRow } from "./adapters"

  let {
    rows,
    unit,
    firstHeader = "",
  }: {
    rows: MetricRow[]
    unit?: string
    firstHeader?: string
  } = $props()

  const unitOf = (row: MetricRow) => row.unit ?? unit ?? ""
</script>

{#if rows.length}
  <div class="metrics-card">
    <table class="metrics-table">
      <thead>
        <tr><th>{firstHeader}</th><th>MAE</th><th>RMSE</th><th>Signed bias</th></tr>
      </thead>
      <tbody>
        {#each rows as row}
          <tr>
            <th scope="row">{row.label}</th>
            <td>{formatMetric(row.mae)}<span class="unit">{unitOf(row)}</span></td>
            <td>{formatMetric(row.rmse)}<span class="unit">{unitOf(row)}</span></td>
            <td>
              {#if row.bias === null}
                <span class="na">—</span>
              {:else}
                {formatMetric(row.bias)}<span class="unit">{unitOf(row)}</span>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/if}

<style>
  .metrics-card {
    display: block;
    width: fit-content;
    max-width: 100%;
    margin: 1.5rem auto 0;
    overflow-x: auto;
  }
  .metrics-table {
    width: auto;
    border-collapse: collapse;
    background: transparent;
    font-size: 0.9rem;
  }
  .metrics-table th,
  .metrics-table td {
    padding: 0.5rem 0;
    text-align: right;
    white-space: nowrap;
    border-bottom: 1px solid #eef2ee;
  }
  .metrics-table th:not(:first-child),
  .metrics-table td:not(:first-child) {
    padding-left: 2.4rem;
  }
  .metrics-table tbody tr:last-child th,
  .metrics-table tbody tr:last-child td {
    border-bottom: 0;
  }
  .metrics-table thead th {
    text-transform: uppercase;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    color: #7a857e;
    border-bottom: 1px solid #d2dad2;
  }
  .metrics-table thead th:first-child,
  .metrics-table tbody th {
    text-align: left;
  }
  .metrics-table tbody th {
    text-transform: none;
    font-size: 0.9rem;
    font-weight: 600;
    color: #2a3a33;
    padding-right: 1.5rem;
  }
  .metrics-table tbody td {
    font-variant-numeric: tabular-nums;
    color: #2a3a33;
  }
  .metrics-table tbody tr:hover :is(th, td) {
    background: #f4f8f3;
  }
  .unit {
    margin-left: 0.3rem;
    color: #9aa69f;
    font-size: 0.78em;
  }
  .na {
    color: #b8c2bb;
  }
</style>
