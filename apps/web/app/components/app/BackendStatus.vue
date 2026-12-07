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
    class="flex items-center gap-2 text-sm text-toned"
    role="status"
    aria-live="polite"
  >
    <span
      class="size-2.5 rounded-full"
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
</template>
