<script setup lang="ts">
import type { InboxTicket } from '~~/types/aliases'

/**
 * The inbox rows. Presentation only: the tickets arrive in working order from the backend and
 * are shown in that order (docs/api/tickets-inbox.md). Spec: tests/components/inbox-list.test.ts.
 * Each row is one link to the ticket, so it's clickable anywhere and one keyboard stop.
 */
const props = defineProps<{ tickets: InboxTicket[] }>()
</script>

<template>
  <ul class="overflow-hidden rounded bg-default ring-1 ring-default">
    <li
      v-for="ticket in props.tickets"
      :key="ticket.ticket_id"
      class="border-t border-default first:border-t-0"
    >
      <NuxtLink
        :to="`/tickets/${ticket.ticket_id}`"
        class="group flex gap-4 px-5 py-4 hover:bg-muted focus-visible:bg-muted focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
      >
        <PrioritySign
          :priority="ticket.priority"
          class="w-28 shrink-0 pt-0.5"
        />

        <span class="min-w-0 flex-1">
          <span class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <span
              class="font-bold"
              :class="ticket.subject ? 'text-highlighted' : 'font-medium text-muted'"
            >
              {{ ticket.subject || 'No subject' }}
            </span>
            <time
              class="shrink-0 text-sm text-muted tabular-nums"
              :datetime="ticket.received_at"
            >
              {{ formatDateTime(ticket.received_at) }}
            </time>
          </span>

          <!-- Customer text is rendered as text, never as HTML (docs/security.md, T10). -->
          <span class="mt-1 line-clamp-2 block max-w-prose text-sm text-default">
            {{ ticket.preview }}
          </span>

          <span class="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
            <span class="break-all">{{ ticket.customer_email }}</span>
            <span v-if="ticket.category && ticket.subcategory">
              {{ CATEGORY_LABELS[ticket.category] }}
              <span aria-hidden="true">›</span>
              <span class="sr-only">, </span>
              {{ SUBCATEGORY_LABELS[ticket.subcategory] }}
            </span>
            <span v-if="ticket.status === 'analysed'">{{ TICKET_STATUS_LABELS.analysed }}</span>
          </span>
        </span>

        <UIcon
          name="i-lucide-chevron-right"
          class="mt-1 size-5 shrink-0 self-start text-dimmed group-hover:text-highlighted"
          aria-hidden="true"
        />
      </NuxtLink>
    </li>
  </ul>
</template>
