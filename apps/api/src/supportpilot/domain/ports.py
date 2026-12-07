"""Interfaces the application layer depends on. Implementations live in other layers."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from supportpilot.domain.models import RawInterpretation, TicketText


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


class InterpretationProvider(Protocol):
    """Interprets a ticket's text.

    Implementations (OpenAI, replay, test fakes) must:
    - see only the ticket text, never business data;
    - return output that meets the `RawInterpretation` contract, or raise
      `InvalidProviderOutputError`;
    - raise `ProviderUnavailableError` when they can't produce an answer.
    """

    def interpret(self, ticket: TicketText) -> ProviderResult: ...
