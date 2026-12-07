<script setup lang="ts">
import type {
  AnalysisMeta,
  AnalysisWarning,
  Entities,
  InterpretationSection,
} from '~~/types/aliases'

const props = defineProps<{
  interpretation?: InterpretationSection | null
  warnings?: AnalysisWarning[]
  meta?: AnalysisMeta | null
}>()

const isReplay = computed(() => props.meta?.model.startsWith('replay:') ?? false)

const SINGLE_ENTITIES: ReadonlyArray<{ key: keyof Entities, label: string }> = [
  { key: 'booking_reference', label: 'Booking reference' },
  { key: 'airport', label: 'Airport' },
  { key: 'car_park', label: 'Car park' },
  { key: 'flight_time', label: 'Flight time' },
  { key: 'flight_number', label: 'Flight number' },
  { key: 'licence_plate', label: 'Licence plate' },
]

const extracted = computed(() => {
  const entities = props.interpretation?.entities
  if (!entities) return []
  const items: { label: string, value: string }[] = []
  for (const { key, label } of SINGLE_ENTITIES) {
    const value = entities[key]
    if (typeof value === 'string') items.push({ label, value })
  }
  for (const date of entities.dates) {
    items.push({ label: `Date (${DATE_ROLE_LABELS[date.role].toLowerCase()})`, value: date.value })
  }
  for (const amount of entities.amounts) {
    items.push({ label: 'Amount', value: `${amount.value} ${amount.currency}` })
  }
  return items
})
</script>

<template>
  <WorkspaceSection
    title="AI analysis"
    :source="props.interpretation ? 'llm' : undefined"
  >
    <UnavailableState
      v-if="!props.interpretation"
      message="No analysis yet."
    />

    <div
      v-else
      class="space-y-5 text-sm"
    >
      <!-- AI text is rendered as text, never as HTML. -->
      <p class="leading-relaxed text-slate-800">
        {{ props.interpretation.summary }}
      </p>

      <dl class="grid gap-x-6 gap-y-2 sm:grid-cols-[auto_1fr]">
        <dt class="text-slate-500">
          Category
        </dt>
        <dd class="text-slate-900">
          {{ CATEGORY_LABELS[props.interpretation.category] }}
          <span class="text-slate-400">›</span>
          {{ SUBCATEGORY_LABELS[props.interpretation.subcategory] }}
        </dd>
        <dt class="text-slate-500">
          Intent
        </dt>
        <dd class="text-slate-900">
          {{ INTENT_LABELS[props.interpretation.intent] }}
        </dd>
        <dt class="text-slate-500">
          Sentiment
        </dt>
        <dd class="text-slate-900">
          {{ SENTIMENT_LABELS[props.interpretation.sentiment] }}
        </dd>
        <dt class="text-slate-500">
          Suggested priority
        </dt>
        <dd class="text-slate-900">
          <span class="font-medium">{{ PRIORITY_LABELS[props.interpretation.priority_suggestion.level] }}</span>
          <span class="text-slate-600"> · {{ props.interpretation.priority_suggestion.reason }}</span>
        </dd>
      </dl>

      <div>
        <h3 class="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Extracted details
        </h3>
        <p class="mt-1 text-xs text-slate-500">
          Read from the customer's message. Not verified.
        </p>
        <dl
          v-if="extracted.length"
          class="mt-2 grid gap-x-6 gap-y-1.5 sm:grid-cols-[auto_1fr]"
        >
          <template
            v-for="item in extracted"
            :key="`${item.label}-${item.value}`"
          >
            <dt class="text-slate-500">
              {{ item.label }}
            </dt>
            <dd class="font-mono text-slate-900">
              {{ item.value }}
            </dd>
          </template>
        </dl>
        <p
          v-else
          class="mt-2 text-slate-600"
        >
          None found.
        </p>
      </div>

      <div
        v-if="props.warnings?.length"
        role="note"
        aria-label="Warnings"
        class="rounded-md border border-amber-200 bg-amber-50 px-3 py-2"
      >
        <h3 class="text-xs font-semibold uppercase tracking-wide text-amber-900">
          Check before replying
        </h3>
        <ul class="mt-1 list-disc space-y-1 pl-5 text-amber-900">
          <li
            v-for="warning in props.warnings"
            :key="warning.code + warning.message"
          >
            {{ warning.message }}
          </li>
        </ul>
      </div>

      <div
        v-if="props.meta"
        class="border-t border-slate-100 pt-4"
      >
        <h3 class="text-xs font-semibold uppercase tracking-wide text-slate-500">
          About this analysis
        </h3>
        <p
          v-if="isReplay"
          class="mt-1 text-xs text-amber-800"
        >
          Recorded response (replay mode), not a live model call.
        </p>
        <dl class="mt-2 grid gap-x-6 gap-y-1 text-xs sm:grid-cols-[auto_1fr]">
          <dt class="text-slate-500">
            Model
          </dt>
          <dd class="font-mono text-slate-700">
            {{ props.meta.model }}
          </dd>
          <dt class="text-slate-500">
            Prompt · taxonomy
          </dt>
          <dd class="font-mono text-slate-700">
            {{ props.meta.prompt_version }} · v{{ props.meta.taxonomy_version }}
          </dd>
          <dt class="text-slate-500">
            Time
          </dt>
          <dd class="text-slate-700">
            {{ props.meta.latency_ms.total }} ms total, {{ props.meta.latency_ms.llm }} ms model
          </dd>
          <template v-if="props.meta.usage">
            <dt class="text-slate-500">
              Tokens
            </dt>
            <dd class="text-slate-700">
              {{ props.meta.usage.input_tokens }} in, {{ props.meta.usage.output_tokens }} out
            </dd>
          </template>
        </dl>
      </div>
    </div>
  </WorkspaceSection>
</template>
