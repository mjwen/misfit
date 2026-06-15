<script lang="ts">
  import { formatMetric } from "./payload"

  type MetricCard = {
    label: string
    value: number | string | null | undefined
    unit?: string
    format?: "integer"
  }

  let { cards }: { cards: MetricCard[] } = $props()

  const formatValue = (card: MetricCard) => {
    if (typeof card.value !== "number") return card.value ?? "Not available"
    if (card.format === "integer") return Math.round(card.value).toLocaleString("en-US")

    return formatMetric(card.value)
  }
</script>

<section class="metric-cards" aria-label="Headline metrics">
  {#each cards as card}
    <article>
      <span>{card.label}</span>
      <strong>{formatValue(card)}</strong>
      {#if card.unit}<small>{card.unit}</small>{/if}
    </article>
  {/each}
</section>
