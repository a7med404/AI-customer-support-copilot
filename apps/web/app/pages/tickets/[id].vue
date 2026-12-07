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
// The same sign as the inbox row: the latest analysis's suggestion is the AI's ("llm").
const priority = computed<InboxPriority | null>(() =>
  analysis.value
    ? { level: analysis.value.interpretation.priority_suggestion.level, source: 'llm' }
    : null,
)

const { run: runAnalysis, pending: analysing, error: analysisError } = useApiAction(
  ticketsApi.analyse,
)

async function analyse() {
  if (await runAnalysis(ticketId.value)) await refresh()
}

// Arriving from the new-ticket page: analyse straight away, once.
onMounted(async () => {
  if (route.query.analyse !== '1') return
  await router.replace({ query: {} })
  if (ticket.value?.status === 'new') await analyse()
})
</script>

<template>
  <div class="space-y-6">
    <ULink
      to="/"
      class="inline-flex items-center gap-1.5 text-sm text-muted hover:text-highlighted"
    >
      <UIcon
        name="i-lucide-arrow-left"
        class="size-4"
        aria-hidden="true"
      />
      Back to inbox
    </ULink>

    <template v-if="ticket">
      <div class="flex flex-wrap items-start gap-x-5 gap-y-3">
        <PrioritySign :priority="priority" />
        <div class="min-w-0">
          <h1
            class="text-2xl font-semibold tracking-tight"
            :class="ticket.subject ? 'text-highlighted' : 'text-muted'"
          >
            {{ ticket.subject || 'No subject' }}
          </h1>
          <p
            v-if="ticket.external_id"
            class="mt-1 text-sm text-muted"
          >
            External ID {{ ticket.external_id }}
          </p>
        </div>
      </div>

      <TicketWorkspace
        :ticket="ticket"
        :interpretation="analysis?.interpretation"
        :warnings="analysis?.warnings"
        :meta="analysis?.meta"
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
            <div class="flex flex-wrap items-center gap-3">
              <UButton
                v-if="!analysisError || analysisError.retryable"
                icon="i-lucide-signpost"
                :loading="analysing"
                :disabled="analysing"
                :label="analysing ? 'Analysing…' : analysisError ? 'Try again' : 'Analyse ticket'"
                @click="analyse"
              />
              <p
                class="text-sm text-muted"
                aria-live="polite"
              >
                {{ analysing ? 'Reading the customer\'s message…' : '' }}
              </p>
            </div>
          </div>
        </template>
      </TicketWorkspace>
    </template>

    <section
      v-else-if="loadError"
      aria-labelledby="ticket-error-title"
      class="rounded border border-dashed border-accented bg-default px-6 py-12 text-center"
    >
      <h1
        id="ticket-error-title"
        class="text-lg font-bold text-highlighted"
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
          label="Inbox"
        />
      </div>
    </section>

    <p
      v-else-if="status === 'pending'"
      class="text-sm text-muted"
      role="status"
    >
      Loading the ticket…
    </p>
  </div>
</template>
