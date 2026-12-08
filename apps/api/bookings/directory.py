"""The booking service interface (ADR 0014).

Business services answer for one key and either return what they hold, return "nothing" (None
or ()), or raise `BusinessServiceUnavailable`. None of them guesses, fills in defaults or
returns partial records. Implementations: in-process fixtures today (`bookings.fixtures`),
real clients later.
"""

from typing import Protocol

from bookings.models import BookingRecord


class BookingDirectory(Protocol):
    def find(self, reference: str) -> BookingRecord | None:
        """The booking with this reference (`PF-` and 5 digits), or None if there is none.
        Raises `InvalidLookupKey` for a malformed reference."""
        ...
