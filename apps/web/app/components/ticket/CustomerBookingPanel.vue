<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

const props = defineProps<{ ticket: AnalyzeTicketRequest }>()
</script>

<template>
  <WorkspaceSection
    title="Customer & booking"
    icon="i-lucide-user-round"
  >
    <div class="space-y-6 text-sm">
      <div>
        <div class="flex items-start justify-between gap-3">
          <h3 class="font-bold text-highlighted">
            Provided by the customer
          </h3>
          <SourceBadge source="ticket" />
        </div>
        <dl class="mt-3 grid gap-y-1">
          <dt class="text-muted">
            Email
          </dt>
          <dd class="break-all text-default">
            {{ props.ticket.customer_email }}
          </dd>
          <dt class="mt-2 text-muted">
            Booking reference
          </dt>
          <dd class="tracking-wide text-default tabular-nums">
            {{ props.ticket.booking_reference || 'None given' }}
          </dd>
        </dl>
      </div>

      <!-- Verified facts come only from business lookups (Milestone 3). Never fill this from the ticket or the AI. -->
      <div class="border-t border-default pt-5">
        <h3 class="font-bold text-highlighted">
          Verified booking & payment
        </h3>
        <UnavailableState
          class="mt-1"
          message="Verified booking and payment information isn't available yet."
        />
      </div>
    </div>
  </WorkspaceSection>
</template>
