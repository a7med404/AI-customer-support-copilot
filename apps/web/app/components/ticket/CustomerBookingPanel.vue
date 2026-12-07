<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

const props = defineProps<{ ticket: AnalyzeTicketRequest }>()
</script>

<template>
  <WorkspaceSection title="Customer & booking">
    <div class="space-y-5 text-sm">
      <div>
        <div class="flex items-center justify-between gap-2">
          <h3 class="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Provided by the customer
          </h3>
          <SourceBadge source="ticket" />
        </div>
        <dl class="mt-2 grid gap-x-6 gap-y-1.5 sm:grid-cols-[auto_1fr]">
          <dt class="text-slate-500">
            Email
          </dt>
          <dd class="break-all text-slate-900">
            {{ props.ticket.customer_email }}
          </dd>
          <dt class="text-slate-500">
            Booking reference
          </dt>
          <dd class="font-mono text-slate-900">
            {{ props.ticket.booking_reference || '—' }}
          </dd>
        </dl>
      </div>

      <!-- Verified facts come only from business lookups (Milestone 3). Never fill this from the ticket or the AI. -->
      <div class="border-t border-slate-100 pt-4">
        <h3 class="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Verified booking & payment
        </h3>
        <UnavailableState
          class="mt-2"
          message="Verified booking and payment information isn't available yet."
        />
      </div>
    </div>
  </WorkspaceSection>
</template>
