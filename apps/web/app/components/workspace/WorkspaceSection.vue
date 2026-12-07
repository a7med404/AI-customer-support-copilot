<script setup lang="ts">
import type { InformationSource } from '~~/types/aliases'

const props = defineProps<{
  title: string
  /** Trust label for the whole section; omit when the section has no data yet. */
  source?: InformationSource
}>()

const headingId = useId()
</script>

<template>
  <UCard
    as="section"
    :aria-labelledby="headingId"
    :ui="{ header: 'flex items-center justify-between gap-3 py-3 sm:py-3' }"
  >
    <template #header>
      <h2
        :id="headingId"
        class="text-sm font-semibold text-highlighted"
      >
        {{ props.title }}
      </h2>
      <SourceBadge
        v-if="props.source"
        :source="props.source"
      />
    </template>
    <slot />
  </UCard>
</template>
