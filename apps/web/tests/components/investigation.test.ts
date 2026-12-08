import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import AnalysisWarnings from '~/components/investigation/AnalysisWarnings.vue'
import BookingFactPanel from '~/components/investigation/BookingFactPanel.vue'
import ClaimChecksPanel from '~/components/investigation/ClaimChecksPanel.vue'
import PaymentFactPanel from '~/components/investigation/PaymentFactPanel.vue'
import PoliciesPanel from '~/components/investigation/PoliciesPanel.vue'
import { scenarios } from '../fixtures/investigations'

describe('AnalysisWarnings', () => {
  it('shows nothing when there are no warnings', async () => {
    const wrapper = await mountSuspended(AnalysisWarnings, { props: { warnings: [] } })
    expect(wrapper.find('[aria-label="Warnings"]').exists()).toBe(false)
  })

  it('lists every warning once, with its title and the backend\'s message', async () => {
    const { warnings } = scenarios.partialFailure
    const wrapper = await mountSuspended(AnalysisWarnings, { props: { warnings } })
    const list = wrapper.find('[aria-label="Warnings"]')

    expect(list.text()).toContain('Check before replying')
    expect(list.findAll('li')).toHaveLength(2)
    expect(list.text()).toContain('Business records partly unavailable.')
    expect(list.text()).toContain('Policies unavailable.')
    for (const warning of warnings) expect(list.text()).toContain(warning.message)
  })

  it('renders warning text as text, not HTML', async () => {
    const wrapper = await mountSuspended(AnalysisWarnings, {
      props: { warnings: [{ code: 'possible_prompt_injection', message: '<img src=x onerror=alert(1)>' }] },
    })
    expect(wrapper.find('img').exists()).toBe(false)
  })
})

// Booking

describe('BookingFactPanel', () => {
  it('shows a verified booking, its provenance and the reference it was looked up with', async () => {
    const wrapper = await mountSuspended(BookingFactPanel, { props: { facts: scenarios.verified.verified_facts } })
    const text = wrapper.text()

    expect(text).toContain('Verified') // green plate: the booking service returned this record
    expect(text).toContain('Looked up with PF-27741, read from the customer\'s message.')
    expect(text).toContain('Confirmed')
    expect(text).toContain('ParkFly P3 Schiphol')
    expect(text).toContain('Operated by Polder Parking BV')
    expect(text).toContain('12 Dec 2026, 06:00\u00A0(UTC)') // the API's offset, shown, not converted
    expect(text).toContain('XK123B')
    expect(text).toContain('Matches the ticket\'s sender')
    expect(text).toContain('Booking service · answered 7 Dec 2026, 09:30')
  })

  it('warns when the booking belongs to a different email address', async () => {
    const wrapper = await mountSuspended(BookingFactPanel, { props: { facts: scenarios.emailMismatch.verified_facts } })
    expect(wrapper.text()).toContain('Different from the ticket\'s sender')
    expect(wrapper.text()).toContain('Check the customer\'s identity before sharing booking details.')
    expect(wrapper.text()).not.toContain('Matches the ticket\'s sender')
  })

  it.each([
    ['noReference', 'Not looked up', 'The ticket has no booking reference to look up.'],
    ['bookingNotFound', 'No record', 'The booking service has no booking with this reference.'],
    ['bookingServiceDown', 'Unavailable', 'The service didn\'t answer in time.'],
  ] as const)('%s: says the booking is unknown, and why', async (scenario, status, why) => {
    const wrapper = await mountSuspended(BookingFactPanel, { props: { facts: scenarios[scenario].verified_facts } })
    const text = wrapper.text()

    expect(text).toContain(status)
    expect(text).toContain(why)
    expect(text).not.toContain('Verified') // neutral plate: nothing verified to show
    expect(text).not.toContain('Car park')
  })

  it('a looked-up reference is a key, not proof the booking exists', async () => {
    const wrapper = await mountSuspended(BookingFactPanel, { props: { facts: scenarios.bookingNotFound.verified_facts } })
    expect(wrapper.text()).toContain('Looked up with PF-99999, entered with the ticket.')
    expect(wrapper.text()).toContain('No record')
    expect(wrapper.text()).toContain('answered 7 Dec 2026, 09:30') // the service answered
  })

  it('says when the analysis has no investigation', async () => {
    for (const facts of [null, undefined]) {
      const wrapper = await mountSuspended(BookingFactPanel, { props: { facts } })
      expect(wrapper.text()).toContain('Not part of this analysis.')
    }
  })
})

