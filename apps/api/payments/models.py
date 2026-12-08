"""Payment and refund records, and what an agent may see of them (docs/architecture/
investigation.md, ADR 0014). Pure: no I/O. Same two shapes as `bookings/models.py`: records
from the services, contract data for the analyze response. Payment is independent of booking
status: a confirmed booking says nothing about whether its payment succeeded."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from core.value_types import CurrencyCode, DecimalString


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Money(_Record):
    value: DecimalString  # e.g. "64.50"
    currency: CurrencyCode  # ISO 4217, e.g. "EUR"

    @property
    def amount(self) -> Decimal:
        return Decimal(self.value)


# Payments


class ChargeStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PENDING = "pending"


class PaymentMethod(StrEnum):
    CARD = "card"
    IDEAL = "ideal"
    PAYPAL = "paypal"


class PaymentStatus(StrEnum):
    PAID = "paid"  # at least one charge succeeded
    PENDING = "pending"  # nothing succeeded yet, at least one charge still pending
    FAILED = "failed"  # every charge failed


class Charge(_Record):
    transaction_reference: str
    amount: Money
    status: ChargeStatus
    method: PaymentMethod
    created_at: datetime


class PaymentRecord(_Record):
    """All payment activity for one booking. A booking with no payment at all has no record."""

    booking_id: str
    booking_price: Money
    charges: Annotated[tuple[Charge, ...], Field(min_length=1)]

    @property
    def successful_charges(self) -> int:
        return sum(charge.status == ChargeStatus.SUCCEEDED for charge in self.charges)

    @property
    def payment_status(self) -> PaymentStatus:
        """Derived from the charges only; the booking's status never enters into it."""
        statuses = {charge.status for charge in self.charges}
        if ChargeStatus.SUCCEEDED in statuses:
            return PaymentStatus.PAID
        if ChargeStatus.PENDING in statuses:
            return PaymentStatus.PENDING
        return PaymentStatus.FAILED


# Refunds


class RefundStatus(StrEnum):
    REQUESTED = "requested"
    APPROVED = "approved"
    PAID = "paid"
    REJECTED = "rejected"


class RefundRecord(_Record):
    booking_id: str
    refund_reference: str
    amount: Money
    status: RefundStatus
    requested_at: datetime
    paid_at: datetime | None = None


# Contract data: the `data` of a verified fact (docs/api/tickets-analyze.md#fact-status-values)


class PaymentData(_Record):
    payment_status: PaymentStatus
    booking_price: Money
    successful_charges: int
    charges: tuple[Charge, ...]


class RefundData(_Record):
    refunds: tuple[RefundRecord, ...]  # () is a verified fact: no refunds exist


def payment_data(record: PaymentRecord) -> PaymentData:
    return PaymentData(
        payment_status=record.payment_status,
        booking_price=record.booking_price,
        successful_charges=record.successful_charges,
        charges=record.charges,
    )


def refund_data(records: tuple[RefundRecord, ...]) -> RefundData:
    return RefundData(refunds=records)
