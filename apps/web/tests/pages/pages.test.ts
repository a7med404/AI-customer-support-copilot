import { beforeEach, describe, expect, it } from 'vitest'
import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import type { H3Event } from 'h3'
import InboxPage from '~/pages/index.vue'
import NewTicketPage from '~/pages/tickets/new.vue'
import InboxList from '~/components/inbox/InboxList.vue'

function inboxResponds(status: number, body: unknown) {
  registerEndpoint('/api/v1/tickets', {
    method: 'GET',
    handler: (event: H3Event) => {
      event.node.res.statusCode = status
      return body
    },
  })
}

// Fetched data is shared by key within one Nuxt app; each test starts from a clean slate.
beforeEach(() => {
  clearNuxtData()
})

const ROW = {
  ticket_id: 't-1',
  external_id: null,
  channel: 'chat',
  subject: null,
  preview: 'Hello',
  customer_email: 'a@example.com',
  received_at: '2026-12-07T08:00:00Z',
  status: 'new',
  category: null,
  subcategory: null,
  priority: null,
}

describe('Inbox page', () => {
  it('passes the backend\'s tickets, in its order, to the list', async () => {
    const rows = [ROW, { ...ROW, ticket_id: 't-2' }]
    inboxResponds(200, { tickets: rows })

    const wrapper = await mountSuspended(InboxPage)

    expect(wrapper.find('h1').text()).toBe('Inbox')
    expect(wrapper.findComponent(InboxList).props('tickets')).toEqual(rows)
  })

  it('shows an empty state and never made-up tickets', async () => {
    inboxResponds(200, { tickets: [] })

    const wrapper = await mountSuspended(InboxPage)

    expect(wrapper.text()).toContain('No tickets yet')
    expect(wrapper.findComponent(InboxList).exists()).toBe(false)
    expect(wrapper.find('a[href="/tickets/new"]').text()).toBe('New ticket')
  })

  it('shows an error with a retry when the inbox can\'t be loaded', async () => {
    inboxResponds(502, { error: { code: 'backend_unreachable', message: 'x', request_id: 'r' } })

    const wrapper = await mountSuspended(InboxPage)

    expect(wrapper.find('[role="alert"]').text()).toContain('Can\'t reach SupportPilot')
    expect(wrapper.find('[role="alert"]').text()).toContain('Try again')
  })
})

describe('New ticket page', () => {
  it('keeps the submission form', async () => {
    const wrapper = await mountSuspended(NewTicketPage)
    expect(wrapper.find('h1').text()).toBe('New ticket')
    expect(wrapper.find('form').exists()).toBe(true)
  })

  it('warns against real personal data before the form', async () => {
    const wrapper = await mountSuspended(NewTicketPage)
    const notice = wrapper.find('[role="note"]')
    expect(notice.text()).toContain('Don\'t enter real personal data')
    expect(notice.text()).toContain('Anyone using it can see the tickets you submit')
  })
})
