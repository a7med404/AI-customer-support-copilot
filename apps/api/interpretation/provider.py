"""The interpretation provider interface and what a provider returns. Implementations live in
`providers/` (OpenAI, replay) and `evaluation/` (keyword baseline)."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from interpretation.models import RawInterpretation, TicketText


class TokenUsage(BaseModel):
    """Tokens the model reported for one call. Never estimated: absent when not reported."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input_tokens: int
    output_tokens: int
    total_tokens: int


class ProviderResult(BaseModel):
    """A provider's interpretation plus what produced it (recorded in the response's meta)."""

    model_config = ConfigDict(extra="forbid")

    interpretation: RawInterpretation
    model: str
    prompt_version: str
    usage: TokenUsage | None = None  # None: the provider makes no model call (replay, baseline)
    attempts: int = 1  # model calls it took, retries included
    estimated_cost_usd: str | None = None  # decimal string; None when no price is configured


class InterpretationProvider(Protocol):
    """Interprets a ticket's text.

    Implementations (OpenAI, replay, test fakes) must:
    - see only the ticket text, never business data;
    - return output that meets the `RawInterpretation` contract, or raise
      `InvalidProviderOutputError`;
    - raise `ProviderUnavailableError` when they can't produce an answer.
    """

    def interpret(self, ticket: TicketText) -> ProviderResult: ...
