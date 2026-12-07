<script setup lang="ts">
import type { InformationSource } from '~~/types/aliases'

const props = defineProps<{ source: InformationSource }>()

// Colour supports the label; the text alone carries the meaning.
const styles: Record<InformationSource, string> = {
  ticket: 'bg-slate-100 text-slate-700 ring-slate-300',
  llm: 'bg-violet-50 text-violet-800 ring-violet-200',
  business_api: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  policy_retrieval: 'bg-sky-50 text-sky-800 ring-sky-200',
  rules: 'bg-amber-50 text-amber-900 ring-amber-200',
}
</script>

<template>
  <span
    class="inline-flex items-center rounded px-1.5 py-0.5 text-xs font-medium ring-1 ring-inset"
    :class="styles[props.source]"
  >
    {{ SOURCE_LABELS[props.source] }}
  </span>
</template>
