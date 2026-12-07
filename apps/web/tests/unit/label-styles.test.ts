import { describe, expect, it } from 'vitest'

describe('label styles', () => {
  it('gives every priority its own colour and its own icon', () => {
    const styles = Object.values(PRIORITY_STYLES)
    expect(new Set(styles.map(s => s.color)).size).toBe(styles.length)
    expect(new Set(styles.map(s => s.icon)).size).toBe(styles.length) // not colour alone
  })

  it('keeps categories to five colour families, each category with its own icon', () => {
    const styles = Object.values(CATEGORY_STYLES)
    expect(new Set(styles.map(s => s.color)).size).toBeLessThanOrEqual(5)
    expect(new Set(styles.map(s => s.icon)).size).toBe(styles.length)
  })

  it('never colours sentiment: an angry customer is not an urgent ticket', () => {
    // Sentiment is shape only (an icon); it has no colour to confuse with priority.
    expect(Object.values(SENTIMENT_ICONS).every(icon => icon.startsWith('i-lucide-'))).toBe(true)
    expect(Object.keys(SENTIMENT_ICONS)).toEqual(['positive', 'neutral', 'negative', 'very_negative'])
  })
})
