<script setup lang="ts">
import type { InboxPriority, TicketResponse } from '~~/types/aliases'
import type { AnalysisUiError } from '~/utils/api-errors'

const route = useRoute()
const router = useRouter()
const ticketId = computed(() => String(route.params.id))

useHead({ title: 'Ticket · SupportPilot' })

// Errors are caught here and kept as UI states, so the page never throws on a bad ID.
const { data, status, refresh } = await useAsyncData(
  () => `ticket-${ticketId.value}`,
  async (): Promise<{ ticket: TicketResponse | null, error: AnalysisUiError | null }> => {
    try {
      return { ticket: await ticketsApi.get(ticketId.value), error: null }
    }
    catch (thrown) {
      return { ticket: null, error: toAnalysisError(thrown) }
    }
  },
  { getCachedData: freshAfterHydration },
)
const ticket = computed(() => data.value?.ticket ?? null)
const loadError = computed(() => data.value?.error ?? null)
const analysis = computed(() => ticket.value?.latest_analysis ?? null)
usePageTrail(() => [
  { label: 'Inbox', to: '/' },
  { label: ticket.value ? ticket.value.subject || 'No subject' : 'Ticket' },
])
// The same sign as the inbox row: the decision's final priority ("rules"). An analysis without
// a decision (older responses) falls back to the AI's suggestion, labelled as such ("llm").
const priority = computed<InboxPriority | null>(() => {
  if (!analysis.value) return null
  const decision = analysis.value.decision
  return decision
    ? { level: decision.priority.final, source: 'rules' }
    : { level: analysis.value.interpretation.priority_suggestion.level, source: 'llm' }
})

const { run: runAnalysis, pending: analyzing, error: analysisError } = useApiAction(
  ticketsApi.analyze,
)

async function analyze() {
  if (await runAnalysis(ticketId.value)) await refresh()
}

// Arriving from the new-ticket page: analyse straight away, once.
onMounted(async () => {
  if (route.query.analyze !== '1') return
  await router.replace({ query: {} })
  if (ticket.value?.status === 'new') await analyze()
})
</script>

<template>
  <div class="space-y-6">
    <template v-if="ticket">
      <PageHeader
        :title="ticket.subject || 'No subject'"
        :muted="!ticket.subject"
      >
        <template #status>
          <PrioritySign
            :priority="priority"
            inline
          />
        </template>
        <template #meta>
          <span class="inline-flex items-center gap-1.5">
            <UIcon
              name="i-lucide-clock"
              class="size-4"
              aria-hidden="true"
            />
            <span class="sr-only">Received</span>
            <NuxtTime
              :datetime="ticket.received_at"
              locale="en-GB" date-style="medium" time-style="short"
            />
          </span>
          <span class="inline-flex items-center gap-1.5">
            <UIcon
              :name="CHANNEL_ICONS[ticket.channel]"
              class="size-4"
              aria-hidden="true"
            />
            <span class="sr-only">Channel</span>
            {{ CHANNEL_LABELS[ticket.channel] }}
          </span>
          <span
            v-if="ticket.external_id"
            class="inline-flex items-center gap-1.5"
          >
            <UIcon
              name="i-lucide-hash"
              class="size-4"
              aria-hidden="true"
            />
            <span class="sr-only">External ID</span>
            <span class="tabular-nums">{{ ticket.external_id }}</span>
          </span>
        </template>
      </PageHeader>

      <TicketWorkspace
        :ticket="ticket"
        :analysis="analysis"
        :analyzing="analyzing"
      >
        <template #analysis-empty>
          <div class="space-y-4">
            <UAlert
              v-if="analysisError"
              role="alert"
              color="error"
              variant="subtle"
              icon="i-lucide-circle-alert"
              :title="analysisError.title"
              :description="analysisError.message"
            />
            <div
              v-if="analyzing"
              class="space-y-2"
              aria-hidden="true"
            >
              <USkeleton class="h-4 w-11/12" />
              <USkeleton class="h-4 w-4/5" />
              <USkeleton class="h-4 w-2/3" />
            </div>
            <div class="flex flex-wrap items-center gap-3">
              <UButton
                v-if="!analysisError || analysisError.retryable"
                icon="i-lucide-signpost"
                :loading="analyzing"
                :disabled="analyzing"
                :label="analyzing ? 'Analysing…' : analysisError ? 'Try again' : 'Analyse ticket'"
                @click="analyze"
              />
              <p
                class="text-sm text-muted"
                aria-live="polite"
              >
                {{ analyzing ? 'Reading the customer\'s message…' : '' }}
              </p>
            </div>
          </div>
        </template>
      </TicketWorkspace>
    </template>

    <section
      v-else-if="loadError"
      aria-labelledby="ticket-error-title"
      class="rounded border border-dashed border-accented bg-default px-6 py-8 text-center"
    >
      <UIcon
        name="i-lucide-file-question"
        class="mx-auto size-8 text-muted"
        aria-hidden="true"
      />
      <h1
        id="ticket-error-title"
        class="mt-3 text-lg font-bold text-highlighted"
      >
        {{ loadError.title }}
      </h1>
      <p class="mx-auto mt-2 max-w-md text-sm text-muted">
        {{ loadError.message }}
      </p>
      <div class="mt-5 flex justify-center gap-2">
        <UButton
          v-if="loadError.retryable"
          label="Try again"
          color="neutral"
          variant="outline"
          @click="refresh()"
        />
        <UButton
          to="/"
          icon="i-lucide-inbox"
          label="Back to inbox"
        />
      </div>
    </section>

    <div
      v-else-if="status === 'pending'"
      class="space-y-6"
      role="status"
    >
      <span class="sr-only">Loading the ticket…</span>
      <USkeleton class="h-8 w-1/2" />
      <div class="grid gap-6 lg:grid-cols-3">
        <USkeleton class="h-80 lg:col-span-2" />
        <USkeleton class="h-80" />
      </div>
    </div>
  </div>
</template>
