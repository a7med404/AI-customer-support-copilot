import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import TicketSubmissionForm from '~/components/ticket/TicketSubmissionForm.vue'
import type { AnalysisUiError } from '~/utils/api-errors'
import { describedBy } from '../helpers/a11y'

const REQUEST_FIELDS = [
  'external_id',
  'channel',
  'subject',
  'body',
  'customer_email',
  'received_at',
  'booking_reference',
]

const invalidInput: AnalysisUiError = {
  kind: 'invalid_input',
  title: 'Check the ticket details',
  message: 'Some fields need correcting before the ticket can be analysed.',
  fieldErrors: { booking_reference: 'Must be PF- followed by 5 digits.' },
  retryable: false,
}

const unavailable: AnalysisUiError = {
  kind: 'provider_unavailable',
  title: 'Analysis is unavailable',
  message: 'The analysis model isn\'t responding. Try again in a moment.',
  fieldErrors: {},
  retryable: true,
}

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
    const select = wrapper.findComponent({ name: 'USelect' })
    const items = select.props('items') as { value: string }[]
    expect(items.map(item => item.value)).toEqual(['email', 'web_form', 'chat'])
  })

  it('pre-fills received_at with the current time', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    const value = (wrapper.find('#received_at').element as HTMLInputElement).value
    expect(value).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/)
  })

  it('emits the flat analyze request on submit', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    await wrapper.find('#customer_email').setValue('sam.devries@example.com')
    await wrapper.find('#body').setValue('The gate won\'t open.')
    await wrapper.find('#received_at').setValue('2026-12-06T08:42')
    await wrapper.find('form').trigger('submit')

    expect(wrapper.emitted('submit')).toEqual([[{
      external_id: null,
      channel: 'email',
      subject: null,
      body: 'The gate won\'t open.',
      customer_email: 'sam.devries@example.com',
      received_at: '2026-12-06T08:42:00+01:00',
      booking_reference: null,
    }]])
  })

  it('submits even with empty required fields: the backend validates', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')).toHaveLength(1)
  })

  it('shows a loading state and ignores submits while pending', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm, { props: { pending: true } })
    const button = wrapper.find('button[type="submit"]')

    expect(button.text()).toBe('Analysing…')
    expect(button.attributes('disabled')).toBeDefined()
    expect(wrapper.find('form').attributes('aria-busy')).toBe('true')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('submit')).toBeUndefined()
  })

  it('shows field errors next to their fields', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm, { props: { error: invalidInput } })
    const input = wrapper.find('#booking_reference')

    expect(input.attributes('aria-invalid')).toBe('true')
    expect(describedBy(wrapper, '#booking_reference')).toContain('Must be PF- followed by 5 digits.')
    expect(wrapper.find('#body').attributes('aria-invalid')).toBe('false')
    expect(wrapper.find('[role="alert"]').text()).toContain('Check the ticket details')
  })

  it('shows non-field errors in a summary', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm, { props: { error: unavailable } })
    const alert = wrapper.find('[role="alert"]')
    expect(alert.text()).toContain('Analysis is unavailable')
    expect(alert.text()).toContain('Try again in a moment.')
  })

  it('keeps what the agent typed when an error arrives', async () => {
    const wrapper = await mountSuspended(TicketSubmissionForm)
    await wrapper.find('#body').setValue('My car is gone.')
    await wrapper.find('#booking_reference').setValue('PF-1')

    await wrapper.setProps({ error: invalidInput })

    expect((wrapper.find('#body').element as HTMLTextAreaElement).value).toBe('My car is gone.')
    expect((wrapper.find('#booking_reference').element as HTMLInputElement).value).toBe('PF-1')
  })
})
