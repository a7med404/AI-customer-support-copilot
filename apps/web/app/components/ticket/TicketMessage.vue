<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'

const props = defineProps<{ ticket: AnalyzeTicketRequest }>()
</script>

<template>
  <WorkspaceSection
    title="Customer message"
    icon="i-lucide-message-square-text"
    source="ticket"
  >
    <!-- Customer text is rendered as text, never as HTML (docs/security.md, T10). -->
    <p
      v-if="props.ticket.subject"
      class="text-lg font-bold text-highlighted"
    >
      {{ props.ticket.subject }}
    </p>
    <p
      class="max-w-prose text-base leading-relaxed whitespace-pre-wrap text-default"
      :class="{ 'mt-2': props.ticket.subject }"
    >
      {{ props.ticket.body }}
    </p>

    <dl class="mt-5 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[8rem_1fr]">
      <dt class="text-muted">
        From
      </dt>
      <dd class="break-all text-default">
        {{ props.ticket.customer_email }}
      </dd>
      <dt class="text-muted">
        Received
      </dt>
      <dd class="text-default">
        {{ formatDateTime(props.ticket.received_at) }}
      </dd>
      <dt class="text-muted">
        Channel
      </dt>
      <dd class="text-default">
        {{ CHANNEL_LABELS[props.ticket.channel] }}
      </dd>
    </dl>
  </WorkspaceSection>
</template>
