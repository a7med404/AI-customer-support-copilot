/**
 * Display labels for the API's enums. Presentation only: the values and their meaning are
 * defined by the backend (docs/product/ticket-taxonomy.md). `Record<Enum, string>` makes the
 * type checker fail if the backend adds a value without a label here.
 */
import type {
  BookingStatus,
  Category,
  Channel,
  ChargeStatus,
  ClaimField,
  ClaimOutcome,
  DateRole,
  FactReason,
  FactSource,
  FactStatus,
  InboxPriority,
  InformationSource,
  Intent,
  Money,
  NextAction,
  NextActionRuleId,
  PaymentMethod,
  PaymentStatus,
  Priority,
  ReferenceOrigin,
  RefundStatus,
  RuleId,
  Sentiment,
  Subcategory,
  TicketStatus,
  WarningCode,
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

// Investigation (docs/api/tickets-analyze.md#fact-status-values)

/** A fact's status, as a short badge. Only `verified` is ever presented as verified. */
export const FACT_STATUS_LABELS: Record<FactStatus, string> = {
  verified: 'Verified',
  not_found: 'No record',
  not_looked_up: 'Not looked up',
  unavailable: 'Unavailable',
}

/** Why a fact is unknown: always shown, so an unknown is never mistaken for "none". */
export const FACT_REASON_LABELS: Record<FactReason, string> = {
  no_booking_reference: 'The ticket has no booking reference to look up.',
  invalid_booking_reference: 'The booking reference in the ticket isn\'t valid, so it wasn\'t looked up.',
  booking_not_found: 'There\'s no booking with this reference to look it up with.',
  booking_not_verified: 'It needs a verified booking first.',
  service_timeout: 'The service didn\'t answer in time.',
  service_error: 'The service returned an error.',
}

export const FACT_SOURCE_LABELS: Record<FactSource, string> = {
  booking_service: 'Booking service',
  payment_service: 'Payment service',
  refund_service: 'Refund service',
}

/** Where a booking reference came from. It's a lookup key, never a fact by itself. */
export const REFERENCE_ORIGIN_LABELS: Record<ReferenceOrigin, string> = {
  request_field: 'entered with the ticket',
  extracted: 'read from the customer\'s message',
}

export const CLAIM_FIELD_LABELS: Record<ClaimField, string> = {
  booking_reference: 'Booking reference',
  amount: 'Amount',
  date: 'Date',
  car_park: 'Car park',
  licence_plate: 'Licence plate',
}

/** The backend's outcome of comparing a claim with the records; never computed here. */
export const CLAIM_OUTCOME_LABELS: Record<ClaimOutcome, string> = {
  matches: 'Matches the records',
  differs: 'Differs from the records',
  not_checkable: 'Can\'t be checked',
}

export const BOOKING_STATUS_LABELS: Record<BookingStatus, string> = {
  pending: 'Pending',
  confirmed: 'Confirmed',
  cancelled: 'Cancelled',
  completed: 'Completed',
}

export const PAYMENT_STATUS_LABELS: Record<PaymentStatus, string> = {
  paid: 'Paid',
  pending: 'Payment pending',
  failed: 'Payment failed',
}

export const CHARGE_STATUS_LABELS: Record<ChargeStatus, string> = {
  succeeded: 'Succeeded',
  failed: 'Failed',
  pending: 'Pending',
}

export const PAYMENT_METHOD_LABELS: Record<PaymentMethod, string> = {
  card: 'Card',
  ideal: 'iDEAL',
  paypal: 'PayPal',
}

export const REFUND_STATUS_LABELS: Record<RefundStatus, string> = {
  requested: 'Requested',
  approved: 'Approved',
  paid: 'Paid',
  rejected: 'Rejected',
}

/** A title for every warning; the backend's message gives the specifics. */
export const WARNING_TITLES: Record<WarningCode, string> = {
  booking_customer_mismatch: 'Booking belongs to a different email address',
  booking_reference_conflict: 'Two different booking references',
  invalid_entity_dropped: 'A detail couldn\'t be read',
  possible_prompt_injection: 'Message may try to instruct the AI',
  business_service_unavailable: 'Business records partly unavailable',
  low_retrieval_relevance: 'No matching policy found',
  multiple_booking_references: 'Several booking references in the message',
  claim_differs_from_records: 'Customer\'s claim differs from the records',
  business_data_inconsistent: 'Records disagree with each other',
  policy_retrieval_unavailable: 'Policies unavailable',
}

/** An amount exactly as the API sends it: a decimal string and a currency, never a float. */
export function formatMoney(money: Money): string {
  return `${money.value} ${money.currency}`
}

const ISO_WITH_OFFSET = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/

/**
 * Formats a booking time in the time zone the API sent it in, and says which: a car park's
 * times shouldn't silently move to the agent's time zone: "12 Dec 2026, 07:00 (UTC+01:00)".
 * Deterministic: the wall time is read from the string itself, so server and browser agree.
 */
export function formatRecordTime(iso: string): string {
  const match = ISO_WITH_OFFSET.exec(iso)
  if (!match) return iso
  const [, year, month, day, hour, minute, offset] = match
  const wallTime = new Date(Date.UTC(+year!, +month! - 1, +day!, +hour!, +minute!))
  const text = new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC',
  }).format(wallTime)
  // A non-breaking space keeps the zone with the time when the line wraps.
  return `${text}\u00A0(UTC${offset === 'Z' ? '' : offset})`
}


