<script lang="ts">
  import SelectControl from "./SelectControl.svelte"
  import RangeSlider from "./RangeSlider.svelte"

  type RangeOption = {
    value: string
    label: string
    tex?: string
    group?: string
  }

  let {
    subset = $bindable(),
    species = $bindable(),
    subsets,
    speciesOptions,
    context,
    rangeQuantity = $bindable(),
    rangeOptions,
    rangeMin,
    rangeMax,
    rangeStep,
    rangeLower = $bindable(),
    rangeUpper = $bindable(),
    rangeUnit,
    filtering = false,
    onRangeCommit
  }: {
    subset: string
    species: string
    subsets: string[]
    speciesOptions: string[]
    context: string
    rangeQuantity: string
    rangeOptions: RangeOption[]
    rangeMin: number
    rangeMax: number
    rangeStep: number
    rangeLower: number
    rangeUpper: number
    rangeUnit?: string
    filtering?: boolean
    onRangeCommit?: (lower: number, upper: number) => void | Promise<void>
  } = $props()

  function clearFilters() {
    subset = ""
    species = ""
    rangeQuantity = ""
  }
</script>

<section class="filters-region" aria-labelledby="filters-heading">
  <div class="section-heading">
    <p class="eyebrow">{context} filters</p>
    <h2 id="filters-heading">Filters</h2>
  </div>
  <div class="filter-controls">
    <label class="filter-select">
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
    <label class="filter-select">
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
    {#if rangeOptions.length}
      <label class="filter-select">
        Range
        <SelectControl
          id="range-quantity-filter"
          bind:value={rangeQuantity}
          options={[{ value: "", label: "None" }, ...rangeOptions]}
        />
      </label>
    {/if}
    {#if rangeQuantity && Number.isFinite(rangeMin) && Number.isFinite(rangeMax)}
      <div class="range-boundaries">
        <RangeSlider
          bind:lower={rangeLower}
          bind:upper={rangeUpper}
          min={rangeMin}
          max={rangeMax}
          step={rangeStep}
          unit={rangeUnit}
          oncommit={onRangeCommit}
        />
      </div>
    {/if}
    {#if filtering}
      <span class="filter-spinner" role="status" aria-label="Updating filtered results"></span>
    {/if}
    {#if subset || species || rangeQuantity}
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

  .filter-select {
    width: 8rem;
  }

  .filter-select :global(.select-control),
  .filter-select :global(.trigger) {
    width: 100%;
  }

  .filter-select :global(.trigger) {
    justify-content: space-between;
  }

  .filter-select :global(.value-area) {
    min-width: 0;
    flex: 1;
    text-align: left;
  }

  .text-button {
    padding-block: 0.22rem;
  }

  .filter-spinner {
    align-self: end;
    width: 1rem;
    height: 1rem;
    margin-block: 0.25rem;
    border: 2px solid #c9d9d0;
    border-top-color: #48725f;
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }

  @media (max-width: 520px) {
    .filter-controls {
      align-items: stretch;
    }

    label,
    .range-boundaries {
      width: 100%;
    }
  }
</style>
