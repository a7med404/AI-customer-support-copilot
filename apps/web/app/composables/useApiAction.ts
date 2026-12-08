import type { AnalysisUiError } from '~/utils/api-errors'

/**
 * Wraps one API call with `pending` and `error` state. `run` returns the result, or `null`
 * with `error` set (mapped by `error.code`); it never throws, and ignores calls while one runs.
 */
export function useApiAction<Args extends unknown[], Result>(
  call: (...args: Args) => Promise<Result>,
) {
  const pending = ref(false)
  const error = ref<AnalysisUiError | null>(null)

  async function run(...args: Args): Promise<Result | null> {
    if (pending.value) return null
    pending.value = true
    error.value = null
    try {
      return await call(...args)
    }
    catch (thrown) {
      error.value = toAnalysisError(thrown)
      return null
    }
    finally {
      pending.value = false
    }
  }

  return { run, pending, error }
}
