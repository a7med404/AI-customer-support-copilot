<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

useHead({ title: 'New ticket · SupportPilot' })
usePageTrail(() => [{ label: 'Inbox', to: '/' }, { label: 'New ticket' }])

const { run: createTicket, pending, error } = useApiAction(ticketsApi.create)

async function onSubmit(request: AnalyzeTicketRequest) {
  const ticket = await createTicket(request)
  if (!ticket) return // the form shows the error and keeps its values
  // Only the ticket ID goes in the URL, never ticket content or customer details. The ticket
  // view runs the analysis, so its progress, errors and retry live in one place.
  await navigateTo({ path: `/tickets/${ticket.ticket_id}`, query: { analyze: '1' } })
}
</script>

<template>
  <div class="space-y-6">
    <PageHeader
      title="New ticket"
      description="Enter a customer's ticket to have SupportPilot read it. Fields marked * are required."
    />
    <!-- Every instance holds synthetic data only (docs/product/data-and-privacy.md), and the
         public demo shows submitted tickets to every visitor. -->
    <UAlert
      class="max-w-3xl"
      role="note"
      color="warning"
      variant="subtle"
      icon="i-lucide-shield-alert"
      title="Don't enter real personal data"
      description="This is a demo with made-up customers and bookings. Anyone using it can see the tickets you submit."
    />
    <TicketSubmissionForm
      :pending="pending"
      :error="error"
      @submit="onSubmit"
    />
  </div>
</template>
