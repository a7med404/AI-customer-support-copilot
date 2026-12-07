"""In-memory ticket store (ADR 0013)."""

import threading
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from supportpilot.domain.errors import TicketNotFoundError, TicketStoreFullError
from supportpilot.domain.tickets import Ticket, TicketSubmission
from supportpilot.integrations.memory_ticket_store import MAX_TICKETS, InMemoryTicketStore

SUBMISSION = TicketSubmission(
    channel="chat", body="b", customer_email="a@example.com", received_at=datetime.now(UTC)
)


def ticket(ticket_id: str) -> Ticket:
    return Ticket(ticket_id, SUBMISSION, created_at=datetime.now(UTC))


def test_add_get_and_list() -> None:
    store = InMemoryTicketStore()
    first = ticket("t-1")
    store.add(first)
    store.add(ticket("t-2"))

    assert store.get("t-1") == first
    assert store.get("missing") is None
    assert {t.ticket_id for t in store.all()} == {"t-1", "t-2"}


def test_replace_keeps_the_newer_version() -> None:
    store = InMemoryTicketStore()
    original = ticket("t-1")
    store.add(original)
    newer = replace(original, created_at=datetime(2030, 1, 1, tzinfo=UTC))

    store.replace(newer)

    assert store.get("t-1") == newer


def test_replace_of_an_unknown_ticket_fails() -> None:
    with pytest.raises(TicketNotFoundError):
        InMemoryTicketStore().replace(ticket("nope"))


def test_an_id_is_stored_once() -> None:
    store = InMemoryTicketStore()
    store.add(ticket("t-1"))
    with pytest.raises(ValueError, match="already stored"):
        store.add(ticket("t-1"))


def test_the_store_is_capped() -> None:
    assert MAX_TICKETS == 1000
    store = InMemoryTicketStore(max_tickets=2)
    store.add(ticket("t-1"))
    store.add(ticket("t-2"))

    with pytest.raises(TicketStoreFullError):
        store.add(ticket("t-3"))


def test_concurrent_adds_never_pass_the_cap() -> None:
    store = InMemoryTicketStore(max_tickets=50)
    full: list[str] = []

    def add(n: int) -> None:
        try:
            store.add(ticket(f"t-{n}"))
        except TicketStoreFullError:
            full.append(f"t-{n}")

    threads = [threading.Thread(target=add, args=(n,)) for n in range(80)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(store.all()) == 50
    assert len(full) == 30
