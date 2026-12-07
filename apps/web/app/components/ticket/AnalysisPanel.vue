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
      <p class="leading-relaxed text-default">
        {{ props.interpretation.summary }}
      </p>

      <dl class="grid gap-x-6 gap-y-2 sm:grid-cols-[auto_1fr]">
        <dt class="text-muted">
          Category
        </dt>
        <dd class="text-highlighted">
          {{ CATEGORY_LABELS[props.interpretation.category] }}
          <span class="text-dimmed">›</span>
          {{ SUBCATEGORY_LABELS[props.interpretation.subcategory] }}
        </dd>
        <dt class="text-muted">
          Intent
        </dt>
        <dd class="text-highlighted">
          {{ INTENT_LABELS[props.interpretation.intent] }}
        </dd>
        <dt class="text-muted">
          Sentiment
        </dt>
        <dd class="text-highlighted">
          {{ SENTIMENT_LABELS[props.interpretation.sentiment] }}
        </dd>
        <dt class="text-muted">
          Suggested priority
        </dt>
        <dd class="text-highlighted">
          <span class="font-medium">{{ PRIORITY_LABELS[props.interpretation.priority_suggestion.level] }}</span>
          <span class="text-muted"> · {{ props.interpretation.priority_suggestion.reason }}</span>
        </dd>
      </dl>

      <div>
        <h3 class="text-xs font-semibold uppercase tracking-wide text-muted">
          Extracted details
        </h3>
        <p class="mt-1 text-xs text-muted">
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
            <dt class="text-muted">
              {{ item.label }}
            </dt>
            <dd class="font-mono text-highlighted">
              {{ item.value }}
            </dd>
          </template>
        </dl>
        <p
          v-else
          class="mt-2 text-muted"
        >
          None found.
        </p>
      </div>

      <UAlert
        v-if="props.warnings?.length"
        role="note"
        aria-label="Warnings"
        color="warning"
        variant="subtle"
        icon="i-lucide-triangle-alert"
        title="Check before replying"
      >
        <template #description>
          <ul class="list-disc space-y-1 pl-5">
            <li
              v-for="warning in props.warnings"
              :key="warning.code + warning.message"
            >
              {{ warning.message }}
            </li>
          </ul>
        </template>
      </UAlert>

      <div
        v-if="props.meta"
        class="border-t border-muted pt-4"
      >
        <h3 class="text-xs font-semibold uppercase tracking-wide text-muted">
          About this analysis
        </h3>
        <p
          v-if="isReplay"
          class="mt-1 text-xs text-warning"
        >
          Recorded response (replay mode), not a live model call.
        </p>
        <dl class="mt-2 grid gap-x-6 gap-y-1 text-xs sm:grid-cols-[auto_1fr]">
          <dt class="text-muted">
            Model
          </dt>
          <dd class="font-mono text-toned">
            {{ props.meta.model }}
          </dd>
          <dt class="text-muted">
            Prompt · taxonomy
          </dt>
          <dd class="font-mono text-toned">
            {{ props.meta.prompt_version }} · v{{ props.meta.taxonomy_version }}
          </dd>
          <dt class="text-muted">
            Time
          </dt>
          <dd class="text-toned">
            {{ props.meta.latency_ms.total }} ms total, {{ props.meta.latency_ms.llm }} ms model
          </dd>
          <template v-if="props.meta.usage">
            <dt class="text-muted">
              Tokens
            </dt>
            <dd class="text-toned">
              {{ props.meta.usage.input_tokens }} in, {{ props.meta.usage.output_tokens }} out
            </dd>
          </template>
        </dl>
      </div>
    </div>
  </WorkspaceSection>
</template>
