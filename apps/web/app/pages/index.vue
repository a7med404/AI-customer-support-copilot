<script setup lang="ts">
import type { InboxTicket } from '~~/types/aliases'
import type { AnalysisUiError } from '~/utils/api-errors'

useHead({ title: 'Inbox · SupportPilot' })

// The order comes from the backend (docs/api/tickets-inbox.md); the workspace never re-sorts.
const { data, status, refresh } = await useAsyncData(
  'inbox',
  async (): Promise<{ tickets: InboxTicket[], error: AnalysisUiError | null }> => {
    try {
      return { tickets: (await ticketsApi.list()).tickets, error: null }
    }
    catch (thrown) {
      return { tickets: [], error: toAnalysisError(thrown) }
    }
  },
  { getCachedData: freshAfterHydration },
)

const summary = computed(() => {
  const tickets = data.value?.tickets ?? []
  if (!tickets.length) return 'Tickets waiting for an agent.'
  const waiting = tickets.filter(t => t.status === 'new').length
  const urgent = tickets.filter(t => t.priority?.level === 'urgent').length
  const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`
  return `${count(tickets.length, 'ticket')}: ${waiting} not analysed, ${urgent} urgent. `
    + 'Not analysed first, then most urgent first.'
})
</script>

<template>
  <div class="space-y-6">
    <PageHeader
      title="Inbox"
:description="summary"
    >
      <template #actions>
        <UButton
          to="/tickets/new"
          icon="i-lucide-square-pen"
          label="New ticket"
        />
      </template>
    </PageHeader>

    <UAlert
      v-if="data?.error"
      role="alert"
      color="error"
      variant="subtle"
      icon="i-lucide-circle-alert"
      :title="data.error.title"
      :description="data.error.message"
      :actions="[{ label: 'Try again', color: 'neutral', variant: 'outline', onClick: () => refresh() }]"
    />

    <p
      v-else-if="status === 'pending' && !data"
      class="text-sm text-muted"
      role="status"
    >
      Loading tickets…
    </p>

    <section
      v-else-if="!data?.tickets.length"
      aria-labelledby="inbox-empty-title"
      class="rounded border border-dashed border-accented bg-default px-6 py-12 text-center"
    >
      <h2
        id="inbox-empty-title"
        class="text-base font-bold text-highlighted"
      >
        No tickets yet
      </h2>
      <p class="mx-auto mt-2 max-w-md text-sm text-muted">
        Enter a customer ticket under New ticket to analyse it.
      </p>
    </section>

    <InboxList
      v-else
      :tickets="data.tickets"
    />
  </div>
</template>
