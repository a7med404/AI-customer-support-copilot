import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import TicketSubmissionForm from '~/components/TicketSubmissionForm.vue'

const REQUEST_FIELDS = [
  'external_id',
  'channel',
  'subject',
  'body',
  'customer_email',
  'received_at',
  'booking_reference',
]

describe('TicketSubmissionForm', () => {
  it('has one labelled control per request field', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    for (const field of REQUEST_FIELDS) {
      expect(wrapper.find(`[name="${field}"]`).exists(), field).toBe(true)
      expect(wrapper.find(`label[for="${field}"]`).exists(), `label for ${field}`).toBe(true)
    }
  })

  it('offers exactly the contract channels', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    const values = wrapper.findAll('#channel option').map(option => option.attributes('value'))
    expect(values).toEqual(['email', 'web_form', 'chat'])
  })

  it('pre-fills received_at with the current time', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    const value = (wrapper.find('#received_at').element as HTMLInputElement).value
    expect(value).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/)
  })

  it('keeps submission disabled until the analyze endpoint exists', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    expect(wrapper.find('button[type="submit"]').attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Submitting isn\'t available yet')
  })
})
