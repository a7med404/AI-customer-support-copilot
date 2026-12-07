import type { AnalyzeTicketRequest, AnalyzeTicketResponse } from '~~/types/aliases'
import type { AnalysisUiError } from '~/utils/api-errors'

/**
 * Calls `POST /api/v1/tickets/analyze` through the workspace's server proxy.
 * Returns the analysis, or `null` with `error` set. No presentation logic here.
 */
export function useTicketAnalysis() {
  const pending = ref(false)
  const error = ref<AnalysisUiError | null>(null)

  async function analyze(request: AnalyzeTicketRequest): Promise<AnalyzeTicketResponse | null> {
    pending.value = true
    error.value = null
    try {
      return await $fetch<AnalyzeTicketResponse>('/api/v1/tickets/analyze', {
        method: 'POST',
        body: request,
      })
    }
    catch (thrown) {
      error.value = toAnalysisError(thrown)
      return null
    }
    finally {
      pending.value = false
    }
  }

  return { analyze, pending, error }
}
