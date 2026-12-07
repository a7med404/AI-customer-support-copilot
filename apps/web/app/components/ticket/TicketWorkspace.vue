<script setup lang="ts">
import type {
  AnalysisMeta,
  AnalysisWarning,
  AnalyzeTicketRequest,
  InterpretationSection,
} from '~~/types/aliases'

/**
 * The ticket workspace: what the customer wrote and how the AI reads it, as one sheet on the
 * left; customer and booking information and the suggested response on the right. Sign plates
 * divide the sections. Presentation only: all data comes from the API through props.
 */
const props = defineProps<{
  ticket: AnalyzeTicketRequest
  interpretation?: InterpretationSection | null
  warnings?: AnalysisWarning[]
  meta?: AnalysisMeta | null
}>()

const sheet = 'overflow-hidden rounded bg-default ring-1 ring-default'
</script>

<template>
  <div class="grid items-start gap-6 lg:grid-cols-3">
    <div :class="[sheet, 'lg:col-span-2']">
      <TicketMessage :ticket="props.ticket" />
      <AnalysisPanel
        :interpretation="props.interpretation"
        :warnings="props.warnings"
        :meta="props.meta"
      >
        <template
          v-if="$slots['analysis-empty']"
          #empty
        >
          <slot name="analysis-empty" />
        </template>
      </AnalysisPanel>
    </div>
    <div :class="sheet">
      <CustomerBookingPanel :ticket="props.ticket" />
      <SuggestedResponsePanel />
    </div>
  </div>
</template>
