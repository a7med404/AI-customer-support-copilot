<script setup lang="ts">
const navOpen = ref(false)
const route = useRoute()

watch(() => route.fullPath, () => {
  navOpen.value = false
})

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') navOpen.value = false
}
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="min-h-dvh bg-slate-50 text-slate-900 lg:flex">
    <a
      href="#main"
      class="sr-only z-50 rounded-md bg-white px-3 py-2 text-sm font-medium text-slate-900 shadow focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
    >
      Skip to main content
    </a>

    <AppSidebar
      :open="navOpen"
      @close="navOpen = false"
    />

    <div class="flex min-w-0 flex-1 flex-col">
      <!-- Top bar on small screens: the sidebar becomes a drawer -->
      <header class="flex h-14 items-center gap-3 border-b border-slate-200 bg-white px-4 lg:hidden">
        <button
          type="button"
          class="rounded-md p-2 text-slate-700 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          aria-controls="app-sidebar"
          :aria-expanded="navOpen"
          @click="navOpen = !navOpen"
        >
          <span class="sr-only">{{ navOpen ? 'Close navigation' : 'Open navigation' }}</span>
          <svg
            class="size-5"
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
          >
            <path d="M3 5h14v1.5H3zm0 4.25h14v1.5H3zM3 13.5h14V15H3z" />
          </svg>
        </button>
        <span class="text-base font-semibold tracking-tight">SupportPilot</span>
      </header>

      <ReplayModeBanner />

      <main
        id="main"
        tabindex="-1"
        class="flex-1 px-4 py-6 focus:outline-none sm:px-6 lg:px-10 lg:py-8"
      >
        <div class="mx-auto max-w-6xl">
          <slot />
        </div>
      </main>
    </div>
  </div>
</template>
