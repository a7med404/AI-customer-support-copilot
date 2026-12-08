<script setup lang="ts">
import type { AnalyzeTicketRequest, BookingReferenceUsed } from '~~/types/aliases'

/**
 * What the customer gave us, and nothing more. Verified booking and payment details have their
 * own panels, filled only from the business lookups of an analysis.
 *
 * The booking reference is shown once: here, until an analysis looks it up; after that, in the
 * Booking panel ("Looked up with …, entered with the ticket"), so the same value doesn't appear
 * twice with two meanings.
 */
const props = defineProps<{
  ticket: AnalyzeTicketRequest
  /** The reference the investigation looked up, if any. */
  lookedUp?: BookingReferenceUsed | null
}>()

const shownInBookingPanel = computed(() =>
  Boolean(props.ticket.booking_reference)
  && props.lookedUp?.origin === 'request_field'
  && props.lookedUp.value === props.ticket.booking_reference,
)
</script>

<template>
  <WorkspaceSection
    title="Customer"
    icon="i-lucide-user-round"
    source="ticket"
  >
    <dl class="space-y-3 text-sm">
      <div>
        <dt class="text-muted">
          Email
        </dt>
        <dd class="mt-0.5 break-all text-highlighted">
          {{ props.ticket.customer_email }}
        </dd>
      </div>
      <div v-if="!shownInBookingPanel">
        <dt class="text-muted">
          Booking reference
        </dt>
        <dd
          class="mt-0.5 tabular-nums"
          :class="props.ticket.booking_reference ? 'text-highlighted' : 'text-muted'"
        >
          {{ props.ticket.booking_reference || 'None given' }}
        </dd>
      </div>
    </dl>
  </WorkspaceSection>
</template>
