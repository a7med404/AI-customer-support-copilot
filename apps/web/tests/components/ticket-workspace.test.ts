import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import AnalysisPanel from '~/components/ticket/AnalysisPanel.vue'
import CustomerPanel from '~/components/ticket/CustomerPanel.vue'
import TicketMessage from '~/components/ticket/TicketMessage.vue'
import TicketWorkspace from '~/components/ticket/TicketWorkspace.vue'
import type { AnalysisMeta } from '~~/types/aliases'
import { exampleInterpretation, exampleTicket } from '../fixtures/contract-example'
import { scenarios } from '../fixtures/investigations'

const exampleMeta: AnalysisMeta = {
  model: 'test-model',
  prompt_version: 'analyze-v2',
  taxonomy_version: '1',
  latency_ms: { total: 10, llm: 8 },
  usage: null,
  estimated_cost_usd: null,
}

describe('AnalysisPanel', () => {
  it('shows an empty state, without an AI label, when there is no analysis', async () => {
    const wrapper = await mountSuspended(AnalysisPanel)
    expect(wrapper.text()).toContain('No analysis yet.')
    expect(wrapper.text()).not.toContain('AI-generated')
  })

  it('labels the analysis as AI-generated and shows readable labels', async () => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: exampleInterpretation },
    })
    const text = wrapper.text()
    expect(text).toContain('AI-generated')
    expect(text).toContain(exampleInterpretation.summary)
    expect(text).toContain('Arrival & access')
    expect(text).toContain('Shuttle hasn\'t arrived')
    expect(text).toContain('Reports a problem')
    expect(text).toContain('Negative')
    expect(text).toContain('Urgent')
  })

  it('marks extracted details as unverified and lists only those present', async () => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: exampleInterpretation },
    })
    expect(wrapper.text()).toContain('Not verified')
    expect(wrapper.text()).toContain('PF-48213')
    expect(wrapper.text()).not.toContain('Licence plate')
  })

  it.each([
    [{ usage: { input_tokens: 2100, output_tokens: 210 }, estimated_cost_usd: '0.001176' },
      '2100 in, 210 out', '0.001176 USD'],
    [{ usage: { input_tokens: 2100, output_tokens: 210 }, estimated_cost_usd: null },
      '2100 in, 210 out', 'no price is configured for this model'],
    [{ usage: null, estimated_cost_usd: null },
      'Not reported by the model', 'no token usage was reported'],
    [{ model: 'replay:test-model', usage: null, estimated_cost_usd: null },
      'a recorded response made no model call', 'a recorded response made no model call'],
  ])('explains tokens and cost, never showing a missing value as zero (%#)', async (meta, tokens, cost) => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: exampleInterpretation, meta: { ...exampleMeta, ...meta } },
    })
    const text = wrapper.text()

    expect(text).toContain('Tokens')
    expect(text).toContain(tokens)
    expect(text).toContain(cost)
    expect(text).not.toMatch(/\b0 in\b|\b0(\.0+)? USD/)
  })

  it('leaves warnings to the workspace\'s own list', async () => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: exampleInterpretation },
    })
    expect(wrapper.find('[aria-label="Warnings"]').exists()).toBe(false)
  })

  it('shows which policy texts were searched', async () => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: exampleInterpretation, meta: { ...exampleMeta, policy_version: 'a41c09e2b7d3' } },
    })
    expect(wrapper.text()).toContain('Policy version')
    expect(wrapper.text()).toContain('a41c09e2b7d3')
  })

  it('renders AI text as text, not HTML', async () => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: { ...exampleInterpretation, summary: '<img src=x onerror=alert(1)>' } },
    })
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.text()).toContain('<img src=x onerror=alert(1)>')
  })
})

describe('TicketMessage', () => {
  it('shows the message, labelled as from the ticket', async () => {
    const wrapper = await mountSuspended(TicketMessage, { props: { ticket: exampleTicket } })
    const text = wrapper.text()
    expect(text).toContain('From the ticket')
    expect(text).not.toContain('Received') // time and channel are in the page header
    expect(text).not.toContain('sam.devries@example.com') // shown once, in Customer & booking
    expect(text).not.toContain('Shuttle not here!!') // the subject is the page title
    expect(text).toContain('the shuttle hasn\'t come for 40 minutes')
  })

  it('renders customer text as text, not HTML', async () => {
    const wrapper = await mountSuspended(TicketMessage, {
      props: { ticket: { ...exampleTicket, body: '<script>alert(1)</script>' } },
    })
    expect(wrapper.find('script').exists()).toBe(false)
    expect(wrapper.text()).toContain('<script>alert(1)</script>')
  })
})

