<script setup lang="ts">
import type { InboxPriority } from '~~/types/aliases'

/**
 * A ticket's priority, readable at a glance: severity colour plus its own icon and the label
 * (utils/label-styles.ts). Where it came from is written underneath ("AI-suggested", later
 * "Final"), so the source is never implied by colour. "Not analysed" is neutral.
 */
const props = defineProps<{ priority: InboxPriority | null }>()

const style = computed(() => (props.priority ? PRIORITY_STYLES[props.priority.level] : null))
</script>

<template>
  <span class="inline-flex flex-col items-start gap-1">
    <UBadge
      v-if="props.priority && style"
      :color="style.color"
      variant="subtle"
      :icon="style.icon"
      class="font-bold"
    >
      {{ PRIORITY_LABELS[props.priority.level] }}
    </UBadge>
    <UBadge
      v-else
      color="neutral"
      variant="outline"
      icon="i-lucide-circle-dashed"
    >
      {{ TICKET_STATUS_LABELS.new }}
    </UBadge>
    <span
      v-if="props.priority"
      class="text-xs text-muted"
    >
      {{ PRIORITY_SOURCE_LABELS[props.priority.source] }}
    </span>
  </span>
</template>
