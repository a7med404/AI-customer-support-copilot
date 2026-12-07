<script setup lang="ts">
import type { InformationSource } from '~~/types/aliases'

const props = defineProps<{
  title: string
  /** Pictogram on the sign plate (lucide icon name). */
  icon: string
  /** Where the section's information comes from; omit when the section has no data yet. */
  source?: InformationSource
}>()

const headingId = useId()
const plateClass = computed(() => (props.source ? SOURCE_PLATE_CLASSES[props.source] : EMPTY_PLATE_CLASSES))
</script>

<template>
  <section :aria-labelledby="headingId">
    <!-- The sign plate: its colour and label say where this information comes from. -->
    <header
      class="flex min-h-11 items-center gap-3 px-5 py-2"
      :class="plateClass"
    >
      <UIcon
        :name="props.icon"
        class="size-5 shrink-0"
        aria-hidden="true"
      />
      <h2
        :id="headingId"
        class="text-base leading-tight font-bold"
      >
        {{ props.title }}
      </h2>
      <span
        v-if="props.source"
        class="ms-auto text-sm font-medium whitespace-nowrap"
      >
        {{ SOURCE_LABELS[props.source] }}
      </span>
    </header>
    <div class="px-5 py-5">
      <slot />
    </div>
  </section>
</template>
