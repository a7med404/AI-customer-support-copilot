<script setup lang="ts">
const { health, status, refresh } = useBackendHealth()

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  timer = setInterval(() => refresh(), HEALTH_REFRESH_INTERVAL_MS)
})
onBeforeUnmount(() => clearInterval(timer))

const dotClass = computed(() => ({
  checking: 'bg-accented',
  online: 'bg-success',
  offline: 'bg-error',
})[status.value])
</script>

<template>
  <div
    class="text-sm text-toned"
    role="status"
    aria-live="polite"
  >
    <div class="flex items-center gap-2">
      <span
        class="size-2.5 shrink-0 rounded-full"
        :class="dotClass"
        aria-hidden="true"
      />
      <span v-if="status === 'online'">
        Backend online
        <span class="text-muted">v{{ health?.version }}</span>
      </span>
      <span v-else-if="status === 'offline'">Backend unreachable</span>
      <span v-else>Checking backend…</span>
      <UButton
        v-if="status === 'offline'"
        label="Retry"
        size="xs"
        color="neutral"
        variant="outline"
        @click="refresh()"
      />
    </div>
    <!-- How analyses are produced, so agents know whether results are live. -->
    <p
      v-if="status === 'online' && health"
      class="mt-1 pl-4.5 text-xs text-muted"
    >
      {{ health.llm_provider === 'replay' ? 'Analysis: recorded replays' : 'Analysis: live AI model' }}
    </p>
  </div>
</template>