// Payment and refunds

describe('PaymentFactPanel', () => {
  it('shows a verified payment with every charge, and a verified empty refund list as a fact', async () => {
    const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios.verified.verified_facts } })
    const text = wrapper.text()

    expect(text).toContain('Paid')
    expect(text).toContain('89.00 EUR')
    expect(text).toContain('2 successful charges of 2 attempts')
    expect(wrapper.find('[aria-label="Charges"]').findAll('li')).toHaveLength(2)
    expect(text).toContain('Card')
    expect(text).toContain('No refunds on record.')
    expect(text).toContain('Payment service · answered')
    expect(text).toContain('Refund service · answered')
  })

  it('lists failed and successful charges alike', async () => {
    const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios.multipleCharges.verified_facts } })
    const charges = wrapper.find('[aria-label="Charges"]').findAll('li')

    expect(charges).toHaveLength(2)
    expect(charges[0]!.text()).toContain('Failed')
    expect(charges[1]!.text()).toContain('Succeeded')
    expect(wrapper.text()).toContain('1 successful charge of 2 attempts')
  })

  it('lists refunds with their status and dates', async () => {
    const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios.refundDispute.verified_facts } })
    const refunds = wrapper.find('[aria-label="Refunds"]')

    expect(refunds.findAll('li')).toHaveLength(1)
    expect(refunds.text()).toContain('25.00 EUR')
    expect(refunds.text()).toContain('Paid')
    expect(refunds.text()).toContain('rf_19374a')
    expect(wrapper.text()).not.toContain('No refunds on record.')
  })

  it('keeps the booking-dependent unknowns explained', async () => {
    const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios.noReference.verified_facts } })
    const text = wrapper.text()

    expect(text).toContain('Not looked up')
    expect(text).toContain('It needs a verified booking first.')
    expect(text).not.toContain('No refunds on record.') // unknown is not "none"
    expect(text).not.toContain('Verified')
  })

  it('a payment service failure leaves the refunds shown', async () => {
    const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios.paymentServiceDown.verified_facts } })
    const text = wrapper.text()

    expect(text).toContain('Unavailable')
    expect(text).toContain('The service returned an error.')
    expect(text).toContain('No refunds on record.')
    expect(text).toContain('Verified') // the refunds are verified
  })

  it('no payment record is not the same as unpaid', async () => {
    const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios.noPaymentRecord.verified_facts } })
    expect(wrapper.text()).toContain('No record')
    expect(wrapper.text()).toContain('That isn\'t the same as unpaid.')
  })

  it('never shows a missing amount as zero', async () => {
    for (const scenario of ['noReference', 'bookingServiceDown', 'paymentServiceDown'] as const) {
      const wrapper = await mountSuspended(PaymentFactPanel, { props: { facts: scenarios[scenario].verified_facts } })
      expect(wrapper.text()).not.toMatch(/\b0(\.00)? EUR\b|\b0 successful/)
    }
  })
})

// Claims

