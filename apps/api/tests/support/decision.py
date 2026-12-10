"""Builders for decision tests: a consistent `Situation` from named variants, so rule and table
tests read like the taxonomy's test cases (docs/product/ticket-taxonomy.md)."""

from datetime import UTC, datetime
from typing import Literal

from bookings.models import BookingData
from core.taxonomy import SUBCATEGORIES, Priority, Subcategory
from decision.models import (
    RULE_LEVELS,
    Decision,
    FiredRule,
    NextActionDecision,
    PriorityDecision,
    RuleId,
)
from decision.situation import (
    BLOCKING_SUBCATEGORIES,
    BOOKING_RELATED_CATEGORIES,
    BookingSituation,
    ChargeConsistency,
    RefundComparison,
    Situation,
    Window,
)
from decision.threats import find_threat
from investigation.models import (
    BookingReferenceUsed,
    Fact,
    FactReason,
    FactSource,
    FactStatus,
    InconsistencyKind,
)
from payments.models import PaymentData

RECEIVED = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
CATEGORY_OF = {sub: cat for cat, subs in SUBCATEGORIES.items() for sub in subs}

BookingVariant = Literal[
    "no_reference",
    "malformed",
    "not_found_extracted",
    "not_found_request",
    "service_down",
    "pending",
    "cancelled",
    "completed",
    "confirmed_active",
    "confirmed_outside",
    "confirmed_unknown",
    "confirmed_soon",  # outside the R1 window, but starting within 48 h (R3)
]
BOOKING_VARIANTS: tuple[str, ...] = BookingVariant.__args__  # type: ignore[attr-defined]

PaymentVariant = Literal[
    "single",  # verified, consistent, one charge; refunds compared, consistent
    "double",  # verified, consistent, two charges; refunds compared, consistent
    "double_refund_unknown",  # two charges; refund record not verified
    "double_refunds_exceed",  # two charges; refunds_exceed_charges
    "double_mismatch",  # charge_amount_mismatch
    "not_found",
    "unavailable",
]
PAYMENT_VARIANTS: tuple[str, ...] = PaymentVariant.__args__  # type: ignore[attr-defined]


def booking_data(status: str, starts_at: datetime, ends_at: datetime) -> BookingData:
    return BookingData.model_validate(
        {
            "reference": "PF-48213",
            "booking_id": "bk_48213",
            "booking_status": status,
            "airport": "Amsterdam Schiphol",
            "car_park": {"id": "AMS-P3", "name": "ParkFly P3", "operator": "Polder Parking BV"},
            "starts_at": starts_at,
            "ends_at": ends_at,
            "shuttle_included": True,
            "vehicle_registration": "XK123B",
            "customer_email_matches": True,
        }
    )


def payment_data(charges: int) -> PaymentData:
    return PaymentData.model_validate(
        {
            "payment_status": "paid",
            "booking_price": {"value": "89.00", "currency": "EUR"},
            "successful_charges": charges,
            "charges": [
                {
                    "transaction_reference": f"tx_{n}",
                    "amount": {"value": "89.00", "currency": "EUR"},
                    "status": "succeeded",
                    "method": "card",
                    "created_at": "2026-12-03T14:02:11Z",
                }
                for n in range(charges)
            ],
        }
    )


def _booking(variant: str):
    """(situation, fact, reference, status, window, starts soon, inconsistencies)."""
    hours = lambda n: datetime.fromtimestamp(RECEIVED.timestamp() + n * 3600, UTC)  # noqa: E731
    ref = lambda origin: BookingReferenceUsed(value="PF-11111", origin=origin)  # noqa: E731
    src = FactSource.BOOKING_SERVICE
    if variant == "no_reference":
        fact = Fact(
            source=src, status=FactStatus.NOT_LOOKED_UP, reason=FactReason.NO_BOOKING_REFERENCE
        )
        return BookingSituation.MISSING_REFERENCE, fact, None, None, None, False, ()
    if variant == "malformed":
        fact = Fact(
            source=src, status=FactStatus.NOT_LOOKED_UP, reason=FactReason.INVALID_BOOKING_REFERENCE
        )
        return BookingSituation.MISSING_REFERENCE, fact, None, None, None, False, ()
    if variant.startswith("not_found"):
        fact = Fact(source=src, status=FactStatus.NOT_FOUND, retrieved_at=RECEIVED)
        origin = "extracted" if variant.endswith("extracted") else "request_field"
        return BookingSituation.NOT_FOUND, fact, ref(origin), None, None, False, ()
    if variant == "service_down":
        fact = Fact(source=src, status=FactStatus.UNAVAILABLE, reason=FactReason.SERVICE_TIMEOUT)
        return BookingSituation.SERVICE_DOWN, fact, ref("extracted"), None, None, False, ()

    status = "confirmed" if variant.startswith("confirmed") else variant
    starts, ends, window, soon, found = hours(-1), hours(48), Window.ACTIVE, False, ()
    if variant == "confirmed_outside":
        starts, ends, window = hours(24 * 10), hours(24 * 12), Window.OUTSIDE
    elif variant == "confirmed_soon":
        starts, ends, window, soon = hours(24), hours(48), Window.OUTSIDE, True
    elif variant == "confirmed_unknown":
        starts, ends, window = hours(1), hours(-24), Window.UNKNOWN
        found = (InconsistencyKind.BOOKING_ENDS_BEFORE_START,)
    if status != "confirmed":
        window = None
    data = booking_data(status, starts, ends)
    fact = Fact(source=src, status=FactStatus.VERIFIED, retrieved_at=RECEIVED, data=data)
    return (
        BookingSituation.VERIFIED,
        fact,
        ref("request_field"),
        data.booking_status,
        window,
        soon,
        found,
    )


