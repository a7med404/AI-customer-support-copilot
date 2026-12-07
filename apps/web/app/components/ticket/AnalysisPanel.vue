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

const RECORDED = 'Not applicable: a recorded response made no model call'
const tokens = computed(() => {
  const usage = props.meta?.usage
  if (usage) return `${usage.input_tokens} in, ${usage.output_tokens} out`
  return isReplay.value ? RECORDED : 'Not reported by the model'
})
const cost = computed(() => {
  const meta = props.meta
  if (meta?.estimated_cost_usd) return `${meta.estimated_cost_usd} USD`
  if (isReplay.value) return RECORDED
  return meta?.usage
    ? 'Not available: no price is configured for this model'
    : 'Not available: no token usage was reported'
})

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
    icon="i-lucide-signpost"
    :source="props.interpretation ? 'llm' : undefined"
  >
    <UnavailableState
      v-if="!props.interpretation"
      message="No analysis yet."
    >
      <!-- The page's analyse action, progress and errors go here, where the result will appear. -->
      <slot
        v-if="$slots.empty"
        name="empty"
      />
    </UnavailableState>

    <div
      v-else
      class="space-y-6"
    >
      <!-- AI text is rendered as text, never as HTML. -->
      <p class="max-w-prose text-base leading-relaxed text-default">
        {{ props.interpretation.summary }}
      </p>

      <dl class="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[8rem_1fr]">
        <dt class="text-muted">
          Category
        </dt>
        <dd class="text-highlighted">
          {{ CATEGORY_LABELS[props.interpretation.category] }}
          <span
            class="text-dimmed"
            aria-hidden="true"
          >›</span>
          <span class="sr-only">, </span>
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
        <dd>
          <span class="font-bold text-highlighted">{{ PRIORITY_LABELS[props.interpretation.priority_suggestion.level] }}</span>
          <span class="block text-muted">{{ props.interpretation.priority_suggestion.reason }}</span>
        </dd>
      </dl>

      <div>
        <h3 class="text-sm font-bold text-highlighted">
          Details the customer mentioned
        </h3>
        <p class="mt-0.5 text-sm text-muted">
          Read from the customer's message. Not verified.
        </p>
        <dl
          v-if="extracted.length"
          class="mt-3 grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-[8rem_1fr]"
        >
          <template
            v-for="item in extracted"
            :key="`${item.label}-${item.value}`"
          >
            <dt class="text-muted">
              {{ item.label }}
            </dt>
            <dd class="tracking-wide text-highlighted tabular-nums">
              {{ item.value }}
            </dd>
          </template>
        </dl>
        <p
          v-else
          class="mt-3 text-sm text-muted"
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
        class="border-t border-default pt-4"
      >
        <h3 class="text-sm font-bold text-highlighted">
          About this analysis
        </h3>
        <p
          v-if="isReplay"
          class="mt-0.5 text-sm text-muted"
        >
          Recorded response (replay mode), not a live model call.
        </p>
        <dl class="mt-3 grid gap-x-6 gap-y-1 text-xs sm:grid-cols-[8rem_1fr]">
          <dt class="text-muted">
            Model
          </dt>
          <dd class="text-toned">
            {{ props.meta.model }}
          </dd>
          <dt class="text-muted">
            Prompt version
          </dt>
          <dd class="text-toned">
            {{ props.meta.prompt_version }}
          </dd>
          <dt class="text-muted">
            Taxonomy version
          </dt>
          <dd class="text-toned">
            {{ props.meta.taxonomy_version }}
          </dd>
          <dt class="text-muted">
            Time
          </dt>
          <dd class="text-toned tabular-nums">
            {{ props.meta.latency_ms.total }} ms in total, {{ props.meta.latency_ms.llm }} ms in the model
          </dd>
          <!-- Always shown: a missing value says why it's missing instead of disappearing. -->
          <dt class="text-muted">
            Tokens
          </dt>
          <dd
            class="tabular-nums"
            :class="props.meta.usage ? 'text-toned' : 'text-muted'"
          >
            {{ tokens }}
          </dd>
          <dt class="text-muted">
            Estimated cost
          </dt>
          <dd
            class="tabular-nums"
            :class="props.meta.estimated_cost_usd ? 'text-toned' : 'text-muted'"
          >
            {{ cost }}
          </dd>
        </dl>
      </div>
    </div>
  </WorkspaceSection>
</template>
