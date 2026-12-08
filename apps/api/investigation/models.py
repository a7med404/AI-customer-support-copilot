"""Investigation results (docs/architecture/investigation.md, ADR 0014). No I/O: the rules that
produce them are in `investigation/rules.py`, and `investigation/investigate.py` calls the services.

Four kinds of information stay apart by type:

- **Verified facts** (`Fact` with status `verified`): only from the booking, payment and
  refund services, with the source and the time they answered.
- **Customer claims**: the request's booking reference and the entities the AI extracted.
  They stay in the interpretation; here they appear only as the `claimed` side of a
  `ClaimCheck`, never inside a fact.
- **LLM output**: the interpretation itself, untouched by investigation.
- **Unknowns**: every fact that isn't `verified`, each with a `reason`.

Using a claimed booking reference as a lookup key doesn't make it a fact: the reference only
becomes verified data inside `booking.data` when the booking service returns that booking.
"""

from datetime import datetime
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from bookings.models import BookingData
from core.value_types import BookingReference
from payments.models import PaymentData, RefundData


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Facts (docs/api/tickets-analyze.md#fact-status-values)


class FactStatus(StrEnum):
    VERIFIED = "verified"  # the source answered with a record
    NOT_FOUND = "not_found"  # the source answered: no record for this key
    NOT_LOOKED_UP = "not_looked_up"  # there was no valid key to ask with
    UNAVAILABLE = "unavailable"  # the source failed or timed out


class FactReason(StrEnum):
    NO_BOOKING_REFERENCE = "no_booking_reference"
    INVALID_BOOKING_REFERENCE = "invalid_booking_reference"
    BOOKING_NOT_FOUND = "booking_not_found"  # payment/refund: there's no booking to ask about
    BOOKING_NOT_VERIFIED = "booking_not_verified"  # payment/refund: booking not verified
    SERVICE_TIMEOUT = "service_timeout"
    SERVICE_ERROR = "service_error"


class FactSource(StrEnum):
    BOOKING_SERVICE = "booking_service"
    PAYMENT_SERVICE = "payment_service"
    REFUND_SERVICE = "refund_service"


class Fact[T: (BookingData, PaymentData, RefundData)](_Model):
    """One source's answer (docs/api/tickets-analyze.md#fact-status-values): `data` exists if
    and only if the fact is verified; `retrieved_at` whenever the source answered (verified or
    not_found); `reason` exactly when no answer came (not_looked_up or unavailable)."""

    source: FactSource
    status: FactStatus
    reason: FactReason | None = None
    retrieved_at: datetime | None = None
    data: T | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        verified = self.status == FactStatus.VERIFIED
        answered = self.status in (FactStatus.VERIFIED, FactStatus.NOT_FOUND)
        if verified != (self.data is not None):
            raise ValueError("data must be present exactly when the fact is verified")
        if answered == (self.reason is not None):
            raise ValueError("reason must be present exactly when the source gave no answer")
        if answered != (self.retrieved_at is not None):
            raise ValueError("retrieved_at must be present exactly when the source answered")
        return self


class ReferenceOrigin(StrEnum):
    REQUEST_FIELD = "request_field"  # entered by the agent in the form
    EXTRACTED = "extracted"  # read by the AI from the customer's text


class BookingReferenceUsed(_Model):
    """The lookup key, and where it came from. A key, not a fact."""

    value: BookingReference
    origin: ReferenceOrigin


class VerifiedFacts(_Model):
    source: Literal["business_api"] = "business_api"
    booking_reference_used: BookingReferenceUsed | None
    booking: Fact[BookingData]
    payment: Fact[PaymentData]
    refund: Fact[RefundData]

    @property
    def unknowns(self) -> list[Literal["booking", "payment", "refund"]]:
        facts = {"booking": self.booking, "payment": self.payment, "refund": self.refund}
        return [name for name, fact in facts.items() if fact.status != FactStatus.VERIFIED]  # type: ignore[misc]


# Claim checks (docs/api/tickets-analyze.md#claim-checks)


class ClaimField(StrEnum):
    BOOKING_REFERENCE = "booking_reference"
    AMOUNT = "amount"
    DATE = "date"
    CAR_PARK = "car_park"
    LICENCE_PLATE = "licence_plate"


class ClaimOutcome(StrEnum):
    MATCHES = "matches"
    DIFFERS = "differs"
    NOT_CHECKABLE = "not_checkable"  # nothing verified to compare with; never read as "differs"


class ClaimCheck(_Model):
    field: ClaimField
    claimed: str
    claimed_from: ReferenceOrigin
    verified: str | None
    outcome: ClaimOutcome
    reason: str


# Warnings. M3.4 folds these into the API's `WarningCode`; until then the analysis endpoint's
# schema is unchanged. Every value is in the analyze contract's warnings table (tested).


class InvestigationWarningCode(StrEnum):
    BOOKING_REFERENCE_CONFLICT = "booking_reference_conflict"
    MULTIPLE_BOOKING_REFERENCES = "multiple_booking_references"
    BOOKING_CUSTOMER_MISMATCH = "booking_customer_mismatch"
    BUSINESS_SERVICE_UNAVAILABLE = "business_service_unavailable"
    CLAIM_DIFFERS_FROM_RECORDS = "claim_differs_from_records"
    BUSINESS_DATA_INCONSISTENT = "business_data_inconsistent"


class InvestigationWarning(_Model):
    code: InvestigationWarningCode
    message: str


class Investigation(_Model):
    verified_facts: VerifiedFacts
    claim_checks: tuple[ClaimCheck, ...]
    warnings: tuple[InvestigationWarning, ...]
