<script setup lang="ts">
import type { InboxTicket, TicketStatus } from '~~/types/aliases'

/**
 * The inbox rows, in groups by status. Presentation only: the tickets arrive in working order
 * from the backend (docs/api/tickets-inbox.md). A new group starts wherever the status changes,
 * so the order on screen is exactly the order received. Spec: tests/components/inbox-list.test.ts.
 * Each row is one link to the ticket, so it's clickable anywhere and one keyboard stop.
 */
const props = defineProps<{ tickets: InboxTicket[] }>()

/** What the backend's order means within each group (the contract's sort rules). */
const ORDER_NOTES: Record<TicketStatus, string> = {
  new: 'Urgency unknown until analysed. Oldest first.',
  analysed: 'Most urgent first, then oldest first.',
}

const groups = computed(() => {
  const runs: { status: TicketStatus, tickets: InboxTicket[] }[] = []
  for (const ticket of props.tickets) {
    const last = runs.at(-1)
    if (last?.status === ticket.status) last.tickets.push(ticket)
    else runs.push({ status: ticket.status, tickets: [ticket] })
  }
  return runs
})
const baseId = useId()
</script>

<template>
  <div class="space-y-6">
    <section
      v-for="(group, index) in groups"
      :key="`${group.status}-${index}`"
      :aria-labelledby="`${baseId}-${index}`"
    >
      <header class="mb-2 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <h2
          :id="`${baseId}-${index}`"
          class="text-sm font-semibold text-highlighted"
        >
          {{ TICKET_STATUS_LABELS[group.status] }}
          <span class="font-normal text-muted tabular-nums">{{ group.tickets.length }}</span>
        </h2>
        <p class="text-xs text-muted">
          {{ ORDER_NOTES[group.status] }}
        </p>
      </header>

      <ul class="overflow-hidden rounded bg-default ring-1 ring-default">
        <li
          v-for="ticket in group.tickets"
          :key="ticket.ticket_id"
          class="border-t border-default first:border-t-0"
        >
          <NuxtLink
            :to="`/tickets/${ticket.ticket_id}`"
            class="group flex gap-4 px-5 py-3.5 hover:bg-muted focus-visible:bg-muted focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
          >
            <PrioritySign
              v-if="ticket.priority"
              :priority="ticket.priority"
              class="w-28 shrink-0 pt-0.5"
            />
            <!-- Not analysed: a quiet marker; the group heading carries the status. -->
            <UIcon
              v-else
              name="i-lucide-circle-dashed"
              class="mt-1 size-4 shrink-0 text-dimmed"
              aria-hidden="true"
            />

            <span class="min-w-0 flex-1">
              <span class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <span
                  class="font-bold"
                  :class="ticket.subject ? 'text-highlighted' : 'font-medium text-muted'"
                >
                  {{ ticket.subject || 'No subject' }}
                </span>
                <NuxtTime
                  class="shrink-0 text-sm text-muted tabular-nums"
                  :datetime="ticket.received_at"
                  locale="en-GB"
                  date-style="medium"
                  time-style="short"
                />
              </span>

              <!-- Customer text is rendered as text, never as HTML (docs/security.md, T10). -->
              <span class="mt-0.5 line-clamp-1 max-w-prose text-sm text-default">
                {{ ticket.preview }}
              </span>

              <span class="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm text-muted">
                <span class="break-all">{{ ticket.customer_email }}</span>
                <span>{{ CHANNEL_LABELS[ticket.channel] }}</span>
                <CategoryBadge
                  v-if="ticket.category"
                  :category="ticket.category"
                  :subcategory="ticket.subcategory"
                />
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
    </section>
  </div>
</template>