describe('CustomerPanel', () => {
  it('shows what the customer provided and nothing as verified', async () => {
    const wrapper = await mountSuspended(CustomerPanel, {
      props: { ticket: { ...exampleTicket, booking_reference: 'PF-48213' } },
    })
    const text = wrapper.text()
    expect(text).toContain('From the ticket')
    expect(text).toContain('PF-48213')
    // What the customer gave is never labelled verified: verified facts have their own panels.
    expect(wrapper.findAll('span').map(s => s.text())).not.toContain('Verified')
  })

  it('shows the booking reference once: in the Booking panel after it was looked up', async () => {
    const ticket = { ...exampleTicket, booking_reference: 'PF-48213' }
    const lookedUp = { value: 'PF-48213', origin: 'request_field' as const }
    const wrapper = await mountSuspended(CustomerPanel, { props: { ticket, lookedUp } })
    expect(wrapper.text()).not.toContain('PF-48213')
    expect(wrapper.text()).toContain(ticket.customer_email)
  })

  it('keeps the reference when the lookup used another one', async () => {
    const ticket = { ...exampleTicket, booking_reference: 'PF-48213' }
    const lookedUp = { value: 'PF-11111', origin: 'extracted' as const }
    const wrapper = await mountSuspended(CustomerPanel, { props: { ticket, lookedUp } })
    expect(wrapper.text()).toContain('PF-48213')
  })

  it('says when no booking reference was given', async () => {
    const wrapper = await mountSuspended(CustomerPanel, { props: { ticket: exampleTicket } })
    expect(wrapper.text()).toContain('None given')
  })
})

describe('TicketWorkspace', () => {
  it('shows the customer\'s email once', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, { props: { ticket: exampleTicket } })
    expect(wrapper.text().split('sam.devries@example.com')).toHaveLength(2)
  })

  it('orders the page message, what is known, then what is read (the small-screen order)', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, {
      props: { ticket: exampleTicket, analysis: scenarios.verified },
    })
    const headings = wrapper.findAll('h2').map(heading => heading.text())
    expect(headings).toEqual([
      'Recommended next step',
      'Customer message',
      'Customer',
      'Booking',
      'Payment and refunds',
      'AI analysis',
      'Claims vs records',
      'Policies',
    ])
    expect(wrapper.findAll('section[aria-labelledby]')).toHaveLength(8)
  })

  it('puts the recommendation right after the warnings, before the facts', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, {
      props: { ticket: exampleTicket, analysis: scenarios.verified },
    })
    expect(wrapper.find('h2').text()).toBe('Recommended next step')
    expect(wrapper.text()).toContain(scenarios.verified.decision!.next_action.reason)
  })

  it('shows a recommendation placeholder while the first analysis runs', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, { props: { ticket: exampleTicket, analyzing: true } })
    expect(wrapper.findAll('h2').map(h => h.text())).toContain('Recommended next step')
  })

  it('keeps working for an older analysis without a decision', async () => {
    const older = { ...scenarios.verified, decision: undefined }
    const wrapper = await mountSuspended(TicketWorkspace, { props: { ticket: exampleTicket, analysis: older } })
    expect(wrapper.text()).toContain('No recommendation is available for this analysis.')
    expect(wrapper.text()).toContain(older.verified_facts!.booking.data!.car_park.name) // facts unchanged
  })

  it('shows no investigation panels before analysis, only what will appear', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, { props: { ticket: exampleTicket } })
    const headings = wrapper.findAll('h2').map(heading => heading.text())

    expect(headings).toEqual(['Customer message', 'Customer', 'AI analysis'])
    expect(wrapper.text()).toContain('Booking, payment, claims, policies and the recommended next step appear after analysis.')
    expect(wrapper.text()).not.toContain('Verified')
  })

  it('shows neutral placeholders while the analysis runs', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, {
      props: { ticket: exampleTicket, analyzing: true },
    })
    const headings = wrapper.findAll('h2').map(heading => heading.text())

    expect(headings).toContain('Booking')
    expect(headings).toContain('Policies')
    expect(wrapper.findAll('.animate-pulse').length).toBeGreaterThan(0)
    expect(wrapper.text()).not.toContain('Verified') // no source claimed while loading
  })

  it('shows warnings once, above the workspace', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, {
      props: { ticket: exampleTicket, analysis: scenarios.partialFailure },
    })
    expect(wrapper.findAll('[aria-label="Warnings"]')).toHaveLength(1)
    const text = wrapper.text()
    for (const warning of scenarios.partialFailure.warnings) {
      expect(text.split(warning.message)).toHaveLength(2)
    }
  })

  it('has no approve or send actions', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, {
      props: { ticket: exampleTicket, analysis: scenarios.verified },
    })
    expect(wrapper.findAll('button')).toHaveLength(0)
  })
})
