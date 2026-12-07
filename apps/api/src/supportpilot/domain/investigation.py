"""Investigation results and the pure rules behind them (docs/architecture/investigation.md,
ADR 0014). No I/O: the application layer calls the services and hands their answers here.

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

import re
from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from supportpilot.domain.business import (
    BookingData,
    BookingStatus,
    ChargeStatus,
    PaymentData,
    RefundData,
    RefundStatus,
)
from supportpilot.domain.interpretation import canonical_booking_reference
from supportpilot.domain.models import BookingReference, Interpretation, TicketText
from supportpilot.domain.taxonomy import DateRole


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


# Reference selection


_REFERENCE_LIKE = re.compile(r"\bpf[-\s]?[0-9]+\b", re.IGNORECASE)


class ReferenceChoice(_Model):
    used: BookingReferenceUsed | None
    reason_if_none: FactReason | None  # no_booking_reference or invalid_booking_reference
    warnings: tuple[InvestigationWarning, ...]


def select_reference(
    request_reference: str | None, extracted_reference: str | None, ticket: TicketText
) -> ReferenceChoice:
    """Which booking reference to look up, by the design's order: the request field first,
    then the AI-extracted one. The ticket text is scanned (deterministically) for
    reference-like tokens, to tell "no reference" from "only invalid ones" and to notice
    tickets that mention several bookings. Never searches by email or name."""
    text = f"{ticket.subject or ''}\n{ticket.body}"
    mentioned = [match.group(0) for match in _REFERENCE_LIKE.finditer(text)]
    valid_in_text = _unique(r for m in mentioned if (r := canonical_booking_reference(m)))

    warnings: list[InvestigationWarning] = []
    if request_reference:
        used = BookingReferenceUsed(value=request_reference, origin=ReferenceOrigin.REQUEST_FIELD)
        others = [r for r in [extracted_reference, *valid_in_text] if r and r != request_reference]
        if extracted_reference and extracted_reference != request_reference:
            warnings.append(
                _warning(
                    InvestigationWarningCode.BOOKING_REFERENCE_CONFLICT,
                    f"The form says {request_reference} but the message mentions "
                    f"{extracted_reference}; {request_reference} was looked up.",
                )
            )
            others = [r for r in others if r != extracted_reference]
    elif extracted_reference:
        used = BookingReferenceUsed(value=extracted_reference, origin=ReferenceOrigin.EXTRACTED)
        others = [r for r in valid_in_text if r != extracted_reference]
    else:
        reason = (
            FactReason.INVALID_BOOKING_REFERENCE if mentioned else FactReason.NO_BOOKING_REFERENCE
        )
        return ReferenceChoice(used=None, reason_if_none=reason, warnings=())

    others = _unique(others)
    if others:
        warnings.append(
            _warning(
                InvestigationWarningCode.MULTIPLE_BOOKING_REFERENCES,
                f"The message also mentions {', '.join(others)}; only {used.value} was looked up.",
            )
        )
    return ReferenceChoice(used=used, reason_if_none=None, warnings=tuple(warnings))


# Claim checks


def check_claims(interpretation: Interpretation, facts: VerifiedFacts) -> tuple[ClaimCheck, ...]:
    """Compares what the ticket states with the verified records, exactly, field by field.
    Only claims that exist are checked; nothing is inferred."""
    checks: list[ClaimCheck] = []
    entities = interpretation.entities
    booking = facts.booking.data
    used = facts.booking_reference_used

    if used is not None:
        if facts.booking.status == FactStatus.VERIFIED:
            outcome, verified, reason = ClaimOutcome.MATCHES, used.value, "Booking found."
        elif facts.booking.status == FactStatus.NOT_FOUND:
            outcome, verified, reason = (
                ClaimOutcome.DIFFERS,
                None,
                "No booking with this reference.",
            )
        else:
            outcome, verified, reason = (
                ClaimOutcome.NOT_CHECKABLE,
                None,
                "The booking couldn't be looked up.",
            )
        checks.append(
            ClaimCheck(
                field=ClaimField.BOOKING_REFERENCE,
                claimed=used.value,
                claimed_from=used.origin,
                verified=verified,
                outcome=outcome,
                reason=reason,
            )
        )

    for amount in entities.amounts:
        checks.append(_check_amount(Decimal(amount.value), amount.currency, facts))
    for mentioned in entities.dates:
        checks.append(_check_date(mentioned.value, mentioned.role, booking))
    if entities.car_park:
        checks.append(_check_car_park(entities.car_park, booking))
    if entities.licence_plate:
        checks.append(_check_plate(entities.licence_plate, booking))
    return tuple(checks)


def _check_amount(value: Decimal, currency: str, facts: VerifiedFacts) -> ClaimCheck:
    claimed = f"{value} {currency}"
    payment, refund = facts.payment.data, facts.refund.data
    if payment is None and refund is None:
        return _claim(
            ClaimField.AMOUNT,
            claimed,
            None,
            ClaimOutcome.NOT_CHECKABLE,
            "No verified payment or refund to compare with.",
        )
    on_record = []
    if payment is not None:
        on_record.append(("the booking price", payment.booking_price))
        on_record += [("a charge", charge.amount) for charge in payment.charges]
    if refund is not None:
        on_record += [("a refund", r.amount) for r in refund.refunds]
    for label, money in on_record:
        if money.currency == currency and money.amount == value:
            return _claim(
                ClaimField.AMOUNT,
                claimed,
                f"{money.value} {money.currency}",
                ClaimOutcome.MATCHES,
                f"Equals {label}.",
            )
    reference = payment.booking_price if payment is not None else None
    return _claim(
        ClaimField.AMOUNT,
        claimed,
        f"{reference.value} {reference.currency}" if reference else None,
        ClaimOutcome.DIFFERS,
        "No price, charge or refund on record has this amount.",
    )


def _check_date(value: date, role: DateRole, booking: BookingData | None) -> ClaimCheck:
    claimed = value.isoformat()
    if booking is None:
        return _claim(
            ClaimField.DATE,
            claimed,
            None,
            ClaimOutcome.NOT_CHECKABLE,
            "No verified booking to compare with.",
        )
    start, end = booking.starts_at.date(), booking.ends_at.date()
    if role == DateRole.START:
        ok, verified = value == start, start.isoformat()
        reason = "Matches the booking's start." if ok else "Differs from the booking's start."
    elif role == DateRole.END:
        ok, verified = value == end, end.isoformat()
        reason = "Matches the booking's end." if ok else "Differs from the booking's end."
    else:
        ok, verified = start <= value <= end, f"{start} to {end}"
        reason = "Within the booking's dates." if ok else "Outside the booking's dates."
    outcome = ClaimOutcome.MATCHES if ok else ClaimOutcome.DIFFERS
    return _claim(ClaimField.DATE, claimed, verified, outcome, reason)


def _check_car_park(claimed: str, booking: BookingData | None) -> ClaimCheck:
    if booking is None:
        return _claim(
            ClaimField.CAR_PARK,
            claimed,
            None,
            ClaimOutcome.NOT_CHECKABLE,
            "No verified booking to compare with.",
        )
    words = set(re.findall(r"[a-z0-9]+", claimed.casefold()))
    names = set(
        re.findall(r"[a-z0-9]+", f"{booking.car_park.name} {booking.car_park.id}".casefold())
    )
    ok = bool(words) and words <= names
    return _claim(
        ClaimField.CAR_PARK,
        claimed,
        booking.car_park.name,
        ClaimOutcome.MATCHES if ok else ClaimOutcome.DIFFERS,
        "The booking is for this car park." if ok else "The booking is for another car park.",
    )


def _check_plate(claimed: str, booking: BookingData | None) -> ClaimCheck:
    if booking is None:
        return _claim(
            ClaimField.LICENCE_PLATE,
            claimed,
            None,
            ClaimOutcome.NOT_CHECKABLE,
            "No verified booking to compare with.",
        )
    ok = claimed == booking.vehicle_registration
    return _claim(
        ClaimField.LICENCE_PLATE,
        claimed,
        booking.vehicle_registration,
        ClaimOutcome.MATCHES if ok else ClaimOutcome.DIFFERS,
        "Matches the booked vehicle." if ok else "Differs from the booked vehicle.",
    )


def _claim(
    field: ClaimField, claimed: str, verified: str | None, outcome: ClaimOutcome, reason: str
) -> ClaimCheck:
    # Claimed values other than the booking reference come from the AI's reading of the text.
    return ClaimCheck(
        field=field,
        claimed=claimed,
        claimed_from=ReferenceOrigin.EXTRACTED,
        verified=verified,
        outcome=outcome,
        reason=reason,
    )


# Consistency between records


def find_inconsistencies(facts: VerifiedFacts) -> list[str]:
    """Where verified records disagree with each other. Reported, never reconciled: the
    records are shown as recorded. Two correct charges of the booking price (a double charge)
    are a business problem, not inconsistent data, so they aren't listed here."""
    booking, payment, refund = facts.booking.data, facts.payment.data, facts.refund.data
    problems: list[str] = []
    if payment is not None:
        price = payment.booking_price
        for charge in payment.charges:
            if charge.status != ChargeStatus.SUCCEEDED:
                continue
            if charge.amount.currency != price.currency or charge.amount.amount != price.amount:
                problems.append(
                    f"Charge {charge.transaction_reference} is {charge.amount.value} "
                    f"{charge.amount.currency}, but the booking price is {price.value} "
                    f"{price.currency}."
                )
    if refund is not None and payment is not None:
        charged = sum(
            (c.amount.amount for c in payment.charges if c.status == ChargeStatus.SUCCEEDED),
            Decimal(0),
        )
        refunded = sum(
            (r.amount.amount for r in refund.refunds if r.status == RefundStatus.PAID), Decimal(0)
        )
        if refunded > charged:
            problems.append(f"Refunds paid ({refunded}) exceed successful charges ({charged}).")
    if refund is not None and booking is not None:
        paid_out = [r for r in refund.refunds if r.status == RefundStatus.PAID]
        if paid_out and booking.booking_status not in (
            BookingStatus.CANCELLED,
            BookingStatus.COMPLETED,
        ):
            problems.append(f"A refund was paid on a booking that is {booking.booking_status}.")
    return problems


def _warning(code: InvestigationWarningCode, message: str) -> InvestigationWarning:
    return InvestigationWarning(code=code, message=message)


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))
