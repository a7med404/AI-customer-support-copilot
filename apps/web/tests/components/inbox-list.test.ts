/**
 * Spec for the inbox list (docs/api/tickets-inbox.md#workspace-use). The rows come from
 * `GET /api/v1/tickets` in working order; the component shows them, it never sorts or
 * computes anything.
 */
import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import InboxList from '~/components/inbox/InboxList.vue'
import type { InboxTicket } from '~~/types/aliases'

const analysed: InboxTicket = {
  ticket_id: '3f0c9a52-6a8e-4c1e-9d0b-2b7f1e4a9c11',
  external_id: 'T-10293',
  channel: 'email',
  subject: 'Shuttle not here!!',
  preview: 'Hi, I\'m at the P3 car park at Amsterdam airport and the shuttle hasn\'t come for 40 minutes.',
  customer_email: 'sam.devries@example.com',
  received_at: '2026-12-07T07:42:00+01:00',
  status: 'analysed',
  category: 'arrival_access',
  subcategory: 'shuttle_not_arrived',
  priority: { level: 'urgent', source: 'llm' },
}

const fresh: InboxTicket = {
  ticket_id: '9b1d4e77-0c2a-4f8e-8a51-6d3c2e1f0a99',
  external_id: null,
  channel: 'chat',
  subject: null,
  preview: 'My daughter left her teddy bear on the shuttle this morning.',
  customer_email: 'kim.mulder@example.com',
  received_at: '2026-12-07T10:02:00+01:00',
  status: 'new',
  category: null,
  subcategory: null,
  priority: null,
}

async function mountList(tickets: InboxTicket[]) {
  return mountSuspended(InboxList, { props: { tickets } })
}

function rowLinks(wrapper: Awaited<ReturnType<typeof mountList>>) {
  return wrapper.findAll('a[href^="/tickets/"]')
}

describe('InboxList', () => {
  it('shows one link per ticket, to its ticket view, in the order given', async () => {
    // Deliberately "wrong" order: the component must not re-sort.
    const wrapper = await mountList([analysed, fresh])

    expect(rowLinks(wrapper).map(link => link.attributes('href'))).toEqual([
      `/tickets/${analysed.ticket_id}`,
      `/tickets/${fresh.ticket_id}`,
    ])
  })

  it('shows who wrote, when, the subject and the preview', async () => {
    const text = (await mountList([analysed])).text()

    expect(text).toContain('Shuttle not here!!')
    expect(text).toContain(analysed.preview)
    expect(text).toContain('sam.devries@example.com')
    // Formatted in the browser's time zone (Europe/Amsterdam in tests).
    expect(text).toContain('7 Dec 2026, 07:42')
  })

  it('groups the tickets by status where the status changes, keeping the order given', async () => {
    const second = { ...fresh, ticket_id: 't-new-2' }
    const wrapper = await mountList([fresh, second, analysed])
    const groups = wrapper.findAll('section')

    expect(groups.map(g => g.find('h2').text())).toEqual([
      `${TICKET_STATUS_LABELS.new} 2`,
      `${TICKET_STATUS_LABELS.analysed} 1`,
    ])
    expect(groups[0]!.findAll('a').map(a => a.attributes('href'))).toEqual([
      `/tickets/${fresh.ticket_id}`,
      '/tickets/t-new-2',
    ])
    expect(groups[0]!.text()).toContain('Urgency unknown until analysed')
  })

  it('shows the channel the ticket came in on', async () => {
    expect((await mountList([fresh])).text()).toContain(CHANNEL_LABELS[fresh.channel])
  })

  it('says when a ticket has no subject', async () => {
    expect((await mountList([fresh])).text()).toContain('No subject')
  })

  it('shows an analysed ticket\'s priority with where it came from, and its category', async () => {
    const text = (await mountList([analysed])).text()

    expect(text).toContain(TICKET_STATUS_LABELS.analysed)
    expect(text).toContain(PRIORITY_LABELS.urgent)
    expect(text).toContain(PRIORITY_SOURCE_LABELS.llm) // "AI-suggested": never shown as final
    expect(text).toContain(CATEGORY_LABELS.arrival_access)
    expect(text).toContain(SUBCATEGORY_LABELS.shuttle_not_arrived)
  })

  it('shows a new ticket as not analysed, with no priority or category', async () => {
    const text = (await mountList([fresh])).text()

    expect(text).toContain(TICKET_STATUS_LABELS.new)
    for (const level of Object.values(PRIORITY_LABELS)) {
      expect(text).not.toContain(level)
    }
    expect(text).not.toContain(PRIORITY_SOURCE_LABELS.llm)
  })

  it('renders customer text as text, not HTML', async () => {
    const wrapper = await mountList([
      { ...fresh, subject: '<b>Hi</b>', preview: '<img src=x onerror=alert(1)>' },
    ])

    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('b').exists()).toBe(false)
    expect(wrapper.text()).toContain('<img src=x onerror=alert(1)>')
  })
})
