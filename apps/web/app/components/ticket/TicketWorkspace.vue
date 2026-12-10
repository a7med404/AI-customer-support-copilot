<script setup lang="ts">
import type { AnalyzeTicketRequest, AnalyzeTicketResponse } from '~~/types/aliases'

/**
 * The ticket workspace. Warnings first, then the recommended next step (the backend's decision,
 * full width), then three blocks in reading order:
 * 1. the customer's message;
 * 2. what is known: what the customer gave us, and the booking and payment as the business
 *    services returned them;
 * 3. what is read: the AI's reading, the customer's claims against the records, and the
 *    policies that apply.
 * On small screens they stack in that order, so the facts come before the longer reading.
 * On wide screens (lg) the grid places 1 and 3 together on the left and 2 on the right.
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
    <!-- The recommendation, right after the warnings; the facts it rests on follow below. -->
    <div
      v-if="props.analysis"
      :class="sheet"
    >
      <DecisionPanel
        :decision="props.analysis.decision"
        :rules-version="props.analysis.meta.rules_version"
      />
    </div>
    <div
      v-else-if="pending"
      :class="sheet"
    >
      <WorkspaceSection
        title="Recommended next step"
        icon="i-lucide-loader"
      >
        <div
          class="space-y-2"
          aria-hidden="true"
        >
          <USkeleton class="h-5 w-2/5" />
          <USkeleton class="h-4 w-3/4" />
        </div>
      </WorkspaceSection>
    </div>
    <div class="grid items-start gap-6 lg:grid-cols-3 lg:grid-rows-[auto_1fr] lg:gap-y-0">
      <!-- 1. The message: joined to the AI's reading below it on wide screens. -->
      <div :class="[sheet, 'lg:col-span-2 lg:col-start-1 lg:row-start-1 lg:rounded-b-none']">
        <TicketMessage :ticket="props.ticket" />
      </div>

      <!-- 2. What is known. -->
      <div :class="[sheet, 'lg:col-start-3 lg:row-span-2 lg:row-start-1']">
        <CustomerPanel
          :ticket="props.ticket"
          :looked-up="props.analysis?.verified_facts?.booking_reference_used"
        />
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
          Booking, payment, claims, policies and the recommended next step appear after analysis.
        </p>
      </div>

      <!-- 3. What is read. -->
      <div :class="[sheet, 'lg:col-span-2 lg:col-start-1 lg:row-start-2 lg:rounded-t-none']">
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
    </div>
  </div>
</template>
