"""Booking records from the booking service, and what an agent may see of them
(docs/architecture/investigation.md, ADR 0014). Pure: no I/O. Payments and refunds have the
same two shapes, in `payments/models.py`.

Two shapes, kept apart on purpose:

- **Records** (`BookingRecord`) are what the service returns. They may hold data the agent
  mustn't see, such as the booking's own email address.
- **Contract data** (`BookingData`) is the `data` of a verified fact in the analyze response.
  It's built from a record by `booking_data`, which decides what leaves the backend (the
  booking email never does; only whether it matches).

Records are immutable (frozen models, tuples instead of lists), so no caller can change the
data a service holds.
"""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from core.value_types import BookingReference


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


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
