<script setup lang="ts">
const { health, status, refresh } = useBackendHealth()

let timer: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  timer = setInterval(() => refresh(), HEALTH_REFRESH_INTERVAL_MS)
})
onBeforeUnmount(() => clearInterval(timer))

const dotClass = computed(() => ({
  checking: 'bg-slate-300',
  online: 'bg-emerald-500',
  offline: 'bg-red-500',
})[status.value])
</script>

<template>
  <div
    class="flex items-center gap-2 text-sm text-slate-700"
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
      <span class="text-slate-500">v{{ health?.version }}</span>
    </span>
    <span v-else-if="status === 'offline'">Backend unreachable</span>
    <span v-else>Checking backend…</span>
    <button
      v-if="status === 'offline'"
      type="button"
      class="rounded border border-slate-300 px-2 py-0.5 text-xs hover:bg-slate-100"
      @click="refresh()"
    >
      Retry
    </button>
  </div>
</template>
