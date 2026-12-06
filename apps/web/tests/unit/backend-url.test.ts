import { describe, expect, it } from 'vitest'
import { backendUrl } from '~~/server/utils/backend-url'

describe('backendUrl', () => {
  it.each([
    ['http://127.0.0.1:8000', '/api/v1/health', 'http://127.0.0.1:8000/api/v1/health'],
    ['http://127.0.0.1:8000/', '/api/v1/health', 'http://127.0.0.1:8000/api/v1/health'],
    ['http://api:8000', '/api/v1/tickets?limit=5', 'http://api:8000/api/v1/tickets?limit=5'],
  ])('joins %s and %s', (base, path, expected) => {
    expect(backendUrl(base, path)).toBe(expected)
  })
})
