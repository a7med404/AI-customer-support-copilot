<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

/**
 * What the customer gave us, and nothing more. Verified booking and payment details have their
 * own panels, filled only from the business lookups of an analysis.
 */
const props = defineProps<{ ticket: AnalyzeTicketRequest }>()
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
      <div>
        <dt class="text-muted">
          Booking reference
        </dt>
        <dd
          class="mt-0.5 tracking-wide tabular-nums"
          :class="props.ticket.booking_reference ? 'text-highlighted' : 'text-muted'"
        >
          {{ props.ticket.booking_reference || 'None given' }}
        </dd>
      </div>
    </dl>
  </WorkspaceSection>
</template>
