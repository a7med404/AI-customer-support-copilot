"""Business records from the booking, payment and refund services (docs/architecture/
investigation.md, ADR 0014). Pure: no I/O.

Two shapes, kept apart on purpose:

- **Records** (`BookingRecord`, `PaymentRecord`, `RefundRecord`) are what a service returns.
  They may hold data the agent mustn't see, such as the booking's own email address.
- **Contract data** (`BookingData`, `PaymentData`, `RefundData`) is the `data` of a verified fact
  in the analyze response. It's built from records by the pure functions at the bottom, which
  decide what leaves the backend (the booking email never does; only whether it matches).

Records are immutable (frozen models, tuples instead of lists), so no caller can change the
data a service holds. Payment is independent of booking status: a confirmed booking says
nothing about whether its payment succeeded.
"""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from supportpilot.domain.models import BookingReference, CurrencyCode, DecimalString


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Money(_Record):
    value: DecimalString  # e.g. "64.50"
    currency: CurrencyCode  # ISO 4217, e.g. "EUR"

    @property
    def amount(self) -> Decimal:
        return Decimal(self.value)


class CarPark(_Record):
    id: str
    name: str
    airport: str
    operator: str  # the parking provider
    shuttle: bool


# Bookings


class BookingStatus(StrEnum):
    PENDING = "pending"  # created, not yet confirmed
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"  # the stay is over


class BookingRecord(_Record):
    booking_id: str
    reference: BookingReference
    status: BookingStatus
    car_park: CarPark
    starts_at: datetime  # arrival at the car park
    ends_at: datetime  # collection
    vehicle_registration: str
    customer_email: EmailStr  # internal: compared with the ticket's sender, never returned

    @field_validator("starts_at", "ends_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("must include a time zone offset")
        return value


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


class CarParkData(_Record):
    id: str
    name: str
    operator: str


class BookingData(_Record):
    reference: BookingReference
    booking_id: str
    booking_status: BookingStatus
    airport: str
    car_park: CarParkData
    starts_at: datetime
    ends_at: datetime
    shuttle_included: bool
    vehicle_registration: str
    customer_email_matches: bool


class PaymentData(_Record):
    payment_status: PaymentStatus
    booking_price: Money
    successful_charges: int
    charges: tuple[Charge, ...]


class RefundData(_Record):
    refunds: tuple[RefundRecord, ...]  # () is a verified fact: no refunds exist


def booking_data(record: BookingRecord, sender_email: str) -> BookingData:
    """What the agent may see of a booking. The booking's email is reduced to whether it
    matches the ticket's sender (case-insensitive), so it never leaves the backend."""
    return BookingData(
        reference=record.reference,
        booking_id=record.booking_id,
        booking_status=record.status,
        airport=record.car_park.airport,
        car_park=CarParkData(
            id=record.car_park.id, name=record.car_park.name, operator=record.car_park.operator
        ),
        starts_at=record.starts_at,
        ends_at=record.ends_at,
        shuttle_included=record.car_park.shuttle,
        vehicle_registration=record.vehicle_registration,
        customer_email_matches=record.customer_email.casefold() == sender_email.casefold(),
    )


def payment_data(record: PaymentRecord) -> PaymentData:
    return PaymentData(
        payment_status=record.payment_status,
        booking_price=record.booking_price,
        successful_charges=record.successful_charges,
        charges=record.charges,
    )


def refund_data(records: tuple[RefundRecord, ...]) -> RefundData:
    return RefundData(refunds=records)
