<script setup lang="ts">
useHead({ title: 'New ticket · SupportPilot' })
</script>

<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-semibold tracking-tight">
        New ticket
      </h1>
      <p class="mt-1 text-sm text-slate-600">
        Enter a customer ticket. Fields marked * are required.
      </p>
    </div>
    <TicketSubmissionForm />
  </div>
</template>
