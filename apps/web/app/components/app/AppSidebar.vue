<script setup lang="ts">
defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const links = [
  { to: '/', label: 'Inbox' },
  { to: '/tickets/new', label: 'New ticket' },
]
</script>

<template>
  <!-- Backdrop for the mobile drawer -->
  <div
    v-if="open"
    class="fixed inset-0 z-30 bg-slate-900/30 lg:hidden"
    aria-hidden="true"
    @click="emit('close')"
  />
  <aside
    id="app-sidebar"
    class="fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0"
    :class="open ? 'translate-x-0' : '-translate-x-full'"
  >
    <div class="flex h-14 items-center border-b border-slate-200 px-5">
      <NuxtLink
        to="/"
        class="rounded text-base font-semibold tracking-tight text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        @click="emit('close')"
      >
        SupportPilot
      </NuxtLink>
    </div>

    <nav
      aria-label="Main"
      class="flex-1 px-3 py-4"
    >
      <ul class="space-y-1">
        <li
          v-for="link in links"
          :key="link.to"
        >
          <NuxtLink
            :to="link.to"
            class="block rounded-md px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
            exact-active-class="bg-slate-100 text-slate-900"
            @click="emit('close')"
          >
            {{ link.label }}
          </NuxtLink>
        </li>
      </ul>
    </nav>

    <div class="border-t border-slate-200 px-5 py-4">
      <BackendStatus />
    </div>
  </aside>
</template>
