<script lang="ts">
  import { formatMetric } from "./payload"

  let { cards }: { cards: { label: string; value: number | string | null | undefined; unit?: string }[] } = $props()
</script>

<section class="metric-cards" aria-label="Headline metrics">
  {#each cards as card}
    <article>
      <span>{card.label}</span>
      <strong>{typeof card.value === "number" ? formatMetric(card.value) : (card.value ?? "Not available")}</strong>
      {#if card.unit}<small>{card.unit}</small>{/if}
    </article>
  {/each}
</section>
