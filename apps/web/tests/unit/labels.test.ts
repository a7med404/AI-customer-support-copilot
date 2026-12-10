import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import {
  CATEGORY_LABELS,
  DECISION_ROW_LABELS,
  INTENT_LABELS,
  NEXT_ACTION_LABELS,
  PRIORITY_LABELS,
  RULE_LABELS,
  SENTIMENT_LABELS,
  SUBCATEGORY_LABELS,
  WARNING_TITLES,
  formatMoney,
  formatRecordTime,
} from '~/utils/labels'

// Completeness is checked by the type checker (Record<Enum, string>); these check the content.
describe('display labels', () => {
  it.each([
    ['category', CATEGORY_LABELS, 9],
    ['subcategory', SUBCATEGORY_LABELS, 28],
    ['intent', INTENT_LABELS, 9],
    ['sentiment', SENTIMENT_LABELS, 4],
    ['priority', PRIORITY_LABELS, 4],
    ['warning title', WARNING_TITLES, 10],
    ['next action', NEXT_ACTION_LABELS, 9],
    ['escalation rule', RULE_LABELS, 7],
    ['decision table row', DECISION_ROW_LABELS, 16],
  ])('%s labels are complete, non-empty and distinct', (_name, labels, count) => {
    const values = Object.values(labels)
    expect(values).toHaveLength(count)
    expect(values.every(label => label.trim().length > 0)).toBe(true)
    expect(new Set(values).size).toBe(values.length)
  })
})

describe('formatRecordTime', () => {
  it('keeps the time zone the API sent, and shows it', () => {
    expect(formatRecordTime('2026-12-12T07:00:00+01:00')).toBe('12 Dec 2026, 07:00\u00A0(UTC+01:00)')
    expect(formatRecordTime('2026-12-12T06:00:00Z')).toBe('12 Dec 2026, 06:00\u00A0(UTC)')
  })

  it('doesn\'t move a record\'s time into the agent\'s time zone (Europe/Amsterdam in tests)', () => {
    expect(formatRecordTime('2026-12-12T23:30:00-05:00')).toBe('12 Dec 2026, 23:30\u00A0(UTC-05:00)')
  })

  it('returns anything it can\'t read unchanged', () => {
    expect(formatRecordTime('2026-12-12')).toBe('2026-12-12')
  })
})

describe('formatMoney', () => {
  it('shows the amount exactly as sent, never as a float', () => {
    expect(formatMoney({ value: '89.00', currency: 'EUR' })).toBe('89.00 EUR')
  })
})

describe('decision labels', () => {
  const contract = readFileSync(join(__dirname, '..', '..', '..', '..', 'docs', 'api', 'tickets-analyze.md'), 'utf8')

  it('next-action labels are the contract\'s, value for value', () => {
    const table = contract.split('### `decision.next_action.action`')[1]!.split('###')[0]!
    const documented = Object.fromEntries(
      [...table.matchAll(/^\| `([a-z_]+)` \| ([^|]+?) \|/gm)].map(([, value, label]) => [value, label]),
    )
    expect(NEXT_ACTION_LABELS).toEqual(documented)
  })

  it('the approved rule names', () => {
    expect(RULE_LABELS.R7_unverified_booking_blocked).toBe('Booking status or access window uncertain')
    expect(RULE_LABELS.R6_legal_or_chargeback_threat).toBe('Possible legal or chargeback threat')
  })
})