def _payment(variant: str, booking_verified: bool):
    """(charges, fact, successful, refund comparison, inconsistencies)."""
    src = FactSource.PAYMENT_SERVICE
    if not booking_verified:
        fact = Fact(
            source=src, status=FactStatus.NOT_LOOKED_UP, reason=FactReason.BOOKING_NOT_VERIFIED
        )
        return ChargeConsistency.NOT_LOOKED_UP, fact, None, RefundComparison.NOT_EVALUATED, ()
    if variant == "not_found":
        fact = Fact(source=src, status=FactStatus.NOT_FOUND, retrieved_at=RECEIVED)
        return ChargeConsistency.NOT_FOUND, fact, None, RefundComparison.NOT_EVALUATED, ()
    if variant == "unavailable":
        fact = Fact(source=src, status=FactStatus.UNAVAILABLE, reason=FactReason.SERVICE_TIMEOUT)
        return ChargeConsistency.UNAVAILABLE, fact, None, RefundComparison.NOT_EVALUATED, ()
    count = 1 if variant == "single" else 2
    fact = Fact(
        source=src, status=FactStatus.VERIFIED, retrieved_at=RECEIVED, data=payment_data(count)
    )
    charges, refunds, found = ChargeConsistency.VERIFIED_CONSISTENT, RefundComparison.CONSISTENT, ()
    if variant == "double_refund_unknown":
        refunds = RefundComparison.NOT_EVALUATED
    elif variant == "double_refunds_exceed":
        refunds, found = RefundComparison.INCONSISTENT, (InconsistencyKind.REFUNDS_EXCEED_CHARGES,)
    elif variant == "double_mismatch":
        charges, found = (
            ChargeConsistency.VERIFIED_INCONSISTENT,
            (InconsistencyKind.CHARGE_AMOUNT_MISMATCH,),
        )
    return charges, fact, count, refunds, found


def make_situation(
    subcategory: str | Subcategory,
    *,
    intent: str = "report_problem",
    booking: str = "confirmed_active",
    payment: str = "single",
    text: str = "Please help.",
    policies: tuple[str, ...] = (),
) -> Situation:
    sub = Subcategory(subcategory)
    category = CATEGORY_OF[sub]
    b_sit, b_fact, ref, status, window, soon, b_found = _booking(booking)
    charges, p_fact, count, refunds, p_found = _payment(payment, b_sit == BookingSituation.VERIFIED)
    return Situation(
        category=category,
        subcategory=sub,
        intent=intent,
        spam=sub == Subcategory.SPAM,
        blocking=sub in BLOCKING_SUBCATEGORIES,
        booking_related=category in BOOKING_RELATED_CATEGORIES,
        booking=b_sit,
        booking_fact=b_fact,
        reference_used=ref,
        booking_status=status,
        window=window,
        starts_within_r3_window=soon,
        charges=charges,
        payment_fact=p_fact,
        successful_charges=count,
        refund_comparison=refunds,
        inconsistencies=frozenset(b_found + p_found),
        policy_passages=policies,
        threat=find_threat(None, text),
        received_at=RECEIVED,
    )


def decision_with_final(level: str) -> Decision:
    """A valid decision whose final priority is `level`, for tests about what uses the final
    priority (the inbox). `urgent` needs an urgent rule, so R2 fires for it."""
    final = Priority(level)
    rules = ()
    if final == Priority.URGENT:
        rules = (
            FiredRule(
                rule_id=RuleId.R2_REPORTED_VEHICLE_THEFT,
                raised_to=RULE_LEVELS[RuleId.R2_REPORTED_VEHICLE_THEFT],
                reason="Reported theft.",
                evidence=(),
            ),
        )
    return Decision(
        priority=PriorityDecision(
            final=final,
            ai_suggestion=final,
            ai_counted_as=Priority.HIGH if final == Priority.URGENT else final,
            rules_fired=rules,
        ),
        next_action=NextActionDecision(
            action="reply_with_information",
            rule_id="default",
            reason="Verified facts and policies are enough to answer.",
            r6_noted=False,
            evidence=(),
        ),
    )