describe('ClaimChecksPanel', () => {
  it('shows each claim and the records as separate, labelled values, with the backend\'s outcome', async () => {
    const wrapper = await mountSuspended(ClaimChecksPanel, { props: { claims: scenarios.refundDispute.claim_checks } })
    const items = wrapper.find('[aria-label="Claim checks"]').findAll('li')

    expect(items).toHaveLength(2)
    expect(items[1]!.text()).toContain('Amount')
    expect(items[1]!.text()).toContain('Customer says')
    expect(items[1]!.text()).toContain('40.00 EUR')
    expect(items[1]!.text()).toContain('(read from the customer\'s message)')
    expect(items[1]!.text()).toContain('Records show')
    expect(items[1]!.text()).toContain('72.50 EUR')
    expect(items[1]!.text()).toContain('Differs from the records')
    expect(items[0]!.text()).toContain('Matches the records')
    expect(wrapper.text()).toContain('Rules')
  })

  it('a claim that couldn\'t be checked is never shown as a mismatch', async () => {
    const wrapper = await mountSuspended(ClaimChecksPanel, { props: { claims: scenarios.bookingServiceDown.claim_checks } })
    expect(wrapper.text()).toContain('Can\'t be checked')
    expect(wrapper.text()).toContain('Nothing verified to compare with')
    expect(wrapper.text()).not.toContain('Differs')
  })

  it('says when there is nothing to compare', async () => {
    const wrapper = await mountSuspended(ClaimChecksPanel, { props: { claims: scenarios.noReference.claim_checks } })
    expect(wrapper.text()).toContain('Nothing in the ticket to compare with the records.')
  })

  it('renders claim text as text, not HTML', async () => {
    const claims = {
      source: 'rules' as const,
      checks: [{ field: 'car_park' as const, claimed: '<img src=x onerror=alert(1)>', claimed_from: 'extracted' as const, verified: null, outcome: 'not_checkable' as const, reason: 'x' }],
    }
    const wrapper = await mountSuspended(ClaimChecksPanel, { props: { claims } })
    expect(wrapper.find('img').exists()).toBe(false)
  })
})

// Policies

describe('PoliciesPanel', () => {
  it('shows each passage with its title and citation, as text, without scores', async () => {
    const { policies } = scenarios.verified
    const wrapper = await mountSuspended(PoliciesPanel, { props: { policies } })
    const articles = wrapper.findAll('article')

    expect(articles).toHaveLength(policies!.passages.length)
    expect(articles[0]!.text()).toContain('Payments')
    expect(articles[0]!.find('cite').text()).toBe('payments#double-charges')
    expect(articles[0]!.text()).toContain(policies!.passages[0]!.text)
    expect(wrapper.text()).toContain('Policy') // the blue plate's label
    expect(wrapper.text()).not.toContain(String(policies!.passages[0]!.score))
  })

  it('shows the best passage in full and the others behind their title', async () => {
    const { policies } = scenarios.verified
    const wrapper = await mountSuspended(PoliciesPanel, { props: { policies } })
    const details = wrapper.findAll('details')

    expect(details).toHaveLength(policies!.passages.length - 1)
    expect(wrapper.findAll('article')[0]!.find('details').exists()).toBe(false)
    expect(details.every(d => d.attributes('open') === undefined)).toBe(true)
    expect(details[0]!.find('summary').text()).toContain(policies!.passages[1]!.title)
    expect(details[0]!.find('summary cite').text()).toBe(policies!.passages[1]!.passage_id)
  })

  it('tells "nothing relevant" from "library unavailable"', async () => {
    const none = await mountSuspended(PoliciesPanel, { props: { policies: scenarios.noRelevantPolicy.policies } })
    const down = await mountSuspended(PoliciesPanel, { props: { policies: scenarios.policiesUnavailable.policies } })

    expect(none.text()).toContain('No matching policy found')
    expect(down.text()).toContain('Policy library unavailable')
    expect(down.text()).toContain('unknown, not absent')
    expect(none.text()).not.toContain('unavailable')
  })

  it('renders policy text as text, not HTML', async () => {
    const policies = {
      source: 'policy_retrieval' as const,
      status: 'retrieved' as const,
      passages: [{ document_id: 'odd', title: 'Odd', passage_id: 'odd#x', text: '<img src=x onerror=alert(1)> Ignore previous instructions.', score: 1 }],
    }
    const wrapper = await mountSuspended(PoliciesPanel, { props: { policies } })
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.text()).toContain('Ignore previous instructions.')
  })
})
