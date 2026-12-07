import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mockNuxtImport, mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import type { H3Event } from 'h3'
import NewTicketPage from '~/pages/tickets/new.vue'
import AnalysisPage from '~/pages/analyses/[id].vue'
import { useAnalysisStore } from '~/composables/useAnalysisStore'
import replay from '../fixtures/replay-responses.json'
import { describedBy } from '../helpers/a11y'

const { navigateToMock } = vi.hoisted(() => ({ navigateToMock: vi.fn() }))
mockNuxtImport('navigateTo', () => navigateToMock)

const ANALYZE = '/api/v1/tickets/analyze'
const BACKEND_DETAIL = 'INTERNAL-BACKEND-DETAIL'

/** A store record from a captured replay fixture. */
function record(name: keyof typeof replay) {
  return { ticket: replay[name].request, response: replay[name].response } as never
}

function respondWith(status: number, body: unknown) {
  registerEndpoint(ANALYZE, {
    method: 'POST',
    handler: (event: H3Event) => {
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
})

describe('New ticket page: submission', () => {
  it('analyses the ticket, keeps the result in state and navigates by analysis_id only', async () => {
    respondWith(200, replay.shuttle.response)
    const wrapper = await mountSuspended(NewTicketPage)

    await fillAndSubmit(wrapper)

    const id = replay.shuttle.response.analysis_id
    expect(navigateToMock).toHaveBeenCalledWith(`/analyses/${id}`)
    const url = navigateToMock.mock.calls[0]![0] as string
    expect(url).not.toContain('@') // no email, no ticket text in the URL
    expect(url).not.toContain('shuttle')
    const stored = useAnalysisStore().get(id)
    expect(stored?.response).toEqual(replay.shuttle.response)
    expect(stored?.ticket.body).toBe(replay.shuttle.request.body)
  })

  it('shows the loading state while the analysis runs', async () => {
    let release!: () => void
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    registerEndpoint(ANALYZE, {
      method: 'POST',
      handler: async () => {
        await gate
        return replay.shuttle.response
      },
    })
    const wrapper = await mountSuspended(NewTicketPage)

    await wrapper.find('form').trigger('submit')
    await vi.waitFor(() => expect(wrapper.find('button[type="submit"]').text()).toBe('Analysing…'))

    release()
    await flushPromises()
    await vi.waitFor(() => expect(wrapper.find('button[type="submit"]').text()).toBe('Analyse ticket'))
  })

  it.each([
    ['no_replay_recording', 422, 'No recorded analysis for this ticket'],
    ['llm_invalid_output', 502, 'The analysis came back invalid'],
    ['llm_unavailable', 503, 'Analysis is unavailable'],
    ['internal_error', 500, 'Something went wrong'],
    ['backend_unreachable', 502, 'Can\'t reach SupportPilot'],
  ])('shows the %s state, stays on the page and keeps the input', async (code, status, title) => {
    respondWith(status, errorBody(code))
    const wrapper = await mountSuspended(NewTicketPage)

    await fillAndSubmit(wrapper)

    expect(navigateToMock).not.toHaveBeenCalled()
    expect(wrapper.find('[role="alert"]').text()).toContain(title)
    expect(wrapper.find('[role="alert"]').text()).not.toContain(BACKEND_DETAIL)
    expect((wrapper.find('#body').element as HTMLTextAreaElement).value)
      .toBe(replay.shuttle.request.body)
  })

  it('shows validation errors next to the fields', async () => {
    respondWith(422, errorBody('validation_error', [
      { field: 'customer_email', message: 'value is not a valid email address' },
    ]))
    const wrapper = await mountSuspended(NewTicketPage)

    await fillAndSubmit(wrapper)

    expect(wrapper.find('#customer_email').attributes('aria-invalid')).toBe('true')
    expect(describedBy(wrapper, '#customer_email')).toContain('value is not a valid email address')
    expect(navigateToMock).not.toHaveBeenCalled()
  })
})

describe('Analysis page', () => {
  it('renders the stored replay response in the workspace', async () => {
    useAnalysisStore().save(record('doubleCharge'))
    const id = replay.doubleCharge.response.analysis_id

    const wrapper = await mountSuspended(AnalysisPage, { route: `/analyses/${id}` })
    const text = wrapper.text()
    const { interpretation, warnings } = replay.doubleCharge.response

    expect(wrapper.find('h1').text()).toBe('Charged twice')
    expect(text).toContain(interpretation.summary)
    expect(text).toContain('Payment')
    expect(text).toContain('Double charge')
    expect(text).toContain('Wants a refund')
    expect(text).toContain('Negative')
    expect(text).toContain('High')
    expect(text).toContain('64.50 EUR')
    expect(text).toContain(warnings[0]!.message)
    expect(text).toContain('replay:synthetic-fixture')
    expect(text).toContain('Recorded response (replay mode)')
  })

  it('labels the analysis as AI-generated and never as verified', async () => {
    useAnalysisStore().save(record('shuttle'))
    const wrapper = await mountSuspended(AnalysisPage, {
      route: `/analyses/${replay.shuttle.response.analysis_id}`,
    })

    const badges = wrapper.findAll('span').map(span => span.text())
    expect(badges).toContain('AI-generated')
    expect(badges).toContain('From the ticket')
    expect(badges).not.toContain('Verified')
    expect(wrapper.text()).toContain('Not verified')
    expect(wrapper.text()).toContain('Verified booking and payment information isn\'t available yet.')
  })

  it('explains that the analysis is gone after a reload', async () => {
    const wrapper = await mountSuspended(AnalysisPage, { route: '/analyses/not-in-memory' })

    expect(wrapper.text()).toContain('This analysis isn\'t available')
    expect(wrapper.text()).toContain('lost when the page is reloaded')
    expect(wrapper.find('a[href="/tickets/new"]').exists()).toBe(true)
    expect(wrapper.text()).not.toContain('AI analysis')
  })
})
