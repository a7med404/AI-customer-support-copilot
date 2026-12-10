"""The situation: what the rules read, derived once from an analysis
(docs/architecture/decision-engine.md, sections 3 and 5). No I/O, and no decisions: it only
classifies. Priority rules and the next-action table read the situation, never the raw facts.

Unknown is never negative: a booking the service couldn't answer is "service down", not "no
booking"; an unavailable payment is "unavailable", never "consistent"; booking times that
disagree make the window "unknown", never "outside". Each state keeps the facts and findings it
came from, so rules can cite them as evidence.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from bookings.models import BookingData, BookingStatus
from core.taxonomy import Category, Intent, Subcategory
from decision.models import DecisionInput, DecisionThresholds
from decision.threats import ThreatMatch, find_threat
from investigation.models import BookingReferenceUsed, Fact, FactStatus, InconsistencyKind
from payments.models import PaymentData
from policies.models import passage_id

BLOCKING_SUBCATEGORIES = frozenset(
    {
        Subcategory.CANNOT_FIND_CAR_PARK,
        Subcategory.SHUTTLE_NOT_ARRIVED,
        Subcategory.ENTRY_REFUSED,
        Subcategory.VEHICLE_NOT_READY,
        Subcategory.KEYS_ISSUE,
    }
)
BOOKING_RELATED_CATEGORIES = frozenset(
    {
        Category.BOOKING,
        Category.CANCELLATION,
        Category.REFUND,
        Category.PAYMENT,
        Category.ARRIVAL_ACCESS,
        Category.VEHICLE_RETURN,
    }
)


class BookingSituation(StrEnum):
    """What the booking lookup established. `MISSING_REFERENCE` and `NOT_FOUND` are different
    facts (no lookup vs. a lookup that found nothing) that D1 groups for the next action
    (`Situation.reference_unresolved`)."""

    MISSING_REFERENCE = "missing_reference"  # not_looked_up: no valid reference to look up
    # (none given, or a malformed one; the fact's `reason` says which)
    NOT_FOUND = "not_found"  # the service was asked with a reference and has no such booking
    SERVICE_DOWN = "service_down"  # booking unavailable: check by hand, never ask again
    VERIFIED = "verified"


class Window(StrEnum):
    """Where the ticket falls against a confirmed booking's active window."""

    ACTIVE = "active"  # starts_at − 3 h ≤ received_at ≤ ends_at + 3 h, both ends inclusive
    OUTSIDE = "outside"  # valid times, outside that range
    UNKNOWN = "unknown"  # the times can't be trusted (booking_ends_before_start)


class ChargeConsistency(StrEnum):
    """The charges, from the payment record alone."""

    NOT_LOOKED_UP = "not_looked_up"  # no verified booking to ask with
    NOT_FOUND = "not_found"  # the payment service answered: no payment record
    UNAVAILABLE = "unavailable"
    VERIFIED_CONSISTENT = "verified_consistent"  # no charge_amount_mismatch
    VERIFIED_INCONSISTENT = "verified_inconsistent"  # charge_amount_mismatch


class RefundComparison(StrEnum):
    """Paid refunds against successful charges."""

    NOT_EVALUATED = "not_evaluated"  # payment or refund not verified: unknown, never consistent
    CONSISTENT = "consistent"
    INCONSISTENT = "inconsistent"  # refunds_exceed_charges


@dataclass(frozen=True)
class Situation:
    # From the AI's labels
    category: Category
    subcategory: Subcategory
    intent: Intent
    spam: bool
    blocking: bool
    booking_related: bool
    # The booking
    booking: BookingSituation
    booking_fact: Fact[BookingData]  # provenance: source, status, reason, retrieved_at
    reference_used: BookingReferenceUsed | None  # the reference looked up and its origin
    # (request field or extracted); None when there was no valid one to look up
    booking_status: BookingStatus | None  # only when verified
    window: Window | None  # only for a verified, confirmed booking
    starts_within_r3_window: bool  # confirmed, valid times, received_at ≤ start ≤ +48 h
    # The payment
    charges: ChargeConsistency
    payment_fact: Fact[PaymentData]
    successful_charges: int | None  # only when the payment is verified
    refund_comparison: RefundComparison
    # Findings and the ticket text
    inconsistencies: frozenset[InconsistencyKind]
    policy_passages: tuple[str, ...]  # retrieved passage IDs, best first; () unless retrieved
    threat: ThreatMatch | None  # the R6 matcher's result; R6 itself also checks for spam
    received_at: datetime

    @property
    def reference_unresolved(self) -> bool:
        """The reference didn't lead to a booking: there was no valid one to look up, or the
        one looked up matches no booking. This is the taxonomy's "missing reference" group
        (D1). The problem is the reference, not the service: an outage (`SERVICE_DOWN`) is not
        included, because there the reference may be fine. Neither case is read as "the
        customer has no booking"."""
        return self.booking in (BookingSituation.MISSING_REFERENCE, BookingSituation.NOT_FOUND)


