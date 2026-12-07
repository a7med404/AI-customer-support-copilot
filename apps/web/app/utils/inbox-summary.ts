import type { InboxPriority, InboxTicket } from '~~/types/aliases'

/** How the summary names the basis of an urgent count, in the middle of a sentence. */
const BASIS: Record<InboxPriority['source'], string> = {
  llm: 'AI-suggested',
  rules: 'final',
}

/**
 * The inbox's one-line summary. Counts only what is known: a ticket that isn't analysed has no
 * priority yet, so it is never counted as "not urgent". The urgent count names its basis (how
 * many tickets were analysed) and where the priority came from (AI-suggested or final).
 * Counting for display is presentation; the priorities themselves come from the backend.
 */
export function inboxSummary(tickets: InboxTicket[]): string {
  if (!tickets.length) return 'No tickets waiting.'

  const analysed = tickets.filter(t => t.priority)
  const notAnalysed = tickets.length - analysed.length
  const urgent = analysed.filter(t => t.priority?.level === 'urgent').length
  const sources = new Set(analysed.map(t => t.priority!.source))
  const basis = sources.size === 1 ? BASIS[[...sources][0]!] : 'AI-suggested or final'

  const parts = [`${plural(tickets.length, 'ticket')}.`]
  if (analysed.length) {
    parts.push(`${analysed.length} analysed, ${urgent} of them urgent (${basis}).`)
  }
  if (notAnalysed) {
    parts.push(analysed.length
      ? `${notAnalysed} not analysed yet, urgency unknown.`
      : 'None analysed yet, so urgency is unknown.')
  }
  return parts.join(' ')
}

function plural(count: number, noun: string): string {
  return `${count} ${count === 1 ? noun : `${noun}s`}`
}
