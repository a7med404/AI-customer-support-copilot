import { describe, expect, it } from 'vitest'
import { toAnalysisError } from '~/utils/api-errors'

/** Shaped like what $fetch throws for an HTTP error with a JSON body. */
function httpError(status: number, code: string, fields?: { field: string, message: string }[]) {
  return {
    response: { status },
    data: { error: { code, message: 'backend message', request_id: 'r-1', ...(fields && { fields }) } },
  }
}

describe('toAnalysisError', () => {
  it.each([
    ['validation_error', 422, 'invalid_input', false],
    ['no_replay_recording', 422, 'no_replay_recording', false],
    ['llm_invalid_output', 502, 'invalid_model_output', true],
    ['llm_unavailable', 503, 'provider_unavailable', true],
    ['backend_unreachable', 502, 'backend_unreachable', true],
    ['internal_error', 500, 'unexpected', true],
  ])('maps %s to %s', (code, status, kind, retryable) => {
    const error = toAnalysisError(httpError(status, code))
    expect(error.kind).toBe(kind)
    expect(error.retryable).toBe(retryable)
    expect(error.title).toBeTruthy()
    expect(error.message).not.toContain('backend message') // our own wording
  })

  it('tells the two 422 codes apart by code, not status', () => {
    expect(toAnalysisError(httpError(422, 'validation_error')).kind).toBe('invalid_input')
    expect(toAnalysisError(httpError(422, 'no_replay_recording')).kind).toBe('no_replay_recording')
  })

  it('keeps the contract field messages by field name', () => {
    const error = toAnalysisError(httpError(422, 'validation_error', [
      { field: 'booking_reference', message: 'Must be PF- followed by 5 digits.' },
      { field: 'received_at', message: 'Must include a time zone offset.' },
    ]))
    expect(error.fieldErrors).toEqual({
      booking_reference: 'Must be PF- followed by 5 digits.',
      received_at: 'Must include a time zone offset.',
    })
  })

  it('explains a validation error with no fields (body couldn\'t be read)', () => {
    const error = toAnalysisError(httpError(422, 'validation_error', []))
    expect(error.kind).toBe('invalid_input')
    expect(error.fieldErrors).toEqual({})
    expect(error.message).toContain('couldn\'t be read')
  })

  it('treats an unknown code as unexpected', () => {
    expect(toAnalysisError(httpError(418, 'teapot')).kind).toBe('unexpected')
  })

  it('treats a response without the contract error body as unexpected', () => {
    expect(toAnalysisError({ response: { status: 500 }, data: '<html>Server error</html>' }).kind)
      .toBe('unexpected')
  })

  it('treats no response at all as a network problem', () => {
    expect(toAnalysisError(new TypeError('fetch failed')).kind).toBe('network')
    expect(toAnalysisError(undefined).kind).toBe('network')
  })
})
