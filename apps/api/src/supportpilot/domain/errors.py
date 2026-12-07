"""Errors an interpretation provider may raise.

Each maps to one error code in the analyze contract (docs/api/tickets-analyze.md#errors);
the API layer does the mapping.
"""


class InterpretationError(Exception):
    """Base class for interpretation failures."""


class ProviderUnavailableError(InterpretationError):
    """The provider failed or timed out after its retries. Contract: 503 llm_unavailable."""


class InvalidProviderOutputError(InterpretationError):
    """The provider's output broke the output contract. Contract: 502 llm_invalid_output."""


class NoReplayRecordingError(InterpretationError):
    """Replay mode has no recording for this ticket. Contract: 422 no_replay_recording."""
