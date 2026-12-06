import { describe, expect, it } from 'vitest'
import {
  localDateTimeToIso,
  toAnalyzeRequest,
  toLocalDateTimeInput,
  type TicketFormValues,
} from '~/utils/analyze-request'

// Tests run with TZ=Europe/Amsterdam (vitest.config.ts): UTC+01:00 in December, +02:00 in July.

const filledForm: TicketFormValues = {
  external_id: 'T-10293',
  channel: 'email',
  subject: 'Shuttle not here!!',
  body: 'The shuttle hasn\'t come for 40 minutes. Booking PF-48213.',
  customer_email: 'sam.devries@example.com',
  received_at: '2026-12-06T08:42',
  booking_reference: 'PF-48213',
}

describe('toAnalyzeRequest', () => {
  it('maps every form field to the flat request field of the same name', () => {
    expect(toAnalyzeRequest(filledForm)).toEqual({
      external_id: 'T-10293',
      channel: 'email',
      subject: 'Shuttle not here!!',
      body: 'The shuttle hasn\'t come for 40 minutes. Booking PF-48213.',
      customer_email: 'sam.devries@example.com',
      received_at: '2026-12-06T08:42:00+01:00',
      booking_reference: 'PF-48213',
    })
  })

  it('sends empty optional fields as null', () => {
    const request = toAnalyzeRequest({ ...filledForm, external_id: '', subject: '  ', booking_reference: '' })
    expect(request.external_id).toBeNull()
    expect(request.subject).toBeNull()
    expect(request.booking_reference).toBeNull()
  })

  it('leaves validation to the backend', () => {
    const request = toAnalyzeRequest({ ...filledForm, booking_reference: 'pf-1', body: '' })
    expect(request.booking_reference).toBe('pf-1')
    expect(request.body).toBe('')
  })
})

describe('localDateTimeToIso', () => {
  it.each([
    ['2026-12-06T08:42', '2026-12-06T08:42:00+01:00'],
    ['2026-07-01T23:15', '2026-07-01T23:15:00+02:00'],
  ])('adds the local offset to %s', (local, iso) => {
    expect(localDateTimeToIso(local)).toBe(iso)
  })

  it('passes unparseable input through for the backend to reject', () => {
    expect(localDateTimeToIso('not a date')).toBe('not a date')
  })
})

describe('toLocalDateTimeInput', () => {
  it('formats a date for a datetime-local input', () => {
    expect(toLocalDateTimeInput(new Date(2026, 11, 6, 8, 5))).toBe('2026-12-06T08:05')
  })
})
