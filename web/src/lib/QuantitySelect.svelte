<script lang="ts" generics="T extends string">
  // A small listbox that mirrors a native <select> but renders KaTeX option labels, so
  // component quantities (e.g. F_x) read the same here as in the metrics-summary table.
  // Native <option> elements can host only plain text, hence the custom popup.
  import katex from "katex"

  type Option = { value: T; label: string; tex?: string }

  let { id, value = $bindable(), options }: { id: string; value: T; options: Option[] } = $props()

  let open = $state(false)
  let activeIndex = $state(0)
  let typeahead = ""
  let typeaheadTimer: ReturnType<typeof setTimeout> | undefined
  let root: HTMLDivElement
  let trigger: HTMLButtonElement | undefined
  const selected = $derived(options.find((option) => option.value === value) ?? options[0])
  const activeOptionId = $derived(open ? `${id}-option-${activeIndex}` : undefined)
  const renderInline = (tex: string) =>
    katex.renderToString(tex, { displayMode: false, throwOnError: false })

  function openList() {
    activeIndex = Math.max(options.findIndex((option) => option.value === value), 0)
    open = true
  }

  function choose(option: Option) {
    value = option.value
    open = false
    trigger?.focus()
  }

  function moveActive(delta: number) {
    activeIndex = Math.min(Math.max(activeIndex + delta, 0), options.length - 1)
  }

  function findByPrefix(prefix: string) {
    const normalized = prefix.toLowerCase()
    const start = activeIndex + 1
    const ordered = [...options.slice(start), ...options.slice(0, start)]
    const match = ordered.find((option) => option.label.toLowerCase().startsWith(normalized))
    if (match) activeIndex = options.indexOf(match)
  }

  function onKeydown(event: KeyboardEvent) {
    switch (event.key) {
      case "Escape":
        open = false
        break
      case "Enter":
      case " ":
        event.preventDefault()
        if (open) choose(options[activeIndex])
        else openList()
        break
      case "ArrowDown":
      case "ArrowUp": {
        event.preventDefault()
        if (!open) openList()
        const delta = event.key === "ArrowDown" ? 1 : -1
        moveActive(delta)
        break
      }
      case "Home":
      case "End":
        if (!open) break
        event.preventDefault()
        activeIndex = event.key === "Home" ? 0 : options.length - 1
        break
      default:
        if (event.key.length !== 1 || event.ctrlKey || event.metaKey || event.altKey) break
        event.preventDefault()
        if (!open) openList()
        typeahead += event.key
        clearTimeout(typeaheadTimer)
        typeaheadTimer = setTimeout(() => (typeahead = ""), 500)
        findByPrefix(typeahead)
    }
  }
</script>

<svelte:window
  onpointerdown={(event) => {
    if (open && root && !root.contains(event.target as Node)) open = false
  }}
/>
<div
  class="quantity-select"
  bind:this={root}
  onfocusout={(event) => {
    if (!root.contains(event.relatedTarget as Node)) open = false
  }}
>
  <button
    bind:this={trigger}
    type="button"
    class="trigger"
    role="combobox"
    aria-expanded={open}
    aria-controls={`${id}-listbox`}
    aria-activedescendant={activeOptionId}
    onclick={() => (open ? (open = false) : openList())}
    onkeydown={onKeydown}
  >
    <span class="value-area">
      <span class="current">
        {#if selected?.tex}{@html renderInline(selected.tex)}{:else}{selected?.label}{/if}
      </span>
      <!-- A hidden copy of every option reserves the width of the widest one, so the
           trigger keeps a constant width instead of resizing with the selection. -->
      <span class="sizer" aria-hidden="true">
        {#each options as option (option.value)}
          <span class="sizer-row">
            {#if option.tex}{@html renderInline(option.tex)}{:else}{option.label}{/if}
          </span>
        {/each}
      </span>
    </span>
    <svg class="caret" viewBox="0 0 10 6" aria-hidden="true">
      <path d="M1 1l4 4 4-4" />
    </svg>
  </button>
  {#if open}
    <div id={`${id}-listbox`} class="listbox" role="listbox" aria-label="Quantity options">
      {#each options as option, index (option.value)}
        <button
          id={`${id}-option-${index}`}
          type="button"
          role="option"
          tabindex="-1"
          aria-selected={option.value === value}
          class="option"
          class:active={index === activeIndex}
          onclick={() => choose(option)}
        >
          {#if option.tex}{@html renderInline(option.tex)}{:else}{option.label}{/if}
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .quantity-select {
    position: relative;
    display: inline-flex;
  }
  /* Match the native <select> styling in styles.css so the two read alike. */
  .trigger {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    border: 1px solid #cdd6ce;
    border-radius: 0.4rem;
    padding: 0.22rem 0.55rem;
    background: white;
    color: #2a3a33;
    font-size: 0.8rem;
    font-weight: 600;
    text-transform: none;
  }
  .trigger:hover {
    border-color: #aab5ae;
  }
  .trigger:focus-visible {
    outline: 2px solid #769988;
    outline-offset: 1px;
  }
  /* The current value and a 0-height stack of all options share one grid cell; the cell
     sizes to the widest option, so the trigger width stays constant across selections. */
  .value-area {
    display: grid;
    align-items: center;
  }
  .value-area > * {
    grid-area: 1 / 1;
  }
  .current {
    white-space: nowrap;
  }
  .sizer {
    visibility: hidden;
    height: 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    pointer-events: none;
  }
  .sizer-row {
    white-space: nowrap;
  }
  /* Chevron matching the one applied to native <select> in styles.css. */
  .caret {
    flex: none;
    width: 0.62rem;
    height: 0.4rem;
    color: #66766d;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
  .listbox {
    position: absolute;
    top: calc(100% + 0.25rem);
    left: 0;
    z-index: 30;
    min-width: 100%;
    display: flex;
    flex-direction: column;
    padding: 0.25rem;
    background: white;
    border: 1px solid #cdd6ce;
    border-radius: 0.45rem;
    box-shadow: 0 6px 20px rgba(26, 41, 33, 0.16);
  }
  .option {
    text-align: left;
    white-space: nowrap;
    border: none;
    border-radius: 0.3rem;
    padding: 0.3rem 0.6rem;
    background: transparent;
    color: #2a3a33;
    font-size: 0.8rem;
    font-weight: 600;
    text-transform: none;
  }
  .option:hover,
  .option.active {
    background: #eef2ed;
  }
  /* KaTeX defaults to ~1.21em; keep inline math the same size as the surrounding text. */
  .current :global(.katex),
  .sizer :global(.katex),
  .option :global(.katex) {
    font-size: 1em;
  }
</style>
