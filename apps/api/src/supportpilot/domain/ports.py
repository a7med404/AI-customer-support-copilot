"""Interfaces the application layer depends on. Implementations live in other layers."""

from collections.abc import Iterable
from typing import TYPE_CHECKING, Protocol

from pydantic import BaseModel, ConfigDict

from supportpilot.domain.models import RawInterpretation, TicketText

if TYPE_CHECKING:  # tickets.py imports TokenUsage from here
    from supportpilot.domain.business import BookingRecord, PaymentRecord, RefundRecord
    from supportpilot.domain.policies import PolicyDocument, PolicyPassage
    from supportpilot.domain.taxonomy import Category
    from supportpilot.domain.tickets import Ticket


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


class TicketStore(Protocol):
    """Keeps tickets and their latest analysis (ADR 0013). Implementations must be safe for
    concurrent requests within one process."""

    def add(self, ticket: "Ticket") -> None:
        """Stores a new ticket. Raises `TicketStoreFullError` when the store is full."""
        ...

    def get(self, ticket_id: str) -> "Ticket | None": ...

    def all(self) -> "list[Ticket]": ...

    def replace(self, ticket: "Ticket") -> None:
        """Replaces a stored ticket (same ID) with a newer version of it."""
        ...


# Business services (ADR 0014). Each answers for one key and either returns what it holds,
# returns "nothing" (None or ()), or raises `BusinessServiceUnavailable`. None of them guesses,
# fills in defaults or returns partial records. Implementations: in-process fixtures today
# (`supportpilot.integrations.business_fixtures`), real clients later.


class BookingDirectory(Protocol):
    def find(self, reference: str) -> "BookingRecord | None":
        """The booking with this reference (`PF-` and 5 digits), or None if there is none.
        Raises `InvalidLookupKey` for a malformed reference."""
        ...


class PaymentLedger(Protocol):
    def payment_for(self, booking_id: str) -> "PaymentRecord | None":
        """All payment activity for a booking, or None if it has no payment record."""
        ...


class RefundLedger(Protocol):
    def refunds_for(self, booking_id: str) -> "tuple[RefundRecord, ...]":
        """The booking's refunds, oldest first; () when it has none."""
        ...


# Policy retrieval (docs/architecture/policy-retrieval.md). Read-only. Implementation today:
# Markdown documents searched in memory (`supportpilot.integrations.policy_library`); a
# database or embedding-backed search can replace it behind the same methods.


class PolicyLibrary(Protocol):
    @property
    def version(self) -> str:
        """A hash of the policy texts searched, so a result can record which texts it saw."""
        ...

    def get(self, policy_id: str) -> "PolicyDocument | None":
        """The document with this ID, or None."""
        ...

    def search(
        self, query: str, *, limit: int = 3, categories: "Iterable[Category] | None" = None
    ) -> "tuple[PolicyPassage, ...]":
        """The passages that best match the query, best first; () when none match.
        `categories` limits the search to documents tagged with one of them."""
        ...
