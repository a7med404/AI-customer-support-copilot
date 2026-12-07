import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import AnalysisPanel from '~/components/ticket/AnalysisPanel.vue'
import CustomerBookingPanel from '~/components/ticket/CustomerBookingPanel.vue'
import SuggestedResponsePanel from '~/components/ticket/SuggestedResponsePanel.vue'
import TicketMessage from '~/components/ticket/TicketMessage.vue'
import TicketWorkspace from '~/components/ticket/TicketWorkspace.vue'
import { exampleInterpretation, exampleTicket, exampleWarning } from '../fixtures/contract-example'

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

  it('shows warnings', async () => {
    const wrapper = await mountSuspended(AnalysisPanel, {
      props: { interpretation: exampleInterpretation, warnings: [exampleWarning] },
    })
    expect(wrapper.find('[aria-label="Warnings"]').text()).toContain(exampleWarning.message)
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
  it('shows the subject, message, channel and time, labelled as from the ticket', async () => {
    const wrapper = await mountSuspended(TicketMessage, { props: { ticket: exampleTicket } })
    const text = wrapper.text()
    expect(text).toContain('From the ticket')
    expect(text).toContain('Email') // the channel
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

describe('CustomerBookingPanel', () => {
  it('keeps what the customer provided separate from verified information', async () => {
    const wrapper = await mountSuspended(CustomerBookingPanel, {
      props: { ticket: { ...exampleTicket, booking_reference: 'PF-48213' } },
    })
    const text = wrapper.text()
    expect(text).toContain('Provided by the customer')
    expect(text).toContain('PF-48213')
    expect(text).toContain('Verified booking and payment information isn\'t available yet.')
    // No "Verified" trust badge until real verified facts exist.
    expect(wrapper.findAll('span').map(s => s.text())).not.toContain('Verified')
  })
})

describe('SuggestedResponsePanel', () => {
  it('has no approve or send actions', async () => {
    const wrapper = await mountSuspended(SuggestedResponsePanel)
    expect(wrapper.text()).toContain('Suggested responses aren\'t available yet.')
    expect(wrapper.findAll('button')).toHaveLength(0)
  })
})

describe('TicketWorkspace', () => {
  it('shows the customer\'s email once', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, { props: { ticket: exampleTicket } })
    expect(wrapper.text().split('sam.devries@example.com')).toHaveLength(2)
  })

  it('lays out the four areas in reading order with section headings', async () => {
    const wrapper = await mountSuspended(TicketWorkspace, {
      props: { ticket: exampleTicket, interpretation: exampleInterpretation },
    })
    const headings = wrapper.findAll('h2').map(heading => heading.text())
    expect(headings).toEqual([
      'Customer message',
      'AI analysis',
      'Customer & booking',
      'Suggested response',
    ])
    expect(wrapper.findAll('section[aria-labelledby]')).toHaveLength(4)
  })
})
