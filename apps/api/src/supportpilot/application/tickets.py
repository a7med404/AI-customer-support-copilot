"""Use cases for stored tickets (docs/api/tickets-inbox.md, ADR 0013).

Storing a ticket never analyses it; analysing is a separate, explicit step that runs the same
`analyze_ticket` pipeline as the stateless endpoint. A failed analysis stores nothing: the
ticket keeps its status and any earlier analysis.
"""

import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from supportpilot.application.analyze_ticket import analyze_ticket
from supportpilot.domain.errors import TicketNotFoundError
from supportpilot.domain.models import TicketText
from supportpilot.domain.ports import InterpretationProvider, TicketStore
from supportpilot.domain.taxonomy import TAXONOMY_VERSION
from supportpilot.domain.tickets import AnalysisRecord, Ticket, TicketSubmission, inbox_order


def record_analysis(
    text: TicketText,
    provider: InterpretationProvider,
    clock: Callable[[], float] = time.perf_counter,
) -> AnalysisRecord:
    """Analyses ticket text and returns the record the analyze contract describes.
    Provider errors propagate unchanged."""
    started = clock()
    analysis = analyze_ticket(text, provider, clock)
    return AnalysisRecord(
        analysis_id=str(uuid.uuid4()),
        interpretation=analysis.interpretation,
        warnings=tuple(analysis.warnings),
        model=analysis.model,
        prompt_version=analysis.prompt_version,
        taxonomy_version=TAXONOMY_VERSION,
        total_latency_ms=round((clock() - started) * 1000),
        llm_latency_ms=analysis.llm_latency_ms,
        usage=analysis.usage,
        estimated_cost_usd=analysis.estimated_cost_usd,
    )


def create_ticket(
    submission: TicketSubmission,
    store: TicketStore,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Ticket:
    ticket = Ticket(ticket_id=str(uuid.uuid4()), submission=submission, created_at=now())
    store.add(ticket)
    return ticket


def list_inbox(store: TicketStore) -> list[Ticket]:
    return inbox_order(store.all())


def get_ticket(store: TicketStore, ticket_id: str) -> Ticket:
    ticket = store.get(ticket_id)
    if ticket is None:
        raise TicketNotFoundError(ticket_id)
    return ticket


def analyse_stored_ticket(
    store: TicketStore, ticket_id: str, provider: InterpretationProvider
) -> Ticket:
    """Analyses a stored ticket's text and keeps the result as its latest analysis."""
    ticket = get_ticket(store, ticket_id)
    # The provider sees the ticket text only: no email, no booking reference field.
    analysis = record_analysis(ticket.submission.text, provider)
    updated = ticket.with_analysis(analysis)
    store.replace(updated)
    return updated