// Decision (docs/api/tickets-analyze.md#decision). Labels only: the backend decides.

/** The workspace labels from the contract's next-action table. A test checks they match it. */
export const NEXT_ACTION_LABELS: Record<NextAction, string> = {
  no_action_needed: 'No action needed',
  escalate_to_team_lead: 'Escalate to team lead',
  forward_to_claims: 'Forward to claims',
  request_booking_reference: 'Get or confirm a valid booking reference',
  check_booking_manually: 'Check booking manually',
  contact_car_park_operator: 'Contact car park operator',
  forward_to_finance: 'Forward to finance',
  request_more_details: 'Ask for more details',
  reply_with_information: 'Reply with information',
}

/** Display names of the escalation rules (docs/product/ticket-taxonomy.md#escalation-rules). */
export const RULE_LABELS: Record<RuleId, string> = {
  R1_active_booking_blocked: 'Active booking, customer blocked',
  R2_reported_vehicle_theft: 'Reported vehicle theft',
  R3_imminent_travel: 'Travel within 48 hours',
  R4_duplicate_charge_confirmed: 'Duplicate charge confirmed',
  R5_vehicle_damage_or_break_in: 'Vehicle damage or break-in',
  R6_legal_or_chargeback_threat: 'Possible legal or chargeback threat',
  R7_unverified_booking_blocked: 'Booking status or access window uncertain',
}

/** Readable names of the decision table's rows (docs/product/ticket-taxonomy.md#rows). */
export const DECISION_ROW_LABELS: Record<NextActionRuleId, string> = {
  spam: 'Spam',
  safety_incident: 'Damage, break-in or theft',
  blocked_no_reference: 'Blocked customer, booking reference unresolved',
  blocked_service_down: 'Blocked customer, booking service unavailable',
  blocked_active_booking: 'Blocked customer, active booking',
  blocked_booking_not_usable: 'Blocked customer, booking not usable',
  blocked_booking_times_unknown: 'Blocked customer, booking times inconsistent',
  legal_threat: 'Legal or chargeback threat',
  feedback: 'Feedback',
  blocked_outside_window: 'Blocked customer, booking not active now',
  lost_property: 'Lost property',
  booking_no_reference: 'Booking reference unresolved',
  booking_service_down: 'Booking service unavailable',
  payment_or_refund: 'Payment or refund problem',
  unclear: 'Unclear request',
  default: 'Answer from facts and policies',
}
