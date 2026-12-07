<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

const props = defineProps<{ ticket: AnalyzeTicketRequest }>()
</script>

<template>
  <WorkspaceSection
    title="Customer message"
    source="ticket"
  >
    <dl class="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
      <dt class="text-muted">
        From
      </dt>
      <dd class="break-all text-highlighted">
        {{ props.ticket.customer_email }}
      </dd>
      <dt class="text-muted">
        Received
      </dt>
      <dd class="text-highlighted">
        {{ formatDateTime(props.ticket.received_at) }} · {{ CHANNEL_LABELS[props.ticket.channel] }}
      </dd>
      <template v-if="props.ticket.subject">
        <dt class="text-muted">
          Subject
        </dt>
        <dd class="font-medium text-highlighted">
          {{ props.ticket.subject }}
        </dd>
      </template>
    </dl>
    <!-- Customer text is rendered as text, never as HTML (docs/security.md, T10). -->
    <p class="mt-4 whitespace-pre-wrap border-t border-muted pt-4 text-sm leading-relaxed text-default">
      {{ props.ticket.body }}
    </p>
  </WorkspaceSection>
</template>
