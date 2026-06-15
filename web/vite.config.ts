import { svelte } from "@sveltejs/vite-plugin-svelte"
import { defineConfig } from "vite"

export default defineConfig(({ command }) => ({
  base: command === "build" ? "/misfit/" : "/",
  plugins: [svelte()],
  server: {
    port: 5173,
  },
}))
