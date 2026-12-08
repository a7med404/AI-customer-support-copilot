<script setup lang="ts">
import type { InboxPriority } from '~~/types/aliases'

/**
 * A ticket's priority, readable at a glance: severity colour plus its own icon and the label
 * (utils/label-styles.ts). Where it came from is written next to it ("AI-suggested", later
 * "Final"), so the source is never implied by colour. "Not analysed" is neutral.
 * Stacked in the inbox's narrow column; `inline` puts the source beside the badge (page header).
 */
const props = defineProps<{
  priority: InboxPriority | null
  inline?: boolean
}>()

const style = computed(() => (props.priority ? PRIORITY_STYLES[props.priority.level] : null))
</script>

<template>
  <span
    class="inline-flex"
    :class="props.inline ? 'flex-row items-center gap-2' : 'flex-col items-start gap-1'"
  >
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
