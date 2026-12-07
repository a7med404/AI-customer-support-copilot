"""Mock business services over synthetic JSON fixtures (ADR 0005 D3, ADR 0014 D21).

    data/business/
    ├── car-parks.json     car parks: name, airport, operator, shuttle
    ├── bookings.json      bookings by reference; each record has a `note` on its scenario
    ├── payments.json      one payment record (with its charges) per booking that has one
    ├── refunds.json       refunds per booking
    └── simulations.json   keys for which a service times out or errors, for demos

`load_business_fixtures` reads and checks everything at once: every file against its shape,
unique booking IDs, references and transaction references, and every payment, refund and
simulation pointing at a booking that exists. A broken file stops startup with the problem
named, rather than failing one lookup later.

The services hold immutable records, so callers can't change the data or each other's results,
and the same key always gives the same answer. Fixture details (`note`, `car_park_id`) stay
here: callers only ever see domain records.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, TypeAdapter, ValidationError

from supportpilot.domain.business import (
    BookingRecord,
    BookingStatus,
    CarPark,
    PaymentRecord,
    RefundRecord,
)
from supportpilot.domain.errors import BusinessServiceUnavailable, InvalidLookupKey
from supportpilot.domain.models import BookingReference

_REFERENCE: TypeAdapter[str] = TypeAdapter(BookingReference)

Failure = Literal["timeout", "error"]


class BusinessFixtureError(Exception):
    """The fixture files are missing, malformed or inconsistent. The service refuses to start."""


class _File(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str


class _BookingEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booking_id: str
    reference: BookingReference
    status: BookingStatus
    car_park_id: str
    starts_at: datetime
    ends_at: datetime
    vehicle_registration: str
    customer_email: EmailStr
    note: str  # the scenario this booking exists for; never leaves this module


class _CarParks(_File):
    car_parks: list[CarPark]


class _Bookings(_File):
    bookings: list[_BookingEntry]


class _Payments(_File):
    payments: list[PaymentRecord]


class _Refunds(_File):
    refunds: list[RefundRecord]


class _Simulations(_File):
    booking_service: dict[str, Failure]  # by booking reference
    payment_service: dict[str, Failure]  # by booking ID
    refund_service: dict[str, Failure]  # by booking ID


@dataclass(frozen=True)
class BusinessFixtures:
    """The validated data set, indexed for lookups."""

    bookings: dict[str, BookingRecord]  # by reference
    payments: dict[str, PaymentRecord]  # by booking ID
    refunds: dict[str, tuple[RefundRecord, ...]]  # by booking ID, oldest first
    simulations: _Simulations = field(repr=False)


def load_business_fixtures(directory: Path) -> BusinessFixtures:
    car_parks = _read(directory / "car-parks.json", _CarParks).car_parks
    entries = _read(directory / "bookings.json", _Bookings).bookings
    payments = _read(directory / "payments.json", _Payments).payments
    refunds = _read(directory / "refunds.json", _Refunds).refunds
    simulations = _read(directory / "simulations.json", _Simulations)

    parks = _unique({park.id: park for park in car_parks}, len(car_parks), "car park id")
    _unique({e.booking_id: e for e in entries}, len(entries), "booking_id")
    _unique({e.reference: e for e in entries}, len(entries), "booking reference")

    bookings: dict[str, BookingRecord] = {}
    for entry in entries:
        if entry.car_park_id not in parks:
            raise BusinessFixtureError(f"{entry.reference}: unknown car park {entry.car_park_id}")
        try:
            record = BookingRecord(
                booking_id=entry.booking_id,
                reference=entry.reference,
                status=entry.status,
                car_park=parks[entry.car_park_id],
                starts_at=entry.starts_at,
                ends_at=entry.ends_at,
                vehicle_registration=entry.vehicle_registration,
                customer_email=entry.customer_email,
            )
        except ValidationError as error:
            raise BusinessFixtureError(f"{entry.reference}: {error}") from error
        bookings[entry.reference] = record

    booking_ids = {record.booking_id for record in bookings.values()}
    by_booking = _unique({p.booking_id: p for p in payments}, len(payments), "payment booking_id")
    transactions = [c.transaction_reference for p in payments for c in p.charges]
    _unique(dict.fromkeys(transactions), len(transactions), "transaction_reference")
    _unique({r.refund_reference: r for r in refunds}, len(refunds), "refund_reference")
    for owner in [*by_booking, *(r.booking_id for r in refunds)]:
        if owner not in booking_ids:
            raise BusinessFixtureError(f"A payment or refund points at unknown booking {owner}")
    for key in simulations.booking_service:
        if key not in bookings:
            raise BusinessFixtureError(f"simulations.json: unknown booking reference {key}")
    for key in [*simulations.payment_service, *simulations.refund_service]:
        if key not in booking_ids:
            raise BusinessFixtureError(f"simulations.json: unknown booking ID {key}")

    grouped: dict[str, list[RefundRecord]] = {}
    for refund in sorted(refunds, key=lambda r: r.requested_at):
        grouped.setdefault(refund.booking_id, []).append(refund)

    return BusinessFixtures(
        bookings=bookings,
        payments=by_booking,
        refunds={booking_id: tuple(items) for booking_id, items in grouped.items()},
        simulations=simulations,
    )


def _read[M: BaseModel](path: Path, model: type[M]) -> M:
    try:
        return model.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValidationError) as error:
        raise BusinessFixtureError(f"{path.name}: {error}") from error


def _unique(index: dict[str, Any], count: int, what: str) -> dict[str, Any]:
    if len(index) != count:
        raise BusinessFixtureError(f"Duplicate {what} in the business fixtures")
    return index


def _fail_if_simulated(service: str, failure: Failure | None) -> None:
    if failure is not None:
        raise BusinessServiceUnavailable(service, failure)


class FixtureBookingDirectory:
    """A `BookingDirectory` over the fixtures. Lookups are by booking reference only."""

    def __init__(self, fixtures: BusinessFixtures) -> None:
        self._fixtures = fixtures

    def find(self, reference: str) -> BookingRecord | None:
        try:
            _REFERENCE.validate_python(reference)
        except ValidationError:
            raise InvalidLookupKey(f"Not a booking reference: {reference!r}") from None
        _fail_if_simulated(
            "booking_service", self._fixtures.simulations.booking_service.get(reference)
        )
        return self._fixtures.bookings.get(reference)


class FixturePaymentLedger:
    """A `PaymentLedger` over the fixtures."""

    def __init__(self, fixtures: BusinessFixtures) -> None:
        self._fixtures = fixtures

    def payment_for(self, booking_id: str) -> PaymentRecord | None:
        _fail_if_simulated(
            "payment_service", self._fixtures.simulations.payment_service.get(booking_id)
        )
        return self._fixtures.payments.get(booking_id)


class FixtureRefundLedger:
    """A `RefundLedger` over the fixtures."""

    def __init__(self, fixtures: BusinessFixtures) -> None:
        self._fixtures = fixtures

    def refunds_for(self, booking_id: str) -> tuple[RefundRecord, ...]:
        _fail_if_simulated(
            "refund_service", self._fixtures.simulations.refund_service.get(booking_id)
        )
        return self._fixtures.refunds.get(booking_id, ())
