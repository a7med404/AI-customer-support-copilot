/**
 * Display labels for the API's enums. Presentation only: the values and their meaning are
 * defined by the backend (docs/product/ticket-taxonomy.md). `Record<Enum, string>` makes the
 * type checker fail if the backend adds a value without a label here.
 */
import type {
  Category,
  Channel,
  DateRole,
  InboxPriority,
  InformationSource,
  Intent,
  Priority,
  Sentiment,
  Subcategory,
  TicketStatus,
} from '~~/types/aliases'

export const CATEGORY_LABELS: Record<Category, string> = {
  booking: 'Booking',
  cancellation: 'Cancellation',
  refund: 'Refund',
  payment: 'Payment',
  arrival_access: 'Arrival & access',
  vehicle_return: 'Vehicle return',
  damage_incident: 'Damage & incidents',
  general: 'General',
  other: 'Other',
}

export const SUBCATEGORY_LABELS: Record<Subcategory, string> = {
  change_dates: 'Change dates',
  change_car_park: 'Change car park',
  confirmation_missing: 'Confirmation missing',
  booking_details: 'Booking details',
  cancel_request: 'Cancellation request',
  cancellation_terms: 'Cancellation terms',
  refund_status: 'Refund status',
  refund_request: 'Refund request',
  refund_amount_dispute: 'Refund amount dispute',
  double_charge: 'Double charge',
  payment_failed: 'Payment failed',
  wrong_amount: 'Wrong amount',
  invoice_request: 'Invoice request',
  cannot_find_car_park: 'Can\'t find car park',
  shuttle_not_arrived: 'Shuttle hasn\'t arrived',
  entry_refused: 'Entry refused',
  vehicle_not_ready: 'Vehicle not ready',
  keys_issue: 'Keys issue',
  extra_charge_on_return: 'Extra charge on return',
  vehicle_damage: 'Vehicle damage',
  vehicle_break_in: 'Vehicle break-in',
  vehicle_theft: 'Vehicle theft',
  lost_property: 'Lost property',
  general_question: 'General question',
  account_access: 'Account access',
  feedback: 'Feedback',
  unclassifiable: 'Unclassifiable',
  spam: 'Spam',
}

export const INTENT_LABELS: Record<Intent, string> = {
  get_information: 'Wants information',
  get_status: 'Wants a status update',
  change_booking: 'Wants to change a booking',
  cancel: 'Wants to cancel',
  get_refund: 'Wants a refund',
  report_problem: 'Reports a problem',
  complain: 'Complaint',
  get_document: 'Wants a document',
  none: 'No request',
}

export const SENTIMENT_LABELS: Record<Sentiment, string> = {
  positive: 'Positive',
  neutral: 'Neutral',
  negative: 'Negative',
  very_negative: 'Very negative',
}

export const PRIORITY_LABELS: Record<Priority, string> = {
  urgent: 'Urgent',
  high: 'High',
  normal: 'Normal',
  low: 'Low',
}

/** Icons for the channels, next to their labels (never instead of them). */
export const CHANNEL_ICONS: Record<Channel, string> = {
  email: 'i-lucide-mail',
  web_form: 'i-lucide-globe',
  chat: 'i-lucide-message-circle',
}

export const CHANNEL_LABELS: Record<Channel, string> = {
  email: 'Email',
  web_form: 'Web form',
  chat: 'Chat',
}

export const DATE_ROLE_LABELS: Record<DateRole, string> = {
  start: 'Start',
  end: 'End',
  travel: 'Travel',
  other: 'Other',
}

/** Trust labels shown next to each area of the workspace (docs/architecture/grounding.md). */
export const TICKET_STATUS_LABELS: Record<TicketStatus, string> = {
  new: 'Not analysed',
  analysed: 'Analysed',
}

/** Where an inbox priority comes from (docs/api/tickets-inbox.md). */
export const PRIORITY_SOURCE_LABELS: Record<InboxPriority['source'], string> = {
  llm: 'AI-suggested',
  rules: 'Final',
}

export const SOURCE_LABELS: Record<InformationSource, string> = {
  ticket: 'From the ticket',
  llm: 'AI-generated',
  business_api: 'Verified',
  policy_retrieval: 'Policy',
  rules: 'Rules',
}

/** Formats an ISO 8601 date-time for display, in the agent's locale and time zone. */
export function formatDateTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}
