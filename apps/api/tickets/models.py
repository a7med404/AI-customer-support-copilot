"""Stored tickets for the inbox (docs/api/tickets-inbox.md, ADR 0013). Pure: no I/O.

A ticket is one inbound customer message (D14), as submitted, plus its latest analysis.
The inbox order and the preview are business rules, so they live here, not in the workspace.
"""

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from core.taxonomy import Priority
from decision.models import Decision
from interpretation.models import AnalysisWarning, Interpretation, TicketText
from interpretation.provider_interface import TokenUsage
from investigation.models import Investigation

PREVIEW_LENGTH = 160


class TicketStatus(StrEnum):
    NEW = "new"  # stored, not analysed yet
    ANALYSED = "analysed"  # has a latest analysis


@dataclass(frozen=True)
class TicketSubmission:
    """The customer's message and its details, as submitted (already validated by the API)."""

    channel: str
    body: str
    customer_email: str
    received_at: datetime
    subject: str | None = None
    external_id: str | None = None
    booking_reference: str | None = None

    @property
    def text(self) -> TicketText:
        """The only part an interpretation provider may see."""
        return TicketText(subject=self.subject, body=self.body)


@dataclass(frozen=True)
class AnalysisRecord:
    """One completed analysis, as returned by the analyze contract: the AI's interpretation, the
    investigation that followed it (facts, claim checks, policies) and the decision made from
    both (final priority, next action). The decision keeps its internal evidence; the API shows
    only the contract's fields."""

    analysis_id: str
    interpretation: Interpretation
    investigation: Investigation
    decision: Decision
    warnings: tuple[AnalysisWarning, ...]  # the interpretation's own; the investigation's are in it
    model: str
    prompt_version: str
    taxonomy_version: str
    total_latency_ms: int
    llm_latency_ms: int
    usage: TokenUsage | None = None
    estimated_cost_usd: str | None = None


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    submission: TicketSubmission
    created_at: datetime
    latest_analysis: AnalysisRecord | None = None

    @property
    def status(self) -> TicketStatus:
        return TicketStatus.ANALYSED if self.latest_analysis else TicketStatus.NEW

    def with_analysis(self, analysis: AnalysisRecord) -> "Ticket":
        return replace(self, latest_analysis=analysis)


def preview(body: str) -> str:
    """The first 160 characters, whitespace runs collapsed, with … when the body is longer."""
    text = " ".join(body.split())
    return text if len(text) <= PREVIEW_LENGTH else text[:PREVIEW_LENGTH] + "…"


_PRIORITY_RANK = {Priority.URGENT: 0, Priority.HIGH: 1, Priority.NORMAL: 2, Priority.LOW: 3}


def inbox_order(tickets: list[Ticket]) -> list[Ticket]:
    """The order agents should work in.

    1. New tickets first, oldest first: their urgency is unknown until they're analysed.
    2. Then analysed tickets by their final priority (the decision's, after the escalation
       rules; urgent first), oldest first within a priority.
    Ties fall back to when the ticket was stored, then its ID, so the order is stable.
    """

    def key(ticket: Ticket) -> tuple:
        analysis = ticket.latest_analysis
        rank = -1 if analysis is None else _PRIORITY_RANK[analysis.decision.priority.final]
        return (rank, ticket.submission.received_at, ticket.created_at, ticket.ticket_id)

    return sorted(tickets, key=key)
