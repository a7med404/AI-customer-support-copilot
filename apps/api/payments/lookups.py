"""The payment and refund service interfaces (ADR 0014). Same rules as the booking service
(`bookings/lookup.py`): answer for one key, return nothing rather than guess, or raise
`BusinessServiceUnavailable`."""

from typing import Protocol

from payments.models import PaymentRecord, RefundRecord


class PaymentLookup(Protocol):
    def payment_for(self, booking_id: str) -> PaymentRecord | None:
        """All payment activity for a booking, or None if it has no payment record."""
        ...


class RefundLookup(Protocol):
    def refunds_for(self, booking_id: str) -> tuple[RefundRecord, ...]:
        """The booking's refunds, oldest first; () when it has none."""
        ...
