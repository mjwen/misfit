<script lang="ts">
  import { Icon } from "matterviz"

  let { onclick }: { onclick: () => void } = $props()
</script>

<button type="button" aria-label="Reset view" title="Reset view" {onclick}>
  <Icon icon="Reset" width="18" height="18" />
</button>

<style>
  button {
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--fullscreen-btn-border-radius, var(--border-radius, 3pt));
    padding: var(--fullscreen-btn-padding, 2pt);
    background-color: transparent;
    cursor: pointer;
  }
  button:hover,
  button:focus {
    background-color: color-mix(in srgb, currentColor 8%, transparent);
  }
</style>
