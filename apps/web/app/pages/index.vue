<script setup lang="ts">
import type { InboxTicket } from '~~/types/aliases'
import type { AnalysisUiError } from '~/utils/api-errors'

useHead({ title: 'Inbox · SupportPilot' })
usePageTrail(() => [{ label: 'Inbox' }])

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

const summary = computed(() => `${inboxSummary(data.value?.tickets ?? [])} Not analysed first, then most urgent first.`)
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

    <div
      v-else-if="status === 'pending' && !data"
      class="space-y-px overflow-hidden rounded ring-1 ring-default"
      role="status"
    >
      <span class="sr-only">Loading tickets…</span>
      <div
        v-for="n in 4"
        :key="n"
        class="flex gap-4 bg-default px-5 py-4"
        aria-hidden="true"
      >
        <USkeleton class="h-6 w-24" />
        <div class="flex-1 space-y-2">
          <USkeleton class="h-4 w-1/3" />
          <USkeleton class="h-4 w-3/4" />
        </div>
      </div>
    </div>

    <section
      v-else-if="!data?.tickets.length"
      aria-labelledby="inbox-empty-title"
      class="rounded border border-dashed border-accented bg-default px-6 py-8 text-center"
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
