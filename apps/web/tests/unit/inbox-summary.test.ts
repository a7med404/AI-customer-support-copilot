import { describe, expect, it } from 'vitest'
import type { InboxTicket, Priority } from '~~/types/aliases'

function ticket(level: Priority | null, source: 'llm' | 'rules' = 'llm'): InboxTicket {
  return {
    ticket_id: crypto.randomUUID(),
    external_id: null,
    channel: 'chat',
    subject: null,
    preview: 'p',
    customer_email: 'a@example.com',
    received_at: '2026-12-07T08:00:00Z',
    status: level ? 'analysed' : 'new',
    category: null,
    subcategory: null,
    priority: level ? { level, source } : null,
  }
}

describe('inboxSummary', () => {
  it('counts urgent tickets against the analysed ones, and names the basis', () => {
    const tickets = [ticket('urgent'), ticket('urgent'), ticket('low'), ticket(null), ticket(null)]

    expect(inboxSummary(tickets)).toBe(
      '5 tickets. 3 analysed, 2 of them urgent (AI-suggested). 2 not analysed yet, urgency unknown.',
    )
  })

  it('never counts unanalysed tickets as not urgent', () => {
    expect(inboxSummary([ticket(null), ticket(null)]))
      .toBe('2 tickets. None analysed yet, so urgency is unknown.')
  })

  it('says zero urgent only when every ticket is known', () => {
    expect(inboxSummary([ticket('low'), ticket('normal')]))
      .toBe('2 tickets. 2 analysed, 0 of them urgent (AI-suggested).')
  })

  it('names a mixed basis once final priorities exist', () => {
    expect(inboxSummary([ticket('urgent'), ticket('high', 'rules')]))
      .toContain('1 of them urgent (AI-suggested or final)')
  })

  it('handles one ticket and an empty inbox', () => {
    expect(inboxSummary([ticket(null)])).toBe('1 ticket. None analysed yet, so urgency is unknown.')
    expect(inboxSummary([])).toBe('No tickets waiting.')
  })
})
