<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

/**
 * What the customer gave us, and nothing more. Verified booking and payment details come only
 * from business lookups (Milestone 3) and suggested replies from Milestone 4; until then this
 * panel says so in one line instead of showing empty sections.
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
    <!-- Verified facts are never filled from the ticket or the AI. -->
    <p class="mt-4 flex gap-2 border-t border-default pt-3 text-xs text-muted">
      <UIcon
        name="i-lucide-lock"
        class="mt-px size-3.5 shrink-0"
        aria-hidden="true"
      />
      Not connected yet: verified booking and payment details, and suggested replies.
    </p>
  </WorkspaceSection>
</template>
