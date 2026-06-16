<script lang="ts">
  import type { BucketPlotGroup } from "./adapters"
  import type { DashboardRecord } from "./records"
  import ColorBarControls from "./ColorBarControls.svelte"
  import ScatterPair from "./ScatterPair.svelte"
  import type { ColorScale } from "./colorSchemes"
  import type { Snippet } from "svelte"

  let {
    title,
    description,
    groups,
    plotKey,
    onback,
    onselect,
    controls,
    trailingControls,
  }: {
    title: string
    description: string
    groups: BucketPlotGroup[]
    plotKey: string
    onback: () => void
    onselect: (title: string, records: DashboardRecord[]) => void
    controls?: Snippet
    trailingControls?: Snippet
  } = $props()
  let scheme = $state("interpolateMagma")
  let scale = $state<ColorScale>("log")
</script>

<button class="back-link" onclick={onback}>← Back to dashboard</button>
<section class="detail-header">
  <p class="eyebrow">Detailed diagnosis</p>
  <h2>{title}</h2>
  <p>{@html description}</p>
  {#if controls || trailingControls}
    <div class="detail-controls">
      {@render controls?.()}
      <ColorBarControls bind:scheme bind:scale idPrefix={`${plotKey}-shared`} />
      {@render trailingControls?.()}
    </div>
  {/if}
</section>

{#if groups.length}
  <div class="bucket-grid">
    {#each groups as group, index}
      <section class="bucket-card">
        <div class="bucket-heading">
          <div>
            <p class="eyebrow">Bucket {index + 1}</p>
            <h3>{group.label}</h3>
          </div>
          <span>{group.count.toLocaleString()} records</span>
        </div>
        <ScatterPair
          data={group.data}
          plotKey={`${plotKey}-${index}`}
          {onselect}
          showColorControls={false}
          height={380}
          bind:scheme
          bind:scale
        />
      </section>
    {/each}
  </div>
{:else}
  <p class="empty-detail">No records match the active filters and bucket dimension.</p>
{/if}

<style>
  .detail-header {
    margin: 0 0 1rem;
    padding: 1.6rem 1.8rem;
    border: 1px solid #c9d2ca;
    border-radius: 22px;
    background: rgba(255, 255, 255, 0.8);
  }

  /* Sits above the detail card, styled as a pill button mirroring the .detail-link that
     opens this view. */
  .back-link {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    margin: 1.5rem 0 1rem;
    padding: 0.72rem 1rem;
    border: 1px solid #9eb0a6;
    border-radius: 999px;
    color: #315140;
    background: transparent;
    font: inherit;
    font-weight: 700;
    cursor: pointer;
  }

  .back-link:hover {
    border-color: #315140;
    background: rgba(204, 223, 211, 0.35);
  }

  h2,
  h3,
  p {
    margin: 0;
  }

  h2 {
    margin: 0.15rem 0 0.5rem;
    font-family: Georgia, serif;
    font-size: clamp(2rem, 4vw, 3.4rem);
    color: #17221e;
  }

  .detail-header > p:last-of-type {
    max-width: 72ch;
    color: #52635b;
  }

  .detail-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 0.9rem 1.2rem;
    align-items: end;
    margin-top: 1.4rem;
    padding-top: 1.2rem;
    border-top: 1px solid #c9d2ca;
  }

  .detail-controls :global(label) {
    display: flex;
    gap: 0.45rem;
    align-items: center;
    color: #52635b;
    font-size: 0.75rem;
    font-weight: 400;
    text-transform: uppercase;
  }

  .detail-controls :global(.field) {
    display: flex;
    gap: 0.45rem;
    align-items: center;
  }

  .detail-controls :global(.field-label) {
    display: flex;
    gap: 0.25rem;
    align-items: center;
    color: #52635b;
    font-size: 0.75rem;
    font-weight: 400;
    text-transform: uppercase;
  }

  .bucket-grid {
    display: grid;
    gap: 1.2rem;
  }

  .empty-detail {
    margin: 1.2rem 0;
    border: 1px solid #c9d2ca;
    border-radius: 18px;
    padding: 2rem;
    background: rgba(255, 255, 255, 0.8);
    color: #52635b;
    text-align: center;
  }

  .bucket-card {
    padding: 1.25rem;
    border: 1px solid #c9d2ca;
    border-radius: 22px;
    background: rgba(255, 255, 255, 0.8);
  }

  .bucket-heading {
    display: flex;
    gap: 1rem;
    justify-content: space-between;
    align-items: end;
    margin-bottom: 0.7rem;
  }

  .bucket-heading h3 {
    margin-top: 0.15rem;
    font-family: Georgia, serif;
    font-size: 1.65rem;
  }

  .bucket-heading span {
    color: #52635b;
    font-weight: 700;
  }

  @media (max-width: 700px) {
    .detail-header,
    .bucket-card {
      padding: 1rem;
    }
  }
</style>
