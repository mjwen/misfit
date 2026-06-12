<script lang="ts" module>
  // A tooltip definition: a prose sentence plus an optional LaTeX formula
  // (rendered with KaTeX) that states the metric precisely, an optional smaller
  // LaTeX legend defining the symbols used in the formula, an optional LaTeX form
  // of the row label itself (e.g. F_x), and an optional inline SVG diagram.
  export type MetricDef = {
    text: string
    tex?: string
    legend?: string
    labelTex?: string
    diagram?: string
  }
</script>

<script lang="ts">
  import katex from "katex"
  import { formatMetric } from "./payload"
  import type { MetricRow } from "./adapters"

  let {
    rows,
    unit,
    firstHeader = "",
    rowDefs = {},
  }: {
    rows: MetricRow[]
    unit?: string
    firstHeader?: string
    rowDefs?: Record<string, MetricDef>
  } = $props()

  const unitOf = (row: MetricRow) => row.unit ?? unit ?? ""

  const renderTex = (tex: string) =>
    katex.renderToString(tex, { displayMode: true, throwOnError: false })
  const renderInline = (tex: string) =>
    katex.renderToString(tex, { displayMode: false, throwOnError: false })

  // Definitions for the three columns, shown on hover of the info icon. Each row defines
  // its per-sample error Δyᵢ; for ordinary observables this is predicted minus reference,
  // while intrinsically error-valued rows define Δyᵢ directly.
  const SAMPLE_LEGEND = String.raw`\Delta y_i = y_i - \hat{y}_i \quad y_i\text{: predicted} \quad \hat{y}_i\text{: reference} \quad N\text{: samples}`
  const metricDefs: Record<string, MetricDef> = {
    MAE: {
      text: "Mean absolute error — average absolute deviation of predicted from reference. Always ≥ 0; lower is better.",
      tex: String.raw`\mathrm{MAE} = \frac{1}{N}\sum_{i=1}^{N} \lvert \Delta y_i \rvert = \frac{1}{N}\sum_{i=1}^{N} \lvert y_i - \hat{y}_i \rvert`,
      legend: SAMPLE_LEGEND,
    },
    RMSE: {
      text: "Root-mean-square error — penalizes large errors more heavily than MAE.",
      tex: String.raw`\mathrm{RMSE} = \sqrt{\frac{1}{N}\sum_{i=1}^{N} \Delta y_i^2} = \sqrt{\frac{1}{N}\sum_{i=1}^{N} \left(y_i - \hat{y}_i\right)^2}`,
      legend: SAMPLE_LEGEND,
    },
    MBE: {
      text: "Mean bias error — positive: the model over-predicts; negative: it under-predicts; near zero: no systematic offset.",
      tex: String.raw`\mathrm{MBE} = \frac{1}{N}\sum_{i=1}^{N} \Delta y_i = \frac{1}{N}\sum_{i=1}^{N} \left(y_i - \hat{y}_i\right)`,
      legend: SAMPLE_LEGEND,
    },
  }
</script>

{#snippet info(def: MetricDef)}
  <button type="button" class="info" aria-label={def.text}>
    ?
    <span class="tip">
      <span class="tip-text">{def.text}</span>
      {#if def.tex}<span class="formula">{@html renderTex(def.tex)}</span>{/if}
      {#if def.legend}<span class="legend">{@html renderTex(def.legend)}</span>{/if}
      {#if def.diagram}<span class="diagram">{@html def.diagram}</span>{/if}
    </span>
  </button>
{/snippet}

{#if rows.length}
  <div class="metrics-card">
    <table class="metrics-table">
      <thead>
        <tr>
          <th>{firstHeader}</th>
          {#each ["MAE", "RMSE", "MBE"] as col}
            <th><span class="head">{col}{@render info(metricDefs[col])}</span></th>
          {/each}
        </tr>
      </thead>
      <tbody>
        {#each rows as row}
          <tr>
            <th scope="row">
              <span class="head left">
                {#if rowDefs[row.label]?.labelTex}<span class="label-tex">{@html renderInline(rowDefs[row.label]!.labelTex!)}</span>{:else}{row.label}{/if}
                {#if rowDefs[row.label]}{@render info(rowDefs[row.label])}{/if}
              </span>
            </th>
            <td>{formatMetric(row.mae)}<span class="unit">{unitOf(row)}</span></td>
            <td>{formatMetric(row.rmse)}<span class="unit">{unitOf(row)}</span></td>
            <td>
              {#if row.mbe === null}
                <span class="na">—</span>
              {:else}
                {formatMetric(row.mbe)}<span class="unit">{unitOf(row)}</span>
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
    /* visible (not auto) so info-icon tooltips can escape the table bounds */
    overflow: visible;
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
  /* keep the label and its info icon on one line; right-aligned headers stay flush right */
  .head {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    justify-content: flex-end;
  }
  .head.left {
    justify-content: flex-start;
  }
  .info {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 0.95rem;
    height: 0.95rem;
    padding: 0;
    background: transparent;
    border: 1px solid #b6c2bb;
    border-radius: 50%;
    color: #6b7a72;
    font-size: 0.62rem;
    font-weight: 700;
    line-height: 1;
    cursor: help;
    text-transform: none;
    letter-spacing: 0;
    flex: none;
  }
  .info:hover,
  .info:focus-visible {
    border-color: #769988;
    color: #2a3a33;
    outline: none;
  }
  .tip {
    position: absolute;
    bottom: calc(100% + 0.5rem);
    left: 50%;
    z-index: 30;
    width: max-content;
    max-width: 20rem;
    transform: translateX(-50%);
    padding: 0.55rem 0.7rem;
    border-radius: 0.5rem;
    background: #1f2b26;
    color: #f2f5ef;
    font-size: 0.76rem;
    font-weight: 400;
    line-height: 1.45;
    letter-spacing: 0;
    text-align: left;
    text-transform: none;
    white-space: normal;
    opacity: 0;
    visibility: hidden;
    transition: opacity 120ms ease;
    box-shadow: 0 8px 24px rgba(23, 34, 30, 0.22);
  }
  /* little pointer triangle under the bubble */
  .tip::after {
    content: "";
    position: absolute;
    top: 100%;
    left: 50%;
    transform: translateX(-50%);
    border: 5px solid transparent;
    border-top-color: #1f2b26;
  }
  .info:hover .tip,
  .info:focus-visible .tip {
    opacity: 1;
    visibility: visible;
  }
  .tip-text {
    display: block;
  }
  /* rendered KaTeX equation: inherits the tooltip's light text color */
  .formula {
    display: block;
    margin-top: 0.55rem;
    padding-top: 0.5rem;
    border-top: 1px solid rgba(242, 245, 239, 0.18);
    font-size: 0.95em;
    text-align: center;
    overflow-x: auto;
  }
  .formula :global(.katex-display) {
    margin: 0;
  }
  /* symbol legend under the formula: smaller and dimmer than the equation */
  .legend {
    display: block;
    margin-top: 0.4rem;
    text-align: center;
    font-size: 0.78em;
    color: #c4cec8;
    overflow-x: auto;
  }
  .legend :global(.katex-display) {
    margin: 0;
  }
  /* LaTeX form of a row label (e.g. F_x), inheriting the bold label color */
  .label-tex :global(.katex) {
    font-size: 1em;
  }
  /* schematic diagram under the legend, sized to the tooltip width */
  .diagram {
    display: block;
    margin-top: 0.6rem;
    padding-top: 0.55rem;
    border-top: 1px solid rgba(242, 245, 239, 0.18);
  }
  .diagram :global(svg) {
    display: block;
    width: 100%;
    height: auto;
  }
</style>