def derive(decision_input: DecisionInput, thresholds: DecisionThresholds) -> Situation:
    labels = decision_input.interpretation
    facts = decision_input.investigation.verified_facts
    found = frozenset(f.kind for f in decision_input.investigation.inconsistencies)
    received_at = _aware(decision_input.received_at, "received_at")

    booking = facts.booking.data
    confirmed = booking is not None and booking.booking_status == BookingStatus.CONFIRMED
    window = _window(booking, received_at, found, thresholds) if booking and confirmed else None
    starts_soon = (
        booking is not None
        and confirmed
        and window != Window.UNKNOWN
        and received_at <= booking.starts_at <= received_at + thresholds.r3_ahead
    )
    payment = facts.payment.data

    return Situation(
        category=labels.category,
        subcategory=labels.subcategory,
        intent=labels.intent,
        spam=labels.subcategory == Subcategory.SPAM,
        blocking=labels.subcategory in BLOCKING_SUBCATEGORIES,
        booking_related=labels.category in BOOKING_RELATED_CATEGORIES,
        booking=_booking_situation(facts.booking.status),
        booking_fact=facts.booking,
        reference_used=facts.booking_reference_used,
        booking_status=booking.booking_status if booking else None,
        window=window,
        starts_within_r3_window=starts_soon,
        charges=_charges(facts.payment.status, found),
        payment_fact=facts.payment,
        successful_charges=payment.successful_charges if payment else None,
        refund_comparison=_refund_comparison(facts.payment.status, facts.refund.status, found),
        inconsistencies=found,
        policy_passages=tuple(
            passage_id(p.policy_id, p.section_id)
            for p in decision_input.investigation.policies.passages
        ),
        threat=find_threat(decision_input.ticket.subject, decision_input.ticket.body),
        received_at=received_at,
    )


def _booking_situation(status: FactStatus) -> BookingSituation:
    if status == FactStatus.VERIFIED:
        return BookingSituation.VERIFIED
    if status == FactStatus.UNAVAILABLE:
        return BookingSituation.SERVICE_DOWN
    if status == FactStatus.NOT_FOUND:
        return BookingSituation.NOT_FOUND
    return BookingSituation.MISSING_REFERENCE  # not_looked_up


def _window(
    booking: BookingData,
    received_at: datetime,
    found: frozenset[InconsistencyKind],
    thresholds: DecisionThresholds,
) -> Window:
    """Instants, compared across offsets; both ends inclusive. Untrustworthy times come from
    investigation's finding (one source of truth), never from re-checking here."""
    if InconsistencyKind.BOOKING_ENDS_BEFORE_START in found:
        return Window.UNKNOWN
    starts_at = _aware(booking.starts_at, "starts_at")
    ends_at = _aware(booking.ends_at, "ends_at")
    opens, closes = starts_at - thresholds.r1_before_start, ends_at + thresholds.r1_after_end
    return Window.ACTIVE if opens <= received_at <= closes else Window.OUTSIDE


def _charges(status: FactStatus, found: frozenset[InconsistencyKind]) -> ChargeConsistency:
    if status == FactStatus.VERIFIED:
        if InconsistencyKind.CHARGE_AMOUNT_MISMATCH in found:
            return ChargeConsistency.VERIFIED_INCONSISTENT
        return ChargeConsistency.VERIFIED_CONSISTENT
    return {
        FactStatus.NOT_LOOKED_UP: ChargeConsistency.NOT_LOOKED_UP,
        FactStatus.NOT_FOUND: ChargeConsistency.NOT_FOUND,
        FactStatus.UNAVAILABLE: ChargeConsistency.UNAVAILABLE,
    }[status]


def _refund_comparison(
    payment: FactStatus, refund: FactStatus, found: frozenset[InconsistencyKind]
) -> RefundComparison:
    # Investigation compares refunds with charges only when both records are verified.
    if payment != FactStatus.VERIFIED or refund != FactStatus.VERIFIED:
        return RefundComparison.NOT_EVALUATED
    if InconsistencyKind.REFUNDS_EXCEED_CHARGES in found:
        return RefundComparison.INCONSISTENT
    return RefundComparison.CONSISTENT


def _aware(moment: datetime, name: str) -> datetime:
    """Times are compared as instants. A time without an offset is a bug upstream (the
    request schema and the booking model both reject one), so it's refused, never guessed."""
    if moment.utcoffset() is None:
        raise ValueError(f"{name} has no time zone offset")
    return moment
