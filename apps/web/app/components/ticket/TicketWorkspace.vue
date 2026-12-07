<script setup lang="ts">
import type {
  AnalysisMeta,
  AnalysisWarning,
  AnalyzeTicketRequest,
  InterpretationSection,
} from '~~/types/aliases'

/**
 * The ticket workspace: the customer's message and AI analysis on the left; customer and
 * booking information and the suggested response on the right. Presentation only: all data
 * comes from the API through props.
 */
const props = defineProps<{
  ticket: AnalyzeTicketRequest
  interpretation?: InterpretationSection | null
  warnings?: AnalysisWarning[]
  meta?: AnalysisMeta | null
}>()
</script>

<template>
  <div class="grid gap-6 lg:grid-cols-3">
    <div class="space-y-6 lg:col-span-2">
      <TicketMessage :ticket="props.ticket" />
      <AnalysisPanel
        :interpretation="props.interpretation"
        :warnings="props.warnings"
        :meta="props.meta"
      />
    </div>
    <div class="space-y-6">
      <CustomerBookingPanel :ticket="props.ticket" />
      <SuggestedResponsePanel />
    </div>
  </div>
</template>
