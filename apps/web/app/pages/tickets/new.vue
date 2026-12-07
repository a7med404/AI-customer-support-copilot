<script setup lang="ts">
useHead({ title: 'New ticket · SupportPilot' })
</script>

<template>
  <div class="space-y-6">
    <PageHeader
      title="New ticket"
      description="Enter a customer ticket. Fields marked * are required."
    />
    <TicketSubmissionForm />
  </div>
</template>
