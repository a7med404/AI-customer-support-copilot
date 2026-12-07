"""Errors an interpretation provider may raise.

Each maps to one error code in the analyze contract (docs/api/tickets-analyze.md#errors);
the API layer does the mapping.
"""


class InterpretationError(Exception):
    """Base class for interpretation failures.

    `attempts` is how many model calls were made before giving up, when the provider knows.
    """

    attempts: int | None = None


class ProviderUnavailableError(InterpretationError):
    """The provider failed or timed out after its retries. Contract: 503 llm_unavailable."""


class InvalidProviderOutputError(InterpretationError):
    """The provider's output broke the output contract. Contract: 502 llm_invalid_output.

    `kind` says how, for evaluation and diagnosis; every kind maps to the same contract error:
    `refusal` (the model declined), `truncated` (the response was cut off), `not_json` (the
    output isn't a JSON object), or `contract` (valid JSON that breaks the output contract).
    """

    def __init__(self, message: str, kind: str = "contract") -> None:
        super().__init__(message)
        self.kind = kind


class NoReplayRecordingError(InterpretationError):
    """Replay mode has no recording for this ticket. Contract: 422 no_replay_recording."""


class TicketNotFoundError(Exception):
    """No stored ticket has this ID. Contract: 404 ticket_not_found."""


class TicketStoreFullError(Exception):
    """The ticket store holds its maximum number of tickets. Contract: 409 ticket_store_full."""
