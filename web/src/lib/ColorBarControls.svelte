<script lang="ts">
  import { divergingSchemes, sequentialSchemes, type ColorScale } from "./colorSchemes"
  import SelectControl from "./SelectControl.svelte"

  let {
    scheme = $bindable("interpolateMagma"),
    scale = $bindable("log"),
    logDisabled = false,
    idPrefix = "color-bar",
  }: {
    scheme?: string
    scale?: ColorScale
    logDisabled?: boolean
    idPrefix?: string
  } = $props()

  // Log scale is meaningless for signed data; fall back to linear when disabled.
  $effect(() => {
    if (logDisabled && scale === "log") scale = "linear"
  })
</script>

<label>
  Scale
  <SelectControl id={`${idPrefix}-scale`} bind:value={scale} disabled={logDisabled} options={[
    { value: "linear", label: "Linear" },
    { value: "log", label: "Log" },
  ]} />
</label>
<label>
  Color
  <SelectControl
    id={`${idPrefix}-scheme`}
    bind:value={scheme}
    options={[
      ...sequentialSchemes.map((option) => ({ ...option, group: "Sequential" })),
      ...divergingSchemes.map((option) => ({ ...option, group: "Diverging" })),
    ]}
  />
</label>
