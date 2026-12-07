<script setup lang="ts">
useHead({ title: 'Inbox · SupportPilot' })
</script>

<template>
  <div class="space-y-6">
    <PageHeader
      title="Inbox"
      description="Tickets waiting for an agent, most urgent first."
    >
      <template #actions>
        <UButton
          to="/tickets/new"
          icon="i-lucide-square-pen"
          label="New ticket"
        />
      </template>
    </PageHeader>

    <!-- The inbox needs the ticket inbox endpoints (docs/api/README.md), which aren't built yet.
         Until then it shows an empty state; it never shows made-up tickets. -->
    <section
      aria-labelledby="inbox-empty-title"
      class="rounded-lg border border-dashed border-accented bg-default px-6 py-12 text-center"
    >
      <h2
        id="inbox-empty-title"
        class="text-base font-semibold text-highlighted"
      >
        No tickets to show
      </h2>
      <p class="mx-auto mt-2 max-w-md text-sm text-muted">
        The inbox isn't connected to ticket storage yet. To analyse a ticket now, enter it under
        New ticket.
      </p>
    </section>
  </div>
</template>
