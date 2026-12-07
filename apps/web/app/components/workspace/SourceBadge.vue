<script setup lang="ts">
import type { BadgeProps } from '@nuxt/ui'
import type { InformationSource } from '~~/types/aliases'

const props = defineProps<{ source: InformationSource }>()

// Colour supports the label; the text alone carries the meaning.
const colors: Record<InformationSource, BadgeProps['color']> = {
  ticket: 'neutral',
  llm: 'secondary',
  business_api: 'success',
  policy_retrieval: 'info',
  rules: 'warning',
}
</script>

<template>
  <UBadge
    :color="colors[props.source]"
    variant="subtle"
    size="sm"
    class="shrink-0 whitespace-nowrap"
  >
    {{ SOURCE_LABELS[props.source] }}
  </UBadge>
</template>
