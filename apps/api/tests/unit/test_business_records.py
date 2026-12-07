"""Business records and their contract data (docs/architecture/investigation.md §4.2)."""

from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from supportpilot.domain.business import (
    BookingRecord,
    BookingStatus,
    CarPark,
    Charge,
    PaymentRecord,
    PaymentStatus,
    booking_data,
    payment_data,
)

NOW = datetime(2026, 12, 7, 8, 0, tzinfo=UTC)
PARK = CarPark(id="AMS-P3", name="P3", airport="Schiphol", operator="Polder", shuttle=True)


def charge(status: str, value: str = "64.50") -> dict[str, Any]:
    return {
        "transaction_reference": f"tx_{status}_{value}",
        "amount": {"value": value, "currency": "EUR"},
        "status": status,
        "method": "card",
        "created_at": NOW,
    }


def payment(*statuses: str) -> PaymentRecord:
    return PaymentRecord.model_validate(
        {
            "booking_id": "bk_1",
            "booking_price": {"value": "64.50", "currency": "EUR"},
            "charges": [charge(s, f"{n}.00") for n, s in enumerate(statuses, start=1)],
        }
    )


@pytest.mark.parametrize(
    ("statuses", "expected", "successful"),
    [
        (["succeeded"], PaymentStatus.PAID, 1),
        (["succeeded", "succeeded"], PaymentStatus.PAID, 2),  # a double charge is still paid
        (["failed", "succeeded"], PaymentStatus.PAID, 1),  # a retry that worked
        (["pending"], PaymentStatus.PENDING, 0),
        (["failed", "pending"], PaymentStatus.PENDING, 0),
        (["failed", "failed"], PaymentStatus.FAILED, 0),
    ],
)
def test_payment_status_comes_from_the_charges(
    statuses: list[str], expected: PaymentStatus, successful: int
) -> None:
    record = payment(*statuses)
    assert record.payment_status == expected
    assert record.successful_charges == successful


def test_a_payment_record_has_at_least_one_charge() -> None:
    # "No payment at all" is the absence of a record, never an empty one.
    with pytest.raises(ValidationError):
        payment()


def test_records_are_immutable() -> None:
    record = payment("succeeded")
    with pytest.raises(ValidationError):
        record.booking_id = "bk_2"  # type: ignore[misc]
    assert isinstance(record.charges, tuple)  # no list to append to either


def booking(**changes: Any) -> BookingRecord:
    values = {
        "booking_id": "bk_1",
        "reference": "PF-48213",
        "status": "confirmed",
        "car_park": PARK,
        "starts_at": NOW,
        "ends_at": NOW,
        "vehicle_registration": "GH482K",
        "customer_email": "Sam.DeVries@example.com",
    }
    return BookingRecord.model_validate({**values, **changes})


def test_booking_times_need_a_time_zone() -> None:
    with pytest.raises(ValidationError, match="time zone"):
        booking(starts_at=datetime(2026, 12, 7, 8, 0))


def test_booking_data_never_contains_the_bookings_email() -> None:
    data = booking_data(booking(), sender_email="sam.devries@example.com")

    assert data.customer_email_matches is True  # case-insensitive
    assert "example.com" not in data.model_dump_json()
    assert booking_data(booking(), "someone@example.org").customer_email_matches is False


def test_booking_data_takes_place_details_from_the_car_park() -> None:
    data = booking_data(booking(), "x@example.com")

    assert (data.airport, data.shuttle_included) == ("Schiphol", True)
    assert data.car_park.model_dump() == {"id": "AMS-P3", "name": "P3", "operator": "Polder"}


def test_payment_does_not_depend_on_booking_status() -> None:
    # A confirmed booking with a failed payment is possible and stays visible as such.
    assert booking(status="confirmed").status == BookingStatus.CONFIRMED
    assert payment_data(payment("failed")).payment_status == PaymentStatus.FAILED


def test_payment_data_keeps_every_charge() -> None:
    data = payment_data(payment("failed", "succeeded"))
    assert [c.status for c in data.charges] == ["failed", "succeeded"]
    assert isinstance(data.charges[0], Charge)
