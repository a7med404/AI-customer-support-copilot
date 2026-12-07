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
  <section
    class="rounded-lg border border-slate-200 bg-white"
    :aria-labelledby="headingId"
  >
    <div class="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
      <h2
        :id="headingId"
        class="text-sm font-semibold text-slate-900"
      >
        {{ props.title }}
      </h2>
      <SourceBadge
        v-if="props.source"
        :source="props.source"
      />
    </div>
    <div class="px-5 py-4">
      <slot />
    </div>
  </section>
</template>
