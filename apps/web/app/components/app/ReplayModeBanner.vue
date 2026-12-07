<script setup lang="ts">
const { health } = useBackendHealth()
</script>

<template>
  <!-- A compact pill in the toolbar, so it stays visible on every page while scrolling. -->
  <span
    v-if="health?.llm_provider === 'replay'"
    class="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-plate-ai px-3 py-1 text-xs font-bold text-plate-ai-ink"
    role="note"
    title="AI results are recorded responses, not live analysis."
  >
    <UIcon
      name="i-lucide-history"
      class="size-3.5"
      aria-hidden="true"
    />
    Replay mode
    <span class="sr-only">: AI results are recorded responses, not live analysis.</span>
  </span>
</template>
