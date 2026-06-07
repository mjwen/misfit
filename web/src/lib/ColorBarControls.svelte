<script lang="ts">
  import { divergingSchemes, sequentialSchemes, type ColorScale } from "./colorSchemes"

  let {
    scheme = $bindable("interpolateMagma"),
    scale = $bindable("log"),
    logDisabled = false,
  }: {
    scheme?: string
    scale?: ColorScale
    logDisabled?: boolean
  } = $props()

  // Log scale is meaningless for signed data; fall back to linear when disabled.
  $effect(() => {
    if (logDisabled && scale === "log") scale = "linear"
  })
</script>

<label>
  Color
  <select bind:value={scheme}>
    <optgroup label="Sequential">
      {#each sequentialSchemes as option}<option value={option.value}>{option.label}</option>{/each}
    </optgroup>
    <optgroup label="Diverging">
      {#each divergingSchemes as option}<option value={option.value}>{option.label}</option>{/each}
    </optgroup>
  </select>
</label>
<label>
  Scale
  <select bind:value={scale} disabled={logDisabled}>
    <option value="linear">Linear</option>
    <option value="log">Log</option>
  </select>
</label>
