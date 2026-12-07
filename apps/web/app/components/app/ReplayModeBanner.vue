<script setup lang="ts">
const { health } = useBackendHealth()
</script>

<template>
  <div
    v-if="health?.llm_provider === 'replay'"
    class="flex items-center gap-2 border-b border-warning/25 bg-warning/10 px-6 py-2 text-sm text-highlighted"
    role="note"
  >
    <UIcon
      name="i-lucide-history"
      class="size-4 shrink-0 text-warning"
      aria-hidden="true"
    />
    Replay mode: AI results are recorded responses, not live analysis.
  </div>
</template>
