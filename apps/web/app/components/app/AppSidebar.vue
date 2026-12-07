<script setup lang="ts">
defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const route = useRoute()
const links = [
  { to: '/', label: 'Inbox', icon: 'i-lucide-inbox' },
  { to: '/tickets/new', label: 'New ticket', icon: 'i-lucide-square-pen' },
]
</script>

<template>
  <!-- Backdrop for the mobile drawer -->
  <div
    v-if="open"
    class="fixed inset-0 z-30 bg-inverted/30 lg:hidden"
    aria-hidden="true"
    @click="emit('close')"
  />
  <aside
    id="app-sidebar"
    class="fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-default bg-default transition-transform lg:static lg:translate-x-0"
    :class="open ? 'translate-x-0' : '-translate-x-full'"
  >
    <div class="flex h-14 items-center border-b border-default px-5">
      <ULink
        to="/"
        class="rounded text-base font-semibold tracking-tight text-highlighted"
        @click="emit('close')"
      >
        SupportPilot
      </ULink>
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
          <UButton
            :to="link.to"
            :icon="link.icon"
            :label="link.label"
            color="neutral"
            :variant="route.path === link.to ? 'soft' : 'ghost'"
            :aria-current="route.path === link.to ? 'page' : undefined"
            block
            class="justify-start"
            @click="emit('close')"
          />
        </li>
      </ul>
    </nav>

    <div class="border-t border-default px-5 py-4">
      <BackendStatus />
    </div>
  </aside>
</template>
