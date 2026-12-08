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
    <!-- Customer text is rendered as text, never as HTML (docs/security.md, T10). The subject
         is the page's title and the time and channel are in the page header, so they
         aren't repeated here. -->
    <p class="max-w-prose text-base leading-relaxed whitespace-pre-wrap text-default">
      {{ props.ticket.body }}
    </p>

  </WorkspaceSection>
</template>
