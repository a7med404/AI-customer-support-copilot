import { describe, expect, it } from 'vitest'
import { useApiAction } from '~/composables/useApiAction'

describe('useApiAction', () => {
  it('returns the result and toggles pending', async () => {
    const { run, pending, error } = useApiAction(async (n: number) => n * 2)

    const result = run(21)
    expect(pending.value).toBe(true)

    expect(await result).toBe(42)
    expect(pending.value).toBe(false)
    expect(error.value).toBeNull()
  })

  it('maps a failure by error code and returns null instead of throwing', async () => {
    const { run, error } = useApiAction(async () => {
      throw { data: { error: { code: 'ticket_not_found', message: 'x', request_id: 'r' } } }
    })

    expect(await run()).toBeNull()
    expect(error.value?.kind).toBe('ticket_not_found')
    expect(error.value?.retryable).toBe(false)
  })

  it('ignores a second call while one is running', async () => {
    let calls = 0
    let release!: () => void
    const { run } = useApiAction(() => {
      calls += 1
      return new Promise<string>((resolve) => {
        release = () => resolve('done')
      })
    })

    const first = run()
    expect(await run()).toBeNull()
    release()

    expect(await first).toBe('done')
    expect(calls).toBe(1)
  })
})
