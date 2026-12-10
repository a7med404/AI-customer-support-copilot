"""Use case: investigate an interpreted ticket with the business services (ADR 0014).

Order, from docs/architecture/investigation.md:

1. Choose the booking reference: request field, then the AI-extracted one (domain rule).
2. Booking lookup, if there's a valid reference.
3. Payment and refund lookups, only for a verified booking: they're keyed by its booking ID.
4. Claim checks and consistency checks over what was verified (domain rules); the
   inconsistencies are kept as structured findings, and their warning is built from them.
5. Policy retrieval over the ticket text: the policies of the AI's category first, all policies
   if none of those match (docs/architecture/policy-retrieval.md).

Every outcome becomes a fact with its source, status and time, or a reason why there's none.
A failing service or policy library makes its part `unavailable` and adds a warning; the other
parts are kept. Each source is asked at most once per investigation. Nothing here calls an LLM,
retries a lookup, fills in a missing value or decides anything for the customer.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from bookings.lookup import BookingLookup
from bookings.models import BookingData, BookingRecord, booking_data
from core.errors import BusinessServiceUnavailable, PolicyRetrievalUnavailable
from core.taxonomy import Category
from interpretation.models import AnalysisWarning, Interpretation, TicketText, WarningCode
from investigation.models import (
    Fact,
    FactReason,
    FactSource,
    FactStatus,
    Investigation,
    PolicyEvidence,
    PolicySearchScope,
    PolicyStatus,
    VerifiedFacts,
)
from investigation.rules import check_claims, find_inconsistencies, select_reference
from payments.lookups import PaymentLookup, RefundLookup
from payments.models import PaymentData, RefundData, payment_data, refund_data
from policies.library import PolicyLibrary
from policies.models import PolicyPassage

logger = logging.getLogger("supportpilot.investigation")

POLICY_PASSAGES = 3
"""Passages returned at most (D9: top 3)."""

POLICY_MIN_SCORE = 0.0
"""A passage counts as relevant above this score. D9 makes it a setting tuned by evaluation; its
value isn't approved yet (D1), so for now any passage sharing a word with the ticket counts."""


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
    bookings: BookingLookup
    payments: PaymentLookup
    refunds: RefundLookup


def investigate(
    request: InvestigationInput,
    services: BusinessServices,
    policies: PolicyLibrary,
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
            AnalysisWarning(
                code=WarningCode.CLAIM_DIFFERS_FROM_RECORDS,
                message="The ticket and the records disagree on: "
                + ", ".join(dict.fromkeys(c.field.value.replace("_", " ") for c in differing))
                + ".",
            )
        )
    inconsistencies = find_inconsistencies(facts)
    if inconsistencies:
        # The warning is built from the structured findings, so the two can't disagree.
        warnings.append(
            AnalysisWarning(
                code=WarningCode.BUSINESS_DATA_INCONSISTENT,
                message=" ".join(finding.message for finding in inconsistencies),
            )
        )

    evidence = _retrieve_policies(
        request.ticket, request.interpretation.category, policies, warnings
    )
    return Investigation(
        verified_facts=facts,
        claim_checks=claims,
        policies=evidence,
        warnings=tuple(warnings),
        inconsistencies=inconsistencies,
    )


def _retrieve_policies(
    ticket: TicketText,
    category: Category,
    library: PolicyLibrary,
    warnings: list[AnalysisWarning],
) -> PolicyEvidence:
    """Relevant passages for the ticket's text. The AI's category only narrows where to look
    first; a wrong category falls back to all policies rather than hiding them."""
    query = f"{ticket.subject or ''}\n{ticket.body}"
    try:
        version = library.version
        scope = PolicySearchScope.TICKET_CATEGORY
        passages = _relevant(library.search(query, limit=POLICY_PASSAGES, categories=[category]))
        if not passages:
            scope = PolicySearchScope.ALL_POLICIES
            passages = _relevant(library.search(query, limit=POLICY_PASSAGES))
    except PolicyRetrievalUnavailable as error:
        logger.warning("investigation: policy retrieval unavailable (%s)", type(error).__name__)
        warnings.append(
            AnalysisWarning(
                code=WarningCode.POLICY_RETRIEVAL_UNAVAILABLE,
                message="The policy library is unavailable; relevant policies are unknown, "
                "not absent. Check the policies manually.",
            )
        )
        return PolicyEvidence(
            status=PolicyStatus.UNAVAILABLE, passages=(), searched=None, policy_version=None
        )

    if not passages:
        warnings.append(
            AnalysisWarning(
                code=WarningCode.LOW_RETRIEVAL_RELEVANCE,
                message="No policy section matched the ticket's words. Check the policies "
                "manually: the search matches words, not meaning.",
            )
        )
        return PolicyEvidence(
            status=PolicyStatus.NONE_RELEVANT,
            passages=(),
            searched=PolicySearchScope.ALL_POLICIES,
            policy_version=version,
        )
    return PolicyEvidence(
        status=PolicyStatus.RETRIEVED, passages=passages, searched=scope, policy_version=version
    )


def _relevant(passages: tuple[PolicyPassage, ...]) -> tuple[PolicyPassage, ...]:
    return tuple(p for p in passages if p.score > POLICY_MIN_SCORE)


def _look_up_booking(
    reference: str,
    customer_email: str,
    services: BusinessServices,
    now: Callable[[], datetime],
    warnings: list[AnalysisWarning],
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
            AnalysisWarning(
                code=WarningCode.BOOKING_CUSTOMER_MISMATCH,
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
    warnings: list[AnalysisWarning],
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
    warnings: list[AnalysisWarning],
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
    source: FactSource, error: BusinessServiceUnavailable, warnings: list[AnalysisWarning]
) -> Fact:
    logger.warning("investigation: %s unavailable (%s)", source.value, error.kind)
    reason = FactReason.SERVICE_TIMEOUT if error.kind == "timeout" else FactReason.SERVICE_ERROR
    warnings.append(
        AnalysisWarning(
            code=WarningCode.BUSINESS_SERVICE_UNAVAILABLE,
            message=f"The {source.value.replace('_', ' ')} is unavailable ({error.kind}); "
            "its information is unknown, not empty.",
        )
    )
    return Fact(source=source, status=FactStatus.UNAVAILABLE, reason=reason)
