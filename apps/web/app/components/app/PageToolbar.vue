<script setup lang="ts">
/**
 * The sticky toolbar at the top of the content: where you are (breadcrumbs) and how analyses
 * are produced right now (the replay pill). It floats over the page as it scrolls, so it's the
 * one surface made of liquid glass (.glass, assets/css/main.css).
 */
const trail = usePageTrail()

const items = computed(() =>
  trail.value.map((item, index, all) => ({
    label: item.label,
    to: index < all.length - 1 ? item.to : undefined,
  })),
)
</script>

<template>
  <div class="glass sticky top-0 z-20 flex min-h-14 items-center gap-4 px-4 sm:px-6 lg:px-10">
    <div class="flex min-w-0 flex-1 items-center gap-3">
      <slot name="leading" />
      <!--
        Client-only: pages set the trail during their own setup, after the layout has already
        rendered this toolbar on the server. Rendering it in the browser avoids a hydration
        mismatch; the placeholder keeps the height, so nothing shifts.
      -->
      <ClientOnly>
        <UBreadcrumb
          v-if="items.length"
          :items="items"
          :ui="{ link: 'text-sm', linkLabel: 'truncate max-w-[36ch]' }"
        />
        <template #fallback>
          <span
            class="block h-5"
            aria-hidden="true"
          />
        </template>
      </ClientOnly>
    </div>
    <ReplayModeBanner />
  </div>
</template>
