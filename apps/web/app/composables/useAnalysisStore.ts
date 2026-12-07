import type { AnalyzeTicketRequest, AnalyzeTicketResponse } from '~~/types/aliases'

/** A submitted ticket and the analysis the backend returned for it. */
export interface TicketAnalysisRecord {
  ticket: AnalyzeTicketRequest
  response: AnalyzeTicketResponse
}

/**
 * Holds analyses in memory (Nuxt `useState`) so the analysis page can show a result the
 * submission page received, with only the `analysis_id` in the URL.
 *
 * Limitations, by design until analyses are stored by the backend:
 * - A page refresh, a new tab or a shared link loses the analysis; the analysis page then
 *   says so instead of showing anything made up.
 * - Nothing is written to browser storage, so customer data isn't kept on disk.
 */
export function useAnalysisStore() {
  const records = useState<Record<string, TicketAnalysisRecord>>('ticket-analyses', () => ({}))

  function save(record: TicketAnalysisRecord): void {
    records.value = { ...records.value, [record.response.analysis_id]: record }
  }

  function get(analysisId: string): TicketAnalysisRecord | null {
    return records.value[analysisId] ?? null
  }

  return { save, get }
}
