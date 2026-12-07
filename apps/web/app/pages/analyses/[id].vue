<script setup lang="ts">
const route = useRoute()
const analysisId = computed(() => String(route.params.id))
const record = computed(() => useAnalysisStore().get(analysisId.value))

useHead({ title: 'Ticket analysis · SupportPilot' })
</script>

<template>
  <div class="space-y-6">
    <template v-if="record">
      <PageHeader
        :title="record.ticket.subject || 'Ticket analysis'"
        :description="`From ${record.ticket.customer_email} · analysis ${record.response.analysis_id}`"
      >
        <template #actions>
          <NuxtLink
            to="/tickets/new"
            class="rounded-md border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
          >
            New ticket
          </NuxtLink>
        </template>
      </PageHeader>
      <TicketWorkspace
        :ticket="record.ticket"
        :interpretation="record.response.interpretation"
        :warnings="record.response.warnings"
        :meta="record.response.meta"
      />
    </template>

    <template v-else>
      <PageHeader title="Ticket analysis" />
      <section
        aria-labelledby="analysis-missing-title"
        class="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center"
      >
        <h2
          id="analysis-missing-title"
          class="text-base font-semibold text-slate-900"
        >
          This analysis isn't available
        </h2>
        <p class="mx-auto mt-2 max-w-md text-sm text-slate-600">
          Analyses aren't stored yet, so they're lost when the page is reloaded or opened in a new
          tab. Submit the ticket again to analyse it.
        </p>
        <NuxtLink
          to="/tickets/new"
          class="mt-5 inline-block rounded-md bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          New ticket
        </NuxtLink>
      </section>
    </template>
  </div>
</template>
