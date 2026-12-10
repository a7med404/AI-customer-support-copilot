/**
 * New ticket → ticket view, against the inbox contract (docs/api/tickets-inbox.md), with the
 * backend mocked by registered endpoints.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mockNuxtImport, mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import type { H3Event } from 'h3'
import NewTicketPage from '~/pages/tickets/new.vue'
import TicketPage from '~/pages/tickets/[id].vue'
import replay from '../fixtures/replay-responses.json'
import { describedBy } from '../helpers/a11y'

const { navigateToMock } = vi.hoisted(() => ({ navigateToMock: vi.fn() }))
mockNuxtImport('navigateTo', () => navigateToMock)

const BACKEND_DETAIL = 'INTERNAL-BACKEND-DETAIL'
const ID = '3f0c9a52-6a8e-4c1e-9d0b-2b7f1e4a9c11'

const stored = (analysed: boolean) => ({
  ticket_id: ID,
  external_id: replay.shuttle.request.external_id ?? null,
  channel: replay.shuttle.request.channel,
  subject: replay.shuttle.request.subject,
  body: replay.shuttle.request.body,
  customer_email: replay.shuttle.request.customer_email,
  received_at: replay.shuttle.request.received_at,
  booking_reference: replay.shuttle.request.booking_reference ?? null,
  created_at: '2026-12-07T08:00:00Z',
  status: analysed ? 'analysed' : 'new',
  latest_analysis: analysed ? replay.shuttle.response : null,
})

function endpoint(path: string, method: 'GET' | 'POST', respond: () => [number, unknown]) {
  registerEndpoint(path, {
    method,
    handler: (event: H3Event) => {
      const [status, body] = respond()
      event.node.res.statusCode = status
      return body
    },
  })
}

function errorBody(code: string, fields?: { field: string, message: string }[]) {
  return { error: { code, message: BACKEND_DETAIL, request_id: 'r-1', ...(fields && { fields }) } }
}

async function fillAndSubmit(wrapper: Awaited<ReturnType<typeof mountSuspended>>) {
  const ticket = replay.shuttle.request
  await wrapper.find('#customer_email').setValue(ticket.customer_email)
  await wrapper.find('#subject').setValue(ticket.subject)
  await wrapper.find('#body').setValue(ticket.body)
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  navigateToMock.mockReset()
  // Fetched data is shared by key within one Nuxt app; each test starts from a clean slate.
  clearNuxtData()
})

describe('New ticket page', () => {
  it('stores the ticket and opens its ticket view by ID only, asking it to analyse', async () => {
    endpoint('/api/v1/tickets', 'POST', () => [201, stored(false)])
    const wrapper = await mountSuspended(NewTicketPage)

    await fillAndSubmit(wrapper)

    expect(navigateToMock).toHaveBeenCalledWith({ path: `/tickets/${ID}`, query: { analyze: '1' } })
    const url = JSON.stringify(navigateToMock.mock.calls[0]![0])
    expect(url).not.toContain('@') // no email, no ticket text in the URL
    expect(url).not.toContain('shuttle')
  })

  it('shows validation errors next to the fields and keeps the input', async () => {
    endpoint('/api/v1/tickets', 'POST', () => [422, errorBody('validation_error', [
      { field: 'customer_email', message: 'value is not a valid email address' },
    ])])
    const wrapper = await mountSuspended(NewTicketPage)

    await fillAndSubmit(wrapper)

    expect(navigateToMock).not.toHaveBeenCalled()
    expect(describedBy(wrapper, '#customer_email')).toContain('value is not a valid email address')
    expect((wrapper.find('#body').element as HTMLTextAreaElement).value)
      .toBe(replay.shuttle.request.body)
  })

  it.each([
    ['ticket_store_full', 409, 'The inbox is full'],
    ['backend_unreachable', 502, 'Can\'t reach SupportPilot'],
    ['internal_error', 500, 'Something went wrong'],
  ])('shows the %s state and stays on the page', async (code, status, title) => {
    endpoint('/api/v1/tickets', 'POST', () => [status, errorBody(code)])
    const wrapper = await mountSuspended(NewTicketPage)

    await fillAndSubmit(wrapper)

    expect(navigateToMock).not.toHaveBeenCalled()
    expect(wrapper.find('[role="alert"]').text()).toContain(title)
    expect(wrapper.find('[role="alert"]').text()).not.toContain(BACKEND_DETAIL)
  })
})

describe('Ticket view', () => {
  it('shows a stored ticket with its latest analysis', async () => {
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(true)])

    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })
    const text = wrapper.text()

    expect(wrapper.find('h1').text()).toBe(replay.shuttle.request.subject)
    expect(wrapper.find('header').text()).toContain('Email') // channel, in the page header
    expect(wrapper.find('header time').exists()).toBe(true) // received time
    expect(text).toContain(replay.shuttle.request.body)
    expect(text).toContain(replay.shuttle.response.interpretation.summary)
    expect(text).toContain('AI-generated')
    expect(text).not.toContain('Analyse ticket') // already analysed
  })

  it('analyses a new ticket on request and shows the result', async () => {
    let analysed = false
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(analysed)])
    endpoint(`/api/v1/tickets/${ID}/analysis`, 'POST', () => {
      analysed = true
      return [200, replay.shuttle.response]
    })
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })
    expect(wrapper.text()).toContain('No analysis yet.')

    const button = wrapper.findAll('button').find(b => b.text() === 'Analyse ticket')!
    await button.trigger('click')
    await flushPromises()

    await vi.waitFor(() =>
      expect(wrapper.text()).toContain(replay.shuttle.response.interpretation.summary))
  })

  it('analyses straight away when opened from the new-ticket page', async () => {
    const analyze = vi.fn(() => [200, replay.shuttle.response] as [number, unknown])
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(analyze.mock.calls.length > 0)])
    endpoint(`/api/v1/tickets/${ID}/analysis`, 'POST', analyze)

    await mountSuspended(TicketPage, { route: `/tickets/${ID}?analyze=1` })
    await flushPromises()

    await vi.waitFor(() => expect(analyze).toHaveBeenCalledTimes(1))
  })

  it.each([
    ['llm_unavailable', 503, 'Analysis is unavailable', true],
    ['no_replay_recording', 422, 'No recorded analysis for this ticket', false],
  ])('keeps the ticket and shows %s, with retry only when it may help', async (code, status, title, retry) => {
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(false)])
    endpoint(`/api/v1/tickets/${ID}/analysis`, 'POST', () => [status, errorBody(code)])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })

    await wrapper.findAll('button').find(b => b.text() === 'Analyse ticket')!.trigger('click')
    await flushPromises()

    const alert = await vi.waitFor(() => {
      const found = wrapper.find('[role="alert"]')
      expect(found.exists()).toBe(true)
      return found
    })
    expect(alert.text()).toContain(title)
    expect(alert.text()).not.toContain(BACKEND_DETAIL)
    const buttons = wrapper.findAll('button').map(button => button.text())
    expect(buttons.includes('Try again')).toBe(retry)
    expect(buttons).not.toContain('Analyse ticket')
    expect(wrapper.text()).toContain(replay.shuttle.request.body) // the ticket stays visible
  })

  it('explains a missing ticket and links back to the inbox', async () => {
    endpoint('/api/v1/tickets/gone', 'GET', () => [404, errorBody('ticket_not_found')])

    const wrapper = await mountSuspended(TicketPage, { route: '/tickets/gone' })

    expect(wrapper.text()).toContain('Ticket not found')
    expect(wrapper.find('a[href="/"]').text()).toContain('Back to inbox')
  })
})

describe('Ticket view: decision', () => {
  it('shows the final priority in the header, as the inbox does', async () => {
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(true)])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })
    const header = wrapper.find('header').text()

    expect(replay.shuttle.response.decision!.priority.final).toBe('urgent')
    expect(header).toContain('Urgent')
    expect(header).toContain('Final')
    expect(header).not.toContain('AI-suggested')
  })

  it('falls back to the AI suggestion, labelled as such, for an analysis without a decision', async () => {
    const older = { ...stored(true), latest_analysis: { ...replay.shuttle.response, decision: undefined } }
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, older])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })

    expect(wrapper.find('header').text()).toContain('AI-suggested')
    expect(wrapper.text()).toContain('No recommendation is available for this analysis.')
  })

  it('shows the recommendation with its action label and reason', async () => {
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(true)])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })

    expect(wrapper.text()).toContain('Contact car park operator')
    expect(wrapper.text()).toContain(replay.shuttle.response.decision!.next_action.reason)
  })
})

describe('Ticket view: investigation', () => {
  const headings = (wrapper: Awaited<ReturnType<typeof mountSuspended>>) =>
    wrapper.findAll('h2').map(heading => heading.text())

  it('shows the stored analysis\'s investigation next to the AI reading', async () => {
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(true)])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })
    const facts = replay.shuttle.response.verified_facts!

    expect(headings(wrapper)).toEqual([
      'Recommended next step', 'Customer message', 'Customer', 'Booking', 'Payment and refunds', 'AI analysis',
      'Claims vs records', 'Policies',
    ])
    expect(wrapper.text()).toContain(facts.booking.data!.car_park.name)
    expect(wrapper.text()).toContain(replay.shuttle.response.policies!.passages[0]!.passage_id)
  })

  it('shows placeholders, not empty verified panels, while the analysis runs', async () => {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => { release = resolve })
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(false)])
    registerEndpoint(`/api/v1/tickets/${ID}/analysis`, {
      method: 'POST',
      handler: async () => {
        await gate
        return replay.shuttle.response
      },
    })
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })
    expect(wrapper.text()).toContain('Booking, payment, claims, policies and the recommended next step appear after analysis.')

    await wrapper.findAll('button').find(b => b.text() === 'Analyse ticket')!.trigger('click')
    await vi.waitFor(() => expect(headings(wrapper)).toContain('Booking'))
    expect(wrapper.findAll('.animate-pulse').length).toBeGreaterThan(0)
    expect(wrapper.text()).not.toContain('Verified')
    release()
  })

  it('a failed analysis shows no investigation', async () => {
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, stored(false)])
    endpoint(`/api/v1/tickets/${ID}/analysis`, 'POST', () => [503, errorBody('llm_unavailable')])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })

    await wrapper.findAll('button').find(b => b.text() === 'Analyse ticket')!.trigger('click')
    await vi.waitFor(() => expect(wrapper.find('[role="alert"]').exists()).toBe(true))
    await flushPromises() // the request has settled: no longer analysing
    expect(headings(wrapper)).not.toContain('Booking')
    expect(wrapper.text()).toContain('Booking, payment, claims, policies and the recommended next step appear after analysis.')
  })

  it('an analysis without investigation sections says so in each panel', async () => {
    const { verified_facts, claim_checks, policies, ...older } = replay.shuttle.response
    void verified_facts; void claim_checks; void policies
    endpoint(`/api/v1/tickets/${ID}`, 'GET', () => [200, { ...stored(true), latest_analysis: older }])
    const wrapper = await mountSuspended(TicketPage, { route: `/tickets/${ID}` })

    expect(wrapper.text().split('Not part of this analysis.')).toHaveLength(5) // four panels
    expect(wrapper.text()).toContain(replay.shuttle.response.interpretation.summary)
  })
})
