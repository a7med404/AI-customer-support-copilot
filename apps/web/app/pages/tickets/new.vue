<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

useHead({ title: 'New ticket · SupportPilot' })

const { analyze, pending, error } = useTicketAnalysis()
const analyses = useAnalysisStore()

async function onSubmit(request: AnalyzeTicketRequest) {
  const response = await analyze(request)
  if (!response) return // the form shows the error and keeps its values
  analyses.save({ ticket: request, response })
  // Only the analysis ID goes in the URL, never ticket content or customer details.
  await navigateTo(`/analyses/${response.analysis_id}`)
}
</script>

<template>
  <div class="space-y-6">
    <PageHeader
      title="New ticket"
      description="Enter a customer ticket to analyse it. Fields marked * are required."
    />
    <TicketSubmissionForm
      :pending="pending"
      :error="error"
      @submit="onSubmit"
    />
  </div>
</template>
