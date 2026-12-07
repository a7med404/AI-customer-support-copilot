<script setup lang="ts">
import type { InboxPriority } from '~~/types/aliases'

/**
 * A ticket's priority as a sign: on the plate of the source it came from (yellow: the AI's
 * suggestion; Milestone 3 adds the rules' final priority), or a neutral "Not analysed" plate.
 * Urgent also gets a siren, a shape cue, because colour here means the source, not urgency.
 */
const props = defineProps<{ priority: InboxPriority | null }>()

const PLATE_BY_SOURCE = {
  llm: SOURCE_PLATE_CLASSES.llm,
  rules: SOURCE_PLATE_CLASSES.rules,
} as const
</script>

<template>
  <span class="inline-flex flex-col items-start gap-1">
    <span
      v-if="props.priority"
      class="inline-flex items-center gap-1 rounded-sm px-2 py-0.5 text-sm font-bold whitespace-nowrap"
      :class="PLATE_BY_SOURCE[props.priority.source]"
    >
      <UIcon
        v-if="props.priority.level === 'urgent'"
        name="i-lucide-siren"
        class="size-4"
        aria-hidden="true"
      />
      {{ PRIORITY_LABELS[props.priority.level] }}
    </span>
    <span
      v-else
      class="inline-flex rounded-sm px-2 py-0.5 text-sm font-medium whitespace-nowrap"
      :class="EMPTY_PLATE_CLASSES"
    >
      {{ TICKET_STATUS_LABELS.new }}
    </span>
    <span
      v-if="props.priority"
      class="text-xs text-muted"
    >
      {{ PRIORITY_SOURCE_LABELS[props.priority.source] }}
    </span>
  </span>
</template>
