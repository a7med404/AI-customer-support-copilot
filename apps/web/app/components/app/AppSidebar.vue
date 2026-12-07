<script setup lang="ts">
defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const route = useRoute()

// Only pages that exist. The inbox is also active on a ticket, which is opened from it.
const links = [
  { to: '/', label: 'Inbox', icon: 'i-lucide-inbox', active: (path: string) => path === '/' || (path.startsWith('/tickets/') && path !== '/tickets/new') },
  { to: '/tickets/new', label: 'New ticket', icon: 'i-lucide-square-pen', active: (path: string) => path === '/tickets/new' },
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
    class="glass fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-default transition-transform lg:sticky lg:top-0 lg:h-dvh lg:translate-x-0 lg:bg-default lg:shadow-none lg:backdrop-filter-none"
    :class="open ? 'translate-x-0' : '-translate-x-full'"
  >
    <div class="flex h-16 items-center border-b border-default px-5">
      <ULink
        to="/"
        class="flex items-center gap-2.5 rounded"
        @click="emit('close')"
      >
        <!-- The mark is a small sign plate: the product's visual language in one glyph. -->
        <span
          class="flex size-8 items-center justify-center rounded-sm"
          :class="SOURCE_PLATE_CLASSES.llm"
          aria-hidden="true"
        >
          <UIcon
            name="i-lucide-signpost"
            class="size-5"
          />
        </span>
        <span class="leading-tight">
          <span class="block text-base font-bold tracking-tight text-highlighted">SupportPilot</span>
          <span class="block text-xs text-muted">ParkFly customer support</span>
        </span>
      </ULink>
    </div>

    <nav
      aria-label="Main"
      class="flex-1 px-3 py-5"
    >
      <p
        id="nav-workspace"
        class="px-3 pb-2 text-xs font-medium text-muted"
      >
        Workspace
      </p>
      <ul
        class="space-y-0.5"
        aria-labelledby="nav-workspace"
      >
        <li
          v-for="link in links"
          :key="link.to"
        >
          <UButton
            :to="link.to"
            :icon="link.icon"
            :label="link.label"
            color="neutral"
            :variant="link.active(route.path) ? 'soft' : 'ghost'"
            :aria-current="link.active(route.path) ? 'page' : undefined"
            block
            class="justify-start"
            :class="link.active(route.path) ? 'font-semibold text-highlighted' : 'text-toned'"
            @click="emit('close')"
          />
        </li>
      </ul>
    </nav>

    <div class="space-y-2 border-t border-default px-5 py-4">
      <BackendStatus />
    </div>
  </aside>
</template>
