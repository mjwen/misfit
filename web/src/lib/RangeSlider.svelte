<script lang="ts">
  let {
    lower = $bindable(),
    upper = $bindable(),
    min,
    max,
    step,
    unit,
    oncommit
  }: {
    lower: number
    upper: number
    min: number
    max: number
    step: number
    unit?: string
    oncommit?: (lower: number, upper: number) => void | Promise<void>
  } = $props()

  let draftLower = $state(lower)
  let draftUpper = $state(upper)
  let draggingLower = $state(false)
  let draggingUpper = $state(false)
  let awaitingCommit = $state(false)
  const span = $derived(max - min)
  const lowerPercent = $derived(span ? ((draftLower - min) / span) * 100 : 0)
  const upperPercent = $derived(span ? ((draftUpper - min) / span) * 100 : 100)
  const decimals = $derived(Math.max(0, Math.min(3, Math.ceil(-Math.log10(step)) + 1)))
  let lowerText = $state("")
  let upperText = $state("")
  let editingLower = $state(false)
  let editingUpper = $state(false)

  $effect(() => {
    if (!draggingLower && !awaitingCommit) draftLower = lower
  })

  $effect(() => {
    if (!draggingUpper && !awaitingCommit) draftUpper = upper
  })

  $effect(() => {
    if (!editingLower) lowerText = format(draftLower)
  })

  $effect(() => {
    if (!editingUpper) upperText = format(draftUpper)
  })

  function format(value: number): string {
    return value.toLocaleString("en-US", {
      maximumFractionDigits: decimals,
      useGrouping: false
    })
  }

  function dragLower(input: HTMLInputElement) {
    const value = Math.min(Number(input.value), draftUpper)
    input.value = String(value)
    draftLower = value
  }

  function dragUpper(input: HTMLInputElement) {
    const value = Math.max(Number(input.value), draftLower)
    input.value = String(value)
    draftUpper = value
  }

  async function commitBounds(nextLower: number, nextUpper: number) {
    awaitingCommit = true
    if (oncommit) await oncommit(nextLower, nextUpper)
    else {
      lower = nextLower
      upper = nextUpper
    }
    awaitingCommit = false
    draftLower = lower
    draftUpper = upper
  }

  function commitDrag() {
    if (draggingLower || draggingUpper) void commitBounds(draftLower, draftUpper)
    draggingLower = false
    draggingUpper = false
  }

  function finishLowerEdit() {
    editingLower = false
    const value = Number(lowerText)
    if (lowerText.trim() && Number.isFinite(value)) {
      draftLower = Math.min(Math.max(value, min), draftUpper)
      void commitBounds(draftLower, draftUpper)
    }
    lowerText = format(draftLower)
  }

  function finishUpperEdit() {
    editingUpper = false
    const value = Number(upperText)
    if (upperText.trim() && Number.isFinite(value)) {
      draftUpper = Math.max(Math.min(value, max), draftLower)
      void commitBounds(draftLower, draftUpper)
    }
    upperText = format(draftUpper)
  }

  function editLower(text: string) {
    lowerText = text
  }

  function editUpper(text: string) {
    upperText = text
  }
</script>

<svelte:window onpointerup={commitDrag} onpointercancel={commitDrag} />

<div class="range-slider">
  <div
    class="range-track"
    style={`--range-start: ${lowerPercent}%; --range-end: ${upperPercent}%`}
  >
    <input
      class="range-input"
      aria-label="Lower numerical bound"
      type="range"
      {min}
      {max}
      step="any"
      value={draftLower}
      onpointerdown={() => (draggingLower = true)}
      oninput={(event) => dragLower(event.currentTarget)}
      onchange={() => {
        void commitBounds(draftLower, draftUpper)
        draggingLower = false
      }}
    />
    <input
      class="range-input"
      aria-label="Upper numerical bound"
      type="range"
      {min}
      {max}
      step="any"
      value={draftUpper}
      onpointerdown={() => (draggingUpper = true)}
      oninput={(event) => dragUpper(event.currentTarget)}
      onchange={() => {
        void commitBounds(draftLower, draftUpper)
        draggingUpper = false
      }}
    />
  </div>
  <div class="range-values">
    <input
      class="bound-input"
      aria-label="Minimum numerical bound"
      type="text"
      inputmode="decimal"
      value={lowerText}
      onfocus={() => (editingLower = true)}
      oninput={(event) => editLower(event.currentTarget.value)}
      onblur={finishLowerEdit}
      onkeydown={(event) => {
        if (event.key === "Enter") event.currentTarget.blur()
      }}
    />
    <span class="upper-value">
      <input
        class="bound-input"
        aria-label="Maximum numerical bound"
        type="text"
        inputmode="decimal"
        value={upperText}
        onfocus={() => (editingUpper = true)}
        oninput={(event) => editUpper(event.currentTarget.value)}
        onblur={finishUpperEdit}
        onkeydown={(event) => {
          if (event.key === "Enter") event.currentTarget.blur()
        }}
      />
      {#if unit}<span>{unit}</span>{/if}
    </span>
  </div>
</div>

<style>
  .range-slider {
    width: min(13rem, 70vw);
  }

  .range-values {
    display: flex;
    gap: 0.5rem;
    justify-content: flex-start;
    margin-top: 0.3rem;
    color: #52635b;
    font-size: 0.75rem;
    font-variant-numeric: tabular-nums;
  }

  .range-track {
    position: relative;
    height: 1rem;
    background: linear-gradient(
      to right,
      #d7e2da 0 var(--range-start),
      #63bea1 var(--range-start) var(--range-end),
      #d7e2da var(--range-end) 100%
    );
    background-position: center;
    background-repeat: no-repeat;
    background-size: 100% 0.35rem;
  }

  .bound-input {
    width: 5rem;
    border: 1px solid #cdd6ce;
    border-radius: 0.4rem;
    padding: 0.22rem 0.45rem;
    background: white;
    color: #2a3a33;
    font: inherit;
    font-size: 0.8rem;
    font-variant-numeric: tabular-nums;
  }

  .bound-input:focus-visible {
    border-color: #769988;
    outline: 2px solid #769988;
    outline-offset: 1px;
  }

  .upper-value {
    display: flex;
    gap: 0.35rem;
    align-items: center;
  }

  .range-input {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 1rem;
    margin: 0;
    appearance: none;
    background: transparent;
    pointer-events: none;
  }

  .range-input::-webkit-slider-runnable-track {
    height: 0.35rem;
    background: transparent;
  }

  .range-input::-webkit-slider-thumb {
    width: 1rem;
    height: 1rem;
    margin-top: -0.325rem;
    border: 2px solid #769988;
    border-radius: 50%;
    background: #63bea1;
    appearance: none;
    cursor: grab;
    pointer-events: auto;
  }

  .range-input::-moz-range-track {
    height: 0.35rem;
    background: transparent;
  }

  .range-input::-moz-range-thumb {
    width: 1rem;
    height: 1rem;
    border: 2px solid #769988;
    border-radius: 50%;
    background: #63bea1;
    cursor: grab;
    pointer-events: auto;
  }

  .range-input:focus-visible::-webkit-slider-thumb {
    outline: 2px solid #769988;
    outline-offset: 2px;
  }

  .range-input:focus-visible::-moz-range-thumb {
    outline: 2px solid #769988;
    outline-offset: 2px;
  }
</style>
