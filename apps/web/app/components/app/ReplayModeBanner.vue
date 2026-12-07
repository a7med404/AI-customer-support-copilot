<script setup lang="ts">
const { health } = useBackendHealth()
</script>

<template>
  <div
    v-if="health?.llm_provider === 'replay'"
    class="bg-amber-100 px-6 py-2 text-sm text-amber-900"
    role="note"
  >
    Replay mode: AI results are recorded responses, not live analysis.
  </div>
</template>
