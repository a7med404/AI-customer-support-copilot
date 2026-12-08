/**
 * Maps API failures to UI states by `error.code` (docs/api/tickets-analyze.md#errors and
 * tickets-inbox.md#errors), never by HTTP status alone: 422 means either `validation_error`
 * or `no_replay_recording`.
 *
 * Messages shown to the agent are the workspace's own. Backend messages are only used for
 * field-level validation, where the contract defines them.
 */
import type { ErrorResponse } from '~~/types/aliases'

export type AnalysisErrorKind =
  | 'invalid_input'
  | 'no_replay_recording'
  | 'invalid_model_output'
  | 'provider_unavailable'
  | 'backend_unreachable'
  | 'ticket_not_found'
  | 'ticket_store_full'
  | 'network'
  | 'unexpected'

export interface AnalysisUiError {
  kind: AnalysisErrorKind
  title: string
  message: string
  /** Validation messages by request field name, for display next to the form fields. */
  fieldErrors: Record<string, string>
  /** Whether trying again unchanged may succeed. */
  retryable: boolean
}

type ErrorState = Omit<AnalysisUiError, 'fieldErrors'>

const UNEXPECTED: ErrorState = {
  kind: 'unexpected',
  title: 'Something went wrong',
  message: 'SupportPilot couldn\'t analyse this ticket. Try again; if it keeps failing, contact support.',
  retryable: true,
}

const BY_CODE: Record<string, ErrorState> = {
  validation_error: {
    kind: 'invalid_input',
    title: 'Check the ticket details',
    message: 'Some fields need correcting before the ticket can be analysed.',
    retryable: false,
  },
  no_replay_recording: {
    kind: 'no_replay_recording',
    title: 'No recorded analysis for this ticket',
    message: 'SupportPilot is running in replay mode, which can only analyse tickets it has a '
      + 'recording for. Live analysis isn\'t available yet.',
    retryable: false,
  },
  llm_invalid_output: {
    kind: 'invalid_model_output',
    title: 'The analysis came back invalid',
    message: 'The analysis model returned a result SupportPilot couldn\'t use. Try again.',
    retryable: true,
  },
  llm_unavailable: {
    kind: 'provider_unavailable',
    title: 'Analysis is unavailable',
    message: 'The analysis model isn\'t responding. Try again in a moment.',
    retryable: true,
  },
  // Sent by the workspace's own proxy (server/api/v1/[...path].ts), not by the backend.
  backend_unreachable: {
    kind: 'backend_unreachable',
    title: 'Can\'t reach SupportPilot',
    message: 'The SupportPilot backend could not be reached. Try again in a moment.',
    retryable: true,
  },
  internal_error: UNEXPECTED,
  ticket_not_found: {
    kind: 'ticket_not_found',
    title: 'Ticket not found',
    message: 'This ticket doesn\'t exist. Tickets are kept in memory for now, so they disappear '
      + 'when the backend restarts.',
    retryable: false,
  },
  ticket_store_full: {
    kind: 'ticket_store_full',
    title: 'The inbox is full',
    message: 'SupportPilot holds at most 1,000 tickets until it has a database. Restart the '
      + 'backend to reset the inbox.',
    retryable: false,
  },
}

const NETWORK: ErrorState = {
  kind: 'network',
  title: 'Connection problem',
  message: 'The request didn\'t reach SupportPilot. Check your connection and try again.',
  retryable: true,
}

function isErrorResponse(value: unknown): value is ErrorResponse {
  const error = (value as { error?: { code?: unknown } } | null)?.error
  return typeof error?.code === 'string'
}

/** Turns anything thrown by `$fetch` into a UI error state. */
export function toAnalysisError(thrown: unknown): AnalysisUiError {
  const fetchError = thrown as { data?: unknown, response?: unknown } | null
  const body = fetchError?.data

  if (isErrorResponse(body)) {
    const state = BY_CODE[body.error.code] ?? UNEXPECTED
    const fieldErrors = Object.fromEntries(
      (body.error.fields ?? []).map(item => [item.field, item.message]),
    )
    if (state.kind === 'invalid_input' && Object.keys(fieldErrors).length === 0) {
      return { ...state, message: 'The ticket couldn\'t be read. Check the details and try again.', fieldErrors }
    }
    return { ...state, fieldErrors }
  }

  // A response without the contract's error body, or no response at all.
  return { ...(fetchError?.response ? UNEXPECTED : NETWORK), fieldErrors: {} }
}
