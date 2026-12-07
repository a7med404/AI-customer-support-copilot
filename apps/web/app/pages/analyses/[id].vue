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
        :description="`From ${record.ticket.customer_email}. Analysis ${record.response.analysis_id}.`"
      >
        <template #actions>
          <UButton
            to="/tickets/new"
            icon="i-lucide-square-pen"
            label="New ticket"
            color="neutral"
            variant="outline"
          />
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
        class="rounded-lg border border-dashed border-accented bg-default px-6 py-12 text-center"
      >
        <h2
          id="analysis-missing-title"
          class="text-base font-semibold text-highlighted"
        >
          This analysis isn't available
        </h2>
        <p class="mx-auto mt-2 max-w-md text-sm text-muted">
          Analyses aren't stored yet, so they're lost when the page is reloaded or opened in a new
          tab. Submit the ticket again to analyse it.
        </p>
        <UButton
          to="/tickets/new"
          icon="i-lucide-square-pen"
          label="New ticket"
          class="mt-5"
        />
      </section>
    </template>
  </div>
</template>
