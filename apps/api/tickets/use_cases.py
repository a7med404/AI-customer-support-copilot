"""Use cases for stored tickets (docs/api/tickets-inbox.md, ADR 0013).

Storing a ticket never analyses it; analysing is a separate, explicit step that runs the same
pipeline as the stateless endpoint: the AI's interpretation (one LLM call), then the
investigation of that interpretation against the business services and policies (no LLM;
D19: investigation runs inside the analysis), then the decision made from both (deterministic
rules: final priority and next action; docs/architecture/decision-engine.md).

A failed interpretation or decision stores nothing: the ticket keeps its status and any
earlier analysis. A failing business service or policy library never fails the analysis; it
shows up in the investigation as an unknown with a warning, which the decision reads as
unknown.
"""

import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from core.errors import TicketNotFoundError
from core.taxonomy import TAXONOMY_VERSION
from decision.decide import decide
from decision.models import DecisionInput
from interpretation.analyze import analyze_ticket
from interpretation.provider_interface import InterpretationProvider
from investigation.investigate import BusinessServices, InvestigationInput, investigate
from policies.library import PolicyLibrary
from tickets.models import AnalysisRecord, Ticket, TicketSubmission, inbox_order
from tickets.store import TicketStore


def record_analysis(
    submission: TicketSubmission,
    provider: InterpretationProvider,
    services: BusinessServices,
    policies: PolicyLibrary,
    clock: Callable[[], float] = time.perf_counter,
) -> AnalysisRecord:
    """Analyses a submitted ticket and returns the record the analyze contract describes.

    The provider sees the ticket text only. Investigation then uses the interpretation the
    backend just produced and validated (never one supplied by a client), plus the submission's
    own booking reference, email and arrival time; the decision uses both. Provider errors
    and decision errors propagate unchanged."""
    started = clock()
    analysis = analyze_ticket(submission.text, provider, clock)
    found = investigate(
        InvestigationInput(
            ticket=submission.text,
            request_reference=submission.booking_reference,
            customer_email=submission.customer_email,
            received_at=submission.received_at,
            interpretation=analysis.interpretation,
        ),
        services,
        policies,
    )
    # Pure and deterministic; a failure here is a bug and propagates (500, nothing stored).
    decision = decide(
        DecisionInput(
            ticket=submission.text,
            received_at=submission.received_at,
            interpretation=analysis.interpretation,
            investigation=found,
        )
    )
    return AnalysisRecord(
        analysis_id=str(uuid.uuid4()),
        interpretation=analysis.interpretation,
        investigation=found,
        decision=decision,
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


def analyze_stored_ticket(
    store: TicketStore,
    ticket_id: str,
    provider: InterpretationProvider,
    services: BusinessServices,
    policies: PolicyLibrary,
) -> Ticket:
    """Analyses a stored ticket and keeps the result, investigation included, as its latest
    analysis."""
    ticket = get_ticket(store, ticket_id)
    analysis = record_analysis(ticket.submission, provider, services, policies)
    updated = ticket.with_analysis(analysis)
    store.replace(updated)
    return updated
