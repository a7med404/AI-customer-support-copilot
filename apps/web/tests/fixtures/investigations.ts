/**
 * Test data only: real analysis responses captured from the backend (synthetic tickets and
 * mock business services), one per investigation state the workspace must handle. Regenerate
 * them from the backend rather than editing them by hand.
 */
import type { AnalyzeTicketResponse } from '~~/types/aliases'
import captured from './investigation-responses.json'

export type Scenario = keyof typeof captured

export const scenarios = captured as unknown as Record<Scenario, AnalyzeTicketResponse>
