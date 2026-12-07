/**
 * How labels look, so a ticket reads at a glance. Presentation only: the values and their
 * meaning come from the backend. Colour has two jobs, never more, and always comes with an
 * icon and the text label, so nothing depends on colour alone:
 *
 * - priority: severity (urgent red, high orange, normal blue, low grey);
 * - category: five families (bookings, money, at the car park, incidents, other).
 *
 * Intent and sentiment are shape only (icon, neutral badge). Sentiment is deliberately never
 * red: an angry customer isn't an urgent ticket (docs/product/ticket-taxonomy.md#sentiment).
 */
import type { BadgeProps } from '@nuxt/ui'
import type { Category, Intent, Priority, Sentiment } from '~~/types/aliases'

type BadgeColor = NonNullable<BadgeProps['color']>

export interface LabelStyle {
  color: BadgeColor
  icon: string
}

export const PRIORITY_STYLES: Record<Priority, LabelStyle> = {
  urgent: { color: 'error', icon: 'i-lucide-siren' },
  high: { color: 'warning', icon: 'i-lucide-arrow-up' },
  normal: { color: 'info', icon: 'i-lucide-equal' },
  low: { color: 'neutral', icon: 'i-lucide-arrow-down' },
}

export const CATEGORY_STYLES: Record<Category, LabelStyle> = {
  booking: { color: 'booking', icon: 'i-lucide-calendar-days' },
  cancellation: { color: 'booking', icon: 'i-lucide-calendar-x' },
  refund: { color: 'money', icon: 'i-lucide-undo-2' },
  payment: { color: 'money', icon: 'i-lucide-credit-card' },
  arrival_access: { color: 'onsite', icon: 'i-lucide-map-pin' },
  vehicle_return: { color: 'onsite', icon: 'i-lucide-car-front' },
  damage_incident: { color: 'incident', icon: 'i-lucide-shield-alert' },
  general: { color: 'neutral', icon: 'i-lucide-circle-help' },
  other: { color: 'neutral', icon: 'i-lucide-circle-dashed' },
}

export const INTENT_ICONS: Record<Intent, string> = {
  get_information: 'i-lucide-circle-help',
  get_status: 'i-lucide-search',
  change_booking: 'i-lucide-pencil',
  cancel: 'i-lucide-circle-x',
  get_refund: 'i-lucide-undo-2',
  report_problem: 'i-lucide-triangle-alert',
  complain: 'i-lucide-message-square-warning',
  get_document: 'i-lucide-file-text',
  none: 'i-lucide-minus',
}

export const SENTIMENT_ICONS: Record<Sentiment, string> = {
  positive: 'i-lucide-smile',
  neutral: 'i-lucide-meh',
  negative: 'i-lucide-frown',
  very_negative: 'i-lucide-angry',
}
