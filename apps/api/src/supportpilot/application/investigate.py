"""Use case: investigate an interpreted ticket with the business services (ADR 0014).

Order, from docs/architecture/investigation.md:

1. Choose the booking reference: request field, then the AI-extracted one (domain rule).
2. Booking lookup, if there's a valid reference.
3. Payment and refund lookups, only for a verified booking: they're keyed by its booking ID.
4. Claim checks and consistency checks over what was verified (domain rules).

Every outcome becomes a fact with its source, status and time, or a reason why there's none.
A failing service makes its fact `unavailable` and adds a warning; the other facts are kept.
Nothing here calls an LLM, retries a lookup, or fills in a missing value.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from supportpilot.domain.business import (
    BookingData,
    BookingRecord,
    PaymentData,
    RefundData,
    booking_data,
    payment_data,
    refund_data,
)
from supportpilot.domain.errors import BusinessServiceUnavailable
from supportpilot.domain.investigation import (
    Fact,
    FactReason,
    FactSource,
    FactStatus,
    Investigation,
    InvestigationWarning,
    InvestigationWarningCode,
    VerifiedFacts,
    check_claims,
    find_inconsistencies,
    select_reference,
)
from supportpilot.domain.models import Interpretation, TicketText
from supportpilot.domain.ports import BookingDirectory, PaymentLedger, RefundLedger

logger = logging.getLogger("supportpilot.investigation")


@dataclass(frozen=True)
class InvestigationInput:
    """Everything investigation may use, built by the application from the validated request
    and the validated interpretation. The LLM never builds or sees it."""

    ticket: TicketText  # for scanning references in the text
    request_reference: str | None  # the agent-entered form field (already validated)
    customer_email: str  # compared with the booking's email; never used to search
    received_at: datetime  # carried for the rules (after D1); lookups don't use it
    interpretation: Interpretation  # labels and normalised entities: the customer's claims


@dataclass(frozen=True)
class BusinessServices:
    bookings: BookingDirectory
    payments: PaymentLedger
    refunds: RefundLedger


def investigate(
    request: InvestigationInput,
    services: BusinessServices,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Investigation:
    choice = select_reference(
        request.request_reference,
        request.interpretation.entities.booking_reference,
        request.ticket,
    )
    warnings = list(choice.warnings)

    booking_record: BookingRecord | None = None
    if choice.used is None:
        assert choice.reason_if_none is not None
        booking: Fact[BookingData] = _not_looked_up(
            FactSource.BOOKING_SERVICE, choice.reason_if_none
        )
    else:
        booking, booking_record = _look_up_booking(
            choice.used.value, request.customer_email, services, now, warnings
        )

    if booking_record is None:
        # Payments and refunds are found by booking ID: without a verified booking there is
        # nothing to ask with (D20). Not "unavailable": nothing failed.
        reason = (
            FactReason.BOOKING_NOT_FOUND
            if booking.status == FactStatus.NOT_FOUND
            else FactReason.BOOKING_NOT_VERIFIED
        )
        payment: Fact[PaymentData] = _not_looked_up(FactSource.PAYMENT_SERVICE, reason)
        refund: Fact[RefundData] = _not_looked_up(FactSource.REFUND_SERVICE, reason)
    else:
        payment = _look_up_payment(booking_record.booking_id, services, now, warnings)
        refund = _look_up_refunds(booking_record.booking_id, services, now, warnings)

    facts = VerifiedFacts(
        booking_reference_used=choice.used, booking=booking, payment=payment, refund=refund
    )

    claims = check_claims(request.interpretation, facts)
    differing = [c for c in claims if c.outcome == "differs"]
    if differing:
        warnings.append(
            InvestigationWarning(
                code=InvestigationWarningCode.CLAIM_DIFFERS_FROM_RECORDS,
                message="The ticket and the records disagree on: "
                + ", ".join(dict.fromkeys(c.field.value.replace("_", " ") for c in differing))
                + ".",
            )
        )
    if problems := find_inconsistencies(facts):
        warnings.append(
            InvestigationWarning(
                code=InvestigationWarningCode.BUSINESS_DATA_INCONSISTENT,
                message=" ".join(problems),
            )
        )

    return Investigation(verified_facts=facts, claim_checks=claims, warnings=tuple(warnings))


def _look_up_booking(
    reference: str,
    customer_email: str,
    services: BusinessServices,
    now: Callable[[], datetime],
    warnings: list[InvestigationWarning],
) -> tuple[Fact[BookingData], BookingRecord | None]:
    try:
        record = services.bookings.find(reference)
    except BusinessServiceUnavailable as error:
        return _unavailable(FactSource.BOOKING_SERVICE, error, warnings), None
    if record is None:
        return Fact[BookingData](
            source=FactSource.BOOKING_SERVICE,
            status=FactStatus.NOT_FOUND,
            retrieved_at=now(),
        ), None

    data = booking_data(record, customer_email)
    if not data.customer_email_matches:
        warnings.append(
            InvestigationWarning(
                code=InvestigationWarningCode.BOOKING_CUSTOMER_MISMATCH,
                message=f"Booking {reference} belongs to a different email address than the "
                "ticket's sender. Check identity before sharing booking details.",
            )
        )
    fact = Fact[BookingData](
        source=FactSource.BOOKING_SERVICE,
        status=FactStatus.VERIFIED,
        retrieved_at=now(),
        data=data,
    )
    return fact, record


def _look_up_payment(
    booking_id: str,
    services: BusinessServices,
    now: Callable[[], datetime],
    warnings: list[InvestigationWarning],
) -> Fact[PaymentData]:
    try:
        record = services.payments.payment_for(booking_id)
    except BusinessServiceUnavailable as error:
        return _unavailable(FactSource.PAYMENT_SERVICE, error, warnings)
    if record is None:
        # The payment service answered: this booking has no payment record. A verified booking
        # says nothing about payment, so this stays "not found", never "unpaid" or "paid".
        return Fact[PaymentData](
            source=FactSource.PAYMENT_SERVICE,
            status=FactStatus.NOT_FOUND,
            retrieved_at=now(),
        )
    return Fact[PaymentData](
        source=FactSource.PAYMENT_SERVICE,
        status=FactStatus.VERIFIED,
        retrieved_at=now(),
        data=payment_data(record),
    )


def _look_up_refunds(
    booking_id: str,
    services: BusinessServices,
    now: Callable[[], datetime],
    warnings: list[InvestigationWarning],
) -> Fact[RefundData]:
    try:
        records = services.refunds.refunds_for(booking_id)
    except BusinessServiceUnavailable as error:
        return _unavailable(FactSource.REFUND_SERVICE, error, warnings)
    # An empty tuple is a verified answer: the refund service holds no refunds for it.
    return Fact[RefundData](
        source=FactSource.REFUND_SERVICE,
        status=FactStatus.VERIFIED,
        retrieved_at=now(),
        data=refund_data(records),
    )


def _not_looked_up(source: FactSource, reason: FactReason) -> Fact:
    return Fact(source=source, status=FactStatus.NOT_LOOKED_UP, reason=reason)


def _unavailable(
    source: FactSource, error: BusinessServiceUnavailable, warnings: list[InvestigationWarning]
) -> Fact:
    logger.warning("investigation: %s unavailable (%s)", source.value, error.kind)
    reason = FactReason.SERVICE_TIMEOUT if error.kind == "timeout" else FactReason.SERVICE_ERROR
    warnings.append(
        InvestigationWarning(
            code=InvestigationWarningCode.BUSINESS_SERVICE_UNAVAILABLE,
            message=f"The {source.value.replace('_', ' ')} is unavailable ({error.kind}); "
            "its information is unknown, not empty.",
        )
    )
    return Fact(source=source, status=FactStatus.UNAVAILABLE, reason=reason)
