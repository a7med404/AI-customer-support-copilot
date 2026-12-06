/**
 * The flat request body of `POST /api/v1/tickets/analyze` (docs/api/tickets-analyze.md).
 *
 * Hand-written for now because that endpoint isn't in the backend's OpenAPI schema yet.
 * Replace with the generated type (`pnpm api:types`) once it is.
 */
export type TicketChannel = 'email' | 'web_form' | 'chat'

export interface AnalyzeTicketRequest {
  external_id: string | null
  channel: TicketChannel
  subject: string | null
  body: string
  customer_email: string
  received_at: string
  booking_reference: string | null
}

/** Form values: one per request field, with `received_at` in `datetime-local` format. */
export type TicketFormValues = Omit<
  AnalyzeTicketRequest,
  'external_id' | 'subject' | 'booking_reference'
> & {
  external_id: string
  subject: string
  booking_reference: string
}

/** Display labels for the channel enum. */
export const CHANNEL_OPTIONS: ReadonlyArray<{ value: TicketChannel, label: string }> = [
  { value: 'email', label: 'Email' },
  { value: 'web_form', label: 'Web form' },
  { value: 'chat', label: 'Chat' },
]

const pad = (value: number) => String(value).padStart(2, '0')

/** A `datetime-local` value (`YYYY-MM-DDTHH:mm`) for the given moment, in local time. */
export function toLocalDateTimeInput(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
    + `T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/**
 * Converts a `datetime-local` value to ISO 8601 with the browser's UTC offset, as the
 * contract requires. Unparseable input is passed through for the backend to reject.
 */
export function localDateTimeToIso(local: string): string {
  const date = new Date(local)
  if (Number.isNaN(date.getTime())) return local

  const offsetMinutes = -date.getTimezoneOffset()
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const absolute = Math.abs(offsetMinutes)
  return `${toLocalDateTimeInput(date)}:${pad(date.getSeconds())}`
    + `${sign}${pad(Math.floor(absolute / 60))}:${pad(absolute % 60)}`
}

/**
 * Builds the request body from the form, field for field. It applies no validation of its
 * own: the backend validates and its errors are shown next to the fields.
 */
export function toAnalyzeRequest(values: TicketFormValues): AnalyzeTicketRequest {
  const optional = (value: string) => (value.trim() === '' ? null : value)
  return {
    external_id: optional(values.external_id),
    channel: values.channel,
    subject: optional(values.subject),
    body: values.body,
    customer_email: values.customer_email,
    received_at: localDateTimeToIso(values.received_at),
    booking_reference: optional(values.booking_reference),
  }
}
