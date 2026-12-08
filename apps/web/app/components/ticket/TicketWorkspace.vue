<script setup lang="ts">
import type { AnalyzeTicketRequest, AnalyzeTicketResponse } from '~~/types/aliases'

/**
 * The ticket workspace. Warnings first, then two sheets:
 * - left, what is read: the customer's message, the AI's reading of it, the customer's
 *   claims against the records, and the policies that apply;
 * - right, what is known: what the customer gave us, and the booking and payment as the
 *   business services returned them.
 * Sign plates divide the sections. Presentation only: all data comes from the API.
 */
const props = defineProps<{
  ticket: AnalyzeTicketRequest
  /** The latest analysis, or null before the ticket is analysed. */
  analysis?: AnalyzeTicketResponse | null
  /** An analysis is running: investigation sections show placeholders. */
  analyzing?: boolean
}>()

const sheet = 'overflow-hidden rounded bg-default ring-1 ring-default'
const pending = computed(() => !props.analysis && props.analyzing)
</script>

<template>
  <div class="space-y-6">
    <AnalysisWarnings
      v-if="props.analysis"
      :warnings="props.analysis.warnings"
    />
    <div class="grid items-start gap-6 lg:grid-cols-3">
      <div :class="[sheet, 'lg:col-span-2']">
        <TicketMessage :ticket="props.ticket" />
        <AnalysisPanel
          :interpretation="props.analysis?.interpretation"
          :meta="props.analysis?.meta"
        >
          <template
            v-if="$slots['analysis-empty']"
            #empty
          >
            <slot name="analysis-empty" />
          </template>
        </AnalysisPanel>
        <template v-if="props.analysis">
          <ClaimChecksPanel :claims="props.analysis.claim_checks" />
          <PoliciesPanel :policies="props.analysis.policies" />
        </template>
        <template v-else-if="pending">
          <WorkspaceSection
            v-for="title in ['Claims vs records', 'Policies']"
            :key="title"
            :title="title"
            icon="i-lucide-loader"
          >
            <div
              class="space-y-2"
              aria-hidden="true"
            >
              <USkeleton class="h-4 w-3/4" />
              <USkeleton class="h-4 w-1/2" />
            </div>
          </WorkspaceSection>
        </template>
      </div>
      <div :class="sheet">
        <CustomerPanel :ticket="props.ticket" />
        <template v-if="props.analysis">
          <BookingFactPanel :facts="props.analysis.verified_facts" />
          <PaymentFactPanel :facts="props.analysis.verified_facts" />
        </template>
        <template v-else-if="pending">
          <WorkspaceSection
            v-for="title in ['Booking', 'Payment and refunds']"
            :key="title"
            :title="title"
            icon="i-lucide-loader"
          >
            <div
              class="space-y-2"
              aria-hidden="true"
            >
              <USkeleton class="h-4 w-2/3" />
              <USkeleton class="h-4 w-1/2" />
              <USkeleton class="h-4 w-3/5" />
            </div>
          </WorkspaceSection>
        </template>
        <!-- Before analysis there's nothing verified to show, so no empty verified plates. -->
        <p
          v-else
          class="flex gap-2 border-t border-default px-5 py-4 text-xs text-muted"
        >
          <UIcon
            name="i-lucide-info"
            class="mt-px size-3.5 shrink-0"
            aria-hidden="true"
          />
          Booking, payment, claims and policies appear after analysis.
        </p>
      </div>
    </div>
  </div>
</template>
