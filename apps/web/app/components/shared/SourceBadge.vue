<script setup lang="ts">
import type { InformationSource } from '~~/types/aliases'

const props = defineProps<{ source: InformationSource }>()
</script>

<template>
  <!-- A small version of the section sign plate, for a part of a section. -->
  <span
    class="inline-flex shrink-0 items-center rounded-sm px-2 py-0.5 text-xs font-semibold whitespace-nowrap"
    :class="SOURCE_PLATE_CLASSES[props.source]"
  >
    {{ SOURCE_LABELS[props.source] }}
  </span>
</template>
