"""In-memory ticket store (ADR 0013). Demo-only: lost on restart, one process only.

A lock makes it safe for the concurrent requests of one process (FastAPI runs synchronous
endpoints in a thread pool).
"""

import threading
from typing import Protocol

from core.errors import TicketNotFoundError, TicketStoreFullError
from tickets.models import Ticket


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


MAX_TICKETS = 1000


class InMemoryTicketStore:
    """A `TicketStore` kept in a dictionary."""

    def __init__(self, max_tickets: int = MAX_TICKETS) -> None:
        self._max_tickets = max_tickets
        self._tickets: dict[str, Ticket] = {}
        self._lock = threading.Lock()

    def add(self, ticket: Ticket) -> None:
        with self._lock:
            if len(self._tickets) >= self._max_tickets:
                raise TicketStoreFullError(f"The store already holds {self._max_tickets} tickets.")
            if ticket.ticket_id in self._tickets:
                raise ValueError(f"Ticket {ticket.ticket_id} is already stored.")
            self._tickets[ticket.ticket_id] = ticket

    def get(self, ticket_id: str) -> Ticket | None:
        with self._lock:
            return self._tickets.get(ticket_id)

    def all(self) -> list[Ticket]:
        with self._lock:
            return list(self._tickets.values())

    def replace(self, ticket: Ticket) -> None:
        with self._lock:
            if ticket.ticket_id not in self._tickets:
                raise TicketNotFoundError(ticket.ticket_id)
            self._tickets[ticket.ticket_id] = ticket
