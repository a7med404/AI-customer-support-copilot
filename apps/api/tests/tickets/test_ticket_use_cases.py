"""Stored-ticket use cases (tickets/use_cases.py), with fake providers."""

from datetime import UTC, datetime
from typing import Any

import pytest

from core.errors import ProviderUnavailableError, TicketNotFoundError
from interpretation.models import RawInterpretation, TicketText
from interpretation.provider_interface import ProviderResult
from tests.support.investigation import POLICIES, business_services
from tickets.models import TicketStatus, TicketSubmission
from tickets.store import InMemoryTicketStore
from tickets.use_cases import analyze_stored_ticket, create_ticket, get_ticket, list_inbox

SERVICES = business_services()

SUBMISSION = TicketSubmission(
    channel="email",
    body="The shuttle hasn't come.",
    subject="Shuttle",
    customer_email="a@example.com",
    received_at=datetime(2026, 12, 7, 8, 0, tzinfo=UTC),
    booking_reference="PF-48213",
)


class Provider:
    def __init__(self, outputs: list[dict[str, Any] | Exception]) -> None:
        self.outputs = outputs
        self.seen: list[object] = []

    def interpret(self, ticket: TicketText) -> ProviderResult:
        self.seen.append(ticket)
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(output), model="m", prompt_version="p"
        )


def test_creating_a_ticket_stores_it_without_analysing() -> None:
    store = InMemoryTicketStore()
    provider = Provider([])

    ticket = create_ticket(SUBMISSION, store)

    assert ticket.status == TicketStatus.NEW
    assert get_ticket(store, ticket.ticket_id) == ticket
    assert provider.seen == []  # storing never calls the model


def test_analysing_stores_the_latest_analysis(valid_output: dict) -> None:
    store = InMemoryTicketStore()
    ticket = create_ticket(SUBMISSION, store)
    provider = Provider([valid_output])

    analysed = analyze_stored_ticket(store, ticket.ticket_id, provider, SERVICES, POLICIES)

    assert analysed.status == TicketStatus.ANALYSED
    assert get_ticket(store, ticket.ticket_id).latest_analysis == analysed.latest_analysis
    assert provider.seen == [TicketText(subject="Shuttle", body="The shuttle hasn't come.")]


def test_reanalysing_replaces_the_latest_analysis(valid_output: dict) -> None:
    store = InMemoryTicketStore()
    ticket = create_ticket(SUBMISSION, store)
    first = analyze_stored_ticket(
        store, ticket.ticket_id, Provider([valid_output]), SERVICES, POLICIES
    )
    second = analyze_stored_ticket(
        store, ticket.ticket_id, Provider([valid_output]), SERVICES, POLICIES
    )

    assert first.latest_analysis and second.latest_analysis
    assert second.latest_analysis.analysis_id != first.latest_analysis.analysis_id
    assert get_ticket(store, ticket.ticket_id).latest_analysis == second.latest_analysis


def test_a_failed_analysis_stores_nothing(valid_output: dict) -> None:
    store = InMemoryTicketStore()
    ticket = create_ticket(SUBMISSION, store)
    earlier = analyze_stored_ticket(
        store, ticket.ticket_id, Provider([valid_output]), SERVICES, POLICIES
    )

    with pytest.raises(ProviderUnavailableError):
        analyze_stored_ticket(
            store, ticket.ticket_id, Provider([ProviderUnavailableError("x")]), SERVICES, POLICIES
        )

    assert get_ticket(store, ticket.ticket_id) == earlier  # earlier analysis kept


def test_unknown_tickets_are_not_found() -> None:
    store = InMemoryTicketStore()
    with pytest.raises(TicketNotFoundError):
        get_ticket(store, "nope")
    with pytest.raises(TicketNotFoundError):
        analyze_stored_ticket(store, "nope", Provider([]), SERVICES, POLICIES)


def test_inbox_lists_every_stored_ticket() -> None:
    store = InMemoryTicketStore()
    created = [create_ticket(SUBMISSION, store) for _ in range(3)]

    assert {t.ticket_id for t in list_inbox(store)} == {t.ticket_id for t in created}
