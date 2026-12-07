"""Stored-ticket use cases (application layer), with fake providers."""

from datetime import UTC, datetime
from typing import Any

import pytest

from supportpilot.application.tickets import (
    analyse_stored_ticket,
    create_ticket,
    get_ticket,
    list_inbox,
)
from supportpilot.domain.errors import ProviderUnavailableError, TicketNotFoundError
from supportpilot.domain.models import RawInterpretation, TicketText
from supportpilot.domain.ports import ProviderResult
from supportpilot.domain.tickets import TicketStatus, TicketSubmission
from supportpilot.integrations.memory_ticket_store import InMemoryTicketStore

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

    analysed = analyse_stored_ticket(store, ticket.ticket_id, provider)

    assert analysed.status == TicketStatus.ANALYSED
    assert get_ticket(store, ticket.ticket_id).latest_analysis == analysed.latest_analysis
    assert provider.seen == [TicketText(subject="Shuttle", body="The shuttle hasn't come.")]


def test_reanalysing_replaces_the_latest_analysis(valid_output: dict) -> None:
    store = InMemoryTicketStore()
    ticket = create_ticket(SUBMISSION, store)
    first = analyse_stored_ticket(store, ticket.ticket_id, Provider([valid_output]))
    second = analyse_stored_ticket(store, ticket.ticket_id, Provider([valid_output]))

    assert first.latest_analysis and second.latest_analysis
    assert second.latest_analysis.analysis_id != first.latest_analysis.analysis_id
    assert get_ticket(store, ticket.ticket_id).latest_analysis == second.latest_analysis


def test_a_failed_analysis_stores_nothing(valid_output: dict) -> None:
    store = InMemoryTicketStore()
    ticket = create_ticket(SUBMISSION, store)
    earlier = analyse_stored_ticket(store, ticket.ticket_id, Provider([valid_output]))

    with pytest.raises(ProviderUnavailableError):
        analyse_stored_ticket(store, ticket.ticket_id, Provider([ProviderUnavailableError("x")]))

    assert get_ticket(store, ticket.ticket_id) == earlier  # earlier analysis kept


def test_unknown_tickets_are_not_found() -> None:
    store = InMemoryTicketStore()
    with pytest.raises(TicketNotFoundError):
        get_ticket(store, "nope")
    with pytest.raises(TicketNotFoundError):
        analyse_stored_ticket(store, "nope", Provider([]))


def test_inbox_lists_every_stored_ticket() -> None:
    store = InMemoryTicketStore()
    created = [create_ticket(SUBMISSION, store) for _ in range(3)]

    assert {t.ticket_id for t in list_inbox(store)} == {t.ticket_id for t in created}
