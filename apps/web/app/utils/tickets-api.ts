/**
 * Calls to the ticket inbox endpoints (docs/api/tickets-inbox.md) through the workspace's
 * server proxy. Thin on purpose: no presentation logic, no business rules.
 */
import type {
  AnalyzeTicketRequest,
  AnalyzeTicketResponse,
  InboxResponse,
  TicketResponse,
} from '~~/types/aliases'

const path = (ticketId: string) => `/api/v1/tickets/${encodeURIComponent(ticketId)}`

export const ticketsApi = {
  list: () => $fetch<InboxResponse>('/api/v1/tickets'),
  get: (ticketId: string) => $fetch<TicketResponse>(path(ticketId)),
  create: (request: AnalyzeTicketRequest) =>
    $fetch<TicketResponse>('/api/v1/tickets', { method: 'POST', body: request }),
  analyse: (ticketId: string) =>
    $fetch<AnalyzeTicketResponse>(`${path(ticketId)}/analysis`, { method: 'POST' }),
}
