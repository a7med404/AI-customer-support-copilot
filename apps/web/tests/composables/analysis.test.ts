import { describe, expect, it } from 'vitest'
import { registerEndpoint } from '@nuxt/test-utils/runtime'
import type { H3Event } from 'h3'
import { useAnalysisStore } from '~/composables/useAnalysisStore'
import { useTicketAnalysis } from '~/composables/useTicketAnalysis'
import replay from '../fixtures/replay-responses.json'

const ANALYZE = '/api/v1/tickets/analyze'

function respondWith(status: number, body: unknown) {
  registerEndpoint(ANALYZE, {
    method: 'POST',
    handler: (event: H3Event) => {
      event.node.res.statusCode = status
      return body
    },
  })
}

describe('useTicketAnalysis', () => {
  it('returns the analysis and toggles pending', async () => {
    respondWith(200, replay.shuttle.response)
    const { analyze, pending, error } = useTicketAnalysis()

    const request = analyze(replay.shuttle.request as never)
    expect(pending.value).toBe(true)
    const response = await request

    expect(response).toEqual(replay.shuttle.response)
    expect(pending.value).toBe(false)
    expect(error.value).toBeNull()
  })

  it('returns null and sets a UI error from error.code', async () => {
    respondWith(422, { error: { code: 'no_replay_recording', message: 'x', request_id: 'r' } })
    const { analyze, pending, error } = useTicketAnalysis()

    const response = await analyze(replay.shuttle.request as never)

    expect(response).toBeNull()
    expect(pending.value).toBe(false)
    expect(error.value?.kind).toBe('no_replay_recording')
  })

  it('clears the previous error on a new attempt', async () => {
    respondWith(503, { error: { code: 'llm_unavailable', message: 'x', request_id: 'r' } })
    const { analyze, error } = useTicketAnalysis()
    await analyze(replay.shuttle.request as never)
    expect(error.value?.kind).toBe('provider_unavailable')

    respondWith(200, replay.shuttle.response)
    await analyze(replay.shuttle.request as never)
    expect(error.value).toBeNull()
  })
})

describe('useAnalysisStore', () => {
  it('stores and returns analyses by analysis_id', () => {
    const store = useAnalysisStore()
    const record = { ticket: replay.shuttle.request, response: replay.shuttle.response } as never as Parameters<typeof store.save>[0]

    store.save(record)

    expect(store.get(replay.shuttle.response.analysis_id)).toEqual(record)
    expect(store.get('unknown-id')).toBeNull()
  })

  it('is shared across components (same Nuxt state)', () => {
    useAnalysisStore().save({ ticket: replay.doubleCharge.request, response: replay.doubleCharge.response } as never)
    expect(useAnalysisStore().get(replay.doubleCharge.response.analysis_id)).not.toBeNull()
  })
})
