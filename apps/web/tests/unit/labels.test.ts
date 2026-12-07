import { describe, expect, it } from 'vitest'
import {
  CATEGORY_LABELS,
  INTENT_LABELS,
  PRIORITY_LABELS,
  SENTIMENT_LABELS,
  SUBCATEGORY_LABELS,
  formatDateTime,
} from '~/utils/labels'

// Completeness is checked by the type checker (Record<Enum, string>); these check the content.
describe('display labels', () => {
  it.each([
    ['category', CATEGORY_LABELS, 9],
    ['subcategory', SUBCATEGORY_LABELS, 28],
    ['intent', INTENT_LABELS, 9],
    ['sentiment', SENTIMENT_LABELS, 4],
    ['priority', PRIORITY_LABELS, 4],
  ])('%s labels are complete, non-empty and distinct', (_name, labels, count) => {
    const values = Object.values(labels)
    expect(values).toHaveLength(count)
    expect(values.every(label => label.trim().length > 0)).toBe(true)
    expect(new Set(values).size).toBe(values.length)
  })
})

describe('formatDateTime', () => {
  it('formats in the local time zone (Europe/Amsterdam in tests)', () => {
    expect(formatDateTime('2026-12-06T07:42:00Z')).toBe('6 Dec 2026, 08:42')
  })

  it('returns unparseable input unchanged', () => {
    expect(formatDateTime('not a date')).toBe('not a date')
  })
})
