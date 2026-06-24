<script lang="ts">
  import SelectControl from "./SelectControl.svelte"

  let {
    subset = $bindable(),
    species = $bindable(),
    subsets,
    speciesOptions,
    context,
  }: {
    subset: string
    species: string
    subsets: string[]
    speciesOptions: string[]
    context: string
  } = $props()

  function clearFilters() {
    subset = ""
    species = ""
  }
</script>

<section class="filters-region" aria-labelledby="filters-heading">
  <div class="section-heading">
    <p class="eyebrow">{context} filters</p>
    <h2 id="filters-heading">Filters</h2>
  </div>
  <div class="filter-controls">
    <label>
      Subset
      <SelectControl
        id="subset-filter"
        bind:value={subset}
        options={[
          { value: "", label: "All subsets" },
          ...subsets.map((value) => ({ value, label: value })),
        ]}
      />
    </label>
    <label>
      Species
      <SelectControl
        id="species-filter"
        bind:value={species}
        options={[
          { value: "", label: "All species" },
          ...speciesOptions.map((value) => ({ value, label: value })),
        ]}
      />
    </label>
    {#if subset || species}
      <button class="text-button" type="button" onclick={clearFilters}>Clear filters</button>
    {/if}
  </div>
</section>

<style>
  .filters-region {
    width: fit-content;
    max-width: 100%;
    margin-top: 3.5rem;
  }

  .filter-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem 1rem;
    align-items: end;
  }

  .section-heading {
    display: block;
    margin-bottom: 1.4rem;
  }

  label {
    display: grid;
    gap: 0.45rem;
    color: #52635b;
    font-size: 0.75rem;
    font-weight: 400;
    text-transform: uppercase;
  }

  .text-button {
    padding-block: 0.22rem;
  }

  @media (max-width: 520px) {
    .filter-controls {
      align-items: stretch;
    }

    label {
      width: 100%;
    }
  }
</style>
