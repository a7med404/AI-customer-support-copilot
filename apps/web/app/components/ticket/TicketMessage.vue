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
      <dt class="text-slate-500">
        From
      </dt>
      <dd class="break-all text-slate-900">
        {{ props.ticket.customer_email }}
      </dd>
      <dt class="text-slate-500">
        Received
      </dt>
      <dd class="text-slate-900">
        {{ formatDateTime(props.ticket.received_at) }} · {{ CHANNEL_LABELS[props.ticket.channel] }}
      </dd>
      <template v-if="props.ticket.subject">
        <dt class="text-slate-500">
          Subject
        </dt>
        <dd class="font-medium text-slate-900">
          {{ props.ticket.subject }}
        </dd>
      </template>
    </dl>
    <!-- Customer text is rendered as text, never as HTML (docs/security.md, T10). -->
    <p class="mt-4 whitespace-pre-wrap border-t border-slate-100 pt-4 text-sm leading-relaxed text-slate-800">
      {{ props.ticket.body }}
    </p>
  </WorkspaceSection>
</template>
