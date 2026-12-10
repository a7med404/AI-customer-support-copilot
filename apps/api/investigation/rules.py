"""The pure rules of an investigation: which booking reference to look up, how customer
claims compare with verified records, and which records disagree with each other
(docs/architecture/investigation.md). No I/O."""

import re
from collections.abc import Iterable
from datetime import UTC, date
from decimal import Decimal

from bookings.models import BookingData, BookingStatus
from core.taxonomy import DateRole
from interpretation.models import AnalysisWarning, Interpretation, TicketText, WarningCode
from interpretation.output_validation import canonical_booking_reference
from investigation.models import (
    BookingReferenceUsed,
    ClaimCheck,
    ClaimField,
    ClaimOutcome,
    FactReason,
    FactStatus,
    Inconsistency,
    InconsistencyKind,
    ReferenceOrigin,
    VerifiedFacts,
    _Model,
)
from payments.models import ChargeStatus, RefundStatus

# Reference selection


_REFERENCE_LIKE = re.compile(r"\bpf[-\s]?[0-9]+\b", re.IGNORECASE)


class ReferenceChoice(_Model):
    used: BookingReferenceUsed | None
    reason_if_none: FactReason | None  # no_booking_reference or invalid_booking_reference
    warnings: tuple[AnalysisWarning, ...]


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

    warnings: list[AnalysisWarning] = []
    if request_reference:
        used = BookingReferenceUsed(value=request_reference, origin=ReferenceOrigin.REQUEST_FIELD)
        others = [r for r in [extracted_reference, *valid_in_text] if r and r != request_reference]
        if extracted_reference and extracted_reference != request_reference:
            warnings.append(
                _warning(
                    WarningCode.BOOKING_REFERENCE_CONFLICT,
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
                WarningCode.MULTIPLE_BOOKING_REFERENCES,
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


_GENERIC_CAR_PARK_WORDS = frozenset({"the", "car", "park", "parking", "lot", "garage"})


def _check_car_park(claimed: str, booking: BookingData | None) -> ClaimCheck:
    if booking is None:
        return _claim(
            ClaimField.CAR_PARK,
            claimed,
            None,
            ClaimOutcome.NOT_CHECKABLE,
            "No verified booking to compare with.",
        )
    # Customers add generic words ("the P3 car park"); only the naming words are compared.
    words = set(re.findall(r"[a-z0-9]+", claimed.casefold())) - _GENERIC_CAR_PARK_WORDS
    if not words:
        return _claim(
            ClaimField.CAR_PARK,
            claimed,
            booking.car_park.name,
            ClaimOutcome.NOT_CHECKABLE,
            "The ticket doesn't name a specific car park.",
        )
    names = set(
        re.findall(r"[a-z0-9]+", f"{booking.car_park.name} {booking.car_park.id}".casefold())
    )
    ok = words <= names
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


def find_inconsistencies(facts: VerifiedFacts) -> tuple[Inconsistency, ...]:
    """Where verified records disagree, as structured findings (ADR 0020). Reported, never
    reconciled: the records are shown as recorded. Two correct charges of the booking price
    (a double charge) are a business problem, not inconsistent data, so they aren't listed here.

    Each check compares only records that are verified: a fact has `data` exactly when it is
    verified (the `Fact` model enforces it). A record that is unavailable or wasn't looked up
    is unknown, so its checks are skipped: never a finding, and never proof of consistency."""
    booking, payment, refund = facts.booking.data, facts.payment.data, facts.refund.data
    found: list[Inconsistency] = []
    if booking is not None and booking.ends_at < booking.starts_at:
        found.append(
            Inconsistency(
                kind=InconsistencyKind.BOOKING_ENDS_BEFORE_START,
                message=f"Booking {booking.reference} ends "
                f"({booking.ends_at.astimezone(UTC):%Y-%m-%d %H:%M} UTC) before it starts "
                f"({booking.starts_at.astimezone(UTC):%Y-%m-%d %H:%M} UTC).",
            )
        )
    if payment is not None:
        price = payment.booking_price
        for charge in payment.charges:
            if charge.status != ChargeStatus.SUCCEEDED:
                continue
            if charge.amount.currency != price.currency or charge.amount.amount != price.amount:
                found.append(
                    Inconsistency(
                        kind=InconsistencyKind.CHARGE_AMOUNT_MISMATCH,
                        message=f"Charge {charge.transaction_reference} is "
                        f"{charge.amount.value} {charge.amount.currency}, but the booking price "
                        f"is {price.value} {price.currency}.",
                    )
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
            found.append(
                Inconsistency(
                    kind=InconsistencyKind.REFUNDS_EXCEED_CHARGES,
                    message=f"Refunds paid ({refunded}) exceed successful charges ({charged}).",
                )
            )
    if refund is not None and booking is not None:
        paid_out = [r for r in refund.refunds if r.status == RefundStatus.PAID]
        if paid_out and booking.booking_status not in (
            BookingStatus.CANCELLED,
            BookingStatus.COMPLETED,
        ):
            found.append(
                Inconsistency(
                    kind=InconsistencyKind.REFUND_PAID_ON_UNFINISHED_BOOKING,
                    message=f"A refund was paid on a booking that is {booking.booking_status}.",
                )
            )
    return tuple(found)


def _warning(code: WarningCode, message: str) -> AnalysisWarning:
    return AnalysisWarning(code=code, message=message)


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))
