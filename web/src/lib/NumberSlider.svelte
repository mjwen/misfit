<script lang="ts">
  let {
    label,
    value = $bindable(),
    min,
    max,
    step = 1,
  }: {
    label: string
    value: number
    min: number
    max: number
    step?: number
  } = $props()
</script>

<label class="number-slider">
  {label}:
  <span>{value}</span>
  <input type="range" {min} {max} {step} bind:value />
</label>

<style>
  .number-slider span {
    min-width: 2ch;
    color: #1b2923;
    font-size: 0.9rem;
    text-align: right;
  }
  .number-slider input {
    width: 7rem;
    accent-color: #63bea1;
  }
  .number-slider input::-webkit-slider-runnable-track {
    height: 0.35rem;
    border-radius: 999px;
    background: #d7e2da;
  }
  .number-slider input::-webkit-slider-thumb {
    width: 1rem;
    height: 1rem;
    margin-top: -0.325rem;
    border: 2px solid #315140;
    border-radius: 50%;
    background: #63bea1;
    appearance: none;
  }
  .number-slider input::-moz-range-track {
    height: 0.35rem;
    border-radius: 999px;
    background: #d7e2da;
  }
  .number-slider input::-moz-range-progress {
    height: 0.35rem;
    border-radius: 999px;
    background: #8acdb7;
  }
  .number-slider input::-moz-range-thumb {
    width: 1rem;
    height: 1rem;
    border: 2px solid #315140;
    border-radius: 50%;
    background: #63bea1;
  }
</style>
