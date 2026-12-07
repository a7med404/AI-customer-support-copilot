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
        <NuxtLink
          to="/tickets/new"
          class="rounded-md bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          New ticket
        </NuxtLink>
      </template>
    </PageHeader>

    <!-- The inbox needs the ticket inbox endpoints (docs/api/README.md), which aren't built yet.
         Until then it shows an empty state; it never shows made-up tickets. -->
    <section
      aria-labelledby="inbox-empty-title"
      class="rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center"
    >
      <h2
        id="inbox-empty-title"
        class="text-base font-semibold text-slate-900"
      >
        No tickets to show
      </h2>
      <p class="mx-auto mt-2 max-w-md text-sm text-slate-600">
        The inbox isn't connected to ticket storage yet. Tickets will appear here once it is.
      </p>
    </section>
  </div>
</template>
