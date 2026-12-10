"""The next-action table (docs/product/ticket-taxonomy.md#rows): 16 rows, evaluated in order,
the first match wins. Rows are data; each reads the `Situation` and, for two rows only, which
rules fired (R1 for `blocked_active_booking`, R6 for `legal_threat` and its note).

Each row returns its action (fixed by `ROW_ACTIONS`), a reason and the evidence it matched on.
When R6 fired but a row before `legal_threat` wins, the reason carries the R6 note, so the
threat is never lost.
"""

from collections.abc import Callable
from dataclasses import dataclass

from bookings.models import BookingStatus
from core.taxonomy import Subcategory
from decision.explain import (
    ORIGIN_TEXT,
    booking_lookup_evidence,
    booking_record_evidence,
    label_evidence,
    policy_evidence,
    received_evidence,
)
from decision.models import (
    ROW_ACTIONS,
    ROWS_BEFORE_LEGAL_THREAT,
    Evidence,
    FiredRule,
    NextActionDecision,
    NextActionRuleId,
    RuleId,
)
from decision.situation import BookingSituation, Situation, Window
from investigation.models import FactReason, ReferenceOrigin

ID = NextActionRuleId
SAFETY = frozenset(
    {Subcategory.VEHICLE_DAMAGE, Subcategory.VEHICLE_BREAK_IN, Subcategory.VEHICLE_THEFT}
)
PAYMENT_OR_REFUND = frozenset(
    {
        Subcategory.DOUBLE_CHARGE,
        Subcategory.PAYMENT_FAILED,
        Subcategory.WRONG_AMOUNT,
        Subcategory.REFUND_REQUEST,
        Subcategory.REFUND_AMOUNT_DISPUTE,
        Subcategory.EXTRA_CHARGE_ON_RETURN,
    }
)
NOT_USABLE = frozenset({BookingStatus.PENDING, BookingStatus.CANCELLED, BookingStatus.COMPLETED})


@dataclass(frozen=True)
class Row:
    rule_id: NextActionRuleId
    applies: Callable[[Situation, frozenset[RuleId]], bool]
    reason: Callable[[Situation], str]
    evidence: Callable[[Situation], tuple[Evidence, ...]]


# Reasons for an unresolved reference (taxonomy: RR-01 … RR-04)


def unresolved_reference_reason(s: Situation) -> str:
    if s.booking == BookingSituation.NOT_FOUND:
        ref = s.reference_used
        assert ref is not None
        if ref.origin == ReferenceOrigin.REQUEST_FIELD:
            return (
                f"Booking reference {ref.value}, {ORIGIN_TEXT[ref.origin]}, doesn't match any "
                "booking. Check the entry against the customer's message before contacting the "
                "customer."
            )
        return (
            f"Booking reference {ref.value}, {ORIGIN_TEXT[ref.origin]}, doesn't match any "
            "booking. Ask the customer to check it and send the correct one."
        )
    if s.booking_fact.reason == FactReason.INVALID_BOOKING_REFERENCE:
        return (
            "The booking reference given isn't valid: booking references are PF- followed by "
            "5 digits. Ask the customer for the correct one."
        )
    return "No booking reference was given. Ask the customer for their booking reference."


def _confirmed(s: Situation) -> bool:
    return s.booking == BookingSituation.VERIFIED and s.booking_status == BookingStatus.CONFIRMED


def _subcategory(s: Situation) -> tuple[Evidence, ...]:
    return label_evidence(s, "subcategory")


def _legal_threat_reason(s: Situation) -> str:
    assert s.threat is not None  # the row only matches when R6 fired
    return f'Potential legal or chargeback threat: "{s.threat.sentence}"'


def _threat_evidence(s: Situation) -> tuple[Evidence, ...]:
    assert s.threat is not None
    return (Evidence(kind="ticket_text", path=s.threat.field, value=s.threat.sentence),)


ROWS: tuple[Row, ...] = (
    Row(ID.SPAM, lambda s, f: s.spam, lambda s: "Spam; nothing to resolve.", _subcategory),
    Row(
        ID.SAFETY_INCIDENT,
        lambda s, f: s.subcategory in SAFETY,
        lambda s: "Damage, break-in or theft goes to claims; a reported theft is not verified.",
        lambda s: label_evidence(s, "subcategory", "intent"),
    ),
    Row(
        ID.BLOCKED_NO_REFERENCE,
        lambda s, f: s.blocking and s.reference_unresolved,
        lambda s: (
            unresolved_reference_reason(s) + " Once the booking is verified, contact the operator."
        ),
        lambda s: _subcategory(s) + booking_lookup_evidence(s),
    ),
    Row(
        ID.BLOCKED_SERVICE_DOWN,
        lambda s, f: s.blocking and s.booking == BookingSituation.SERVICE_DOWN,
        lambda s: (
            "The booking service is unavailable; check the booking by hand, then contact "
            "the operator. Don't ask the customer again."
        ),
        lambda s: _subcategory(s) + booking_lookup_evidence(s),
    ),
    Row(
        ID.BLOCKED_ACTIVE_BOOKING,
        lambda s, f: s.blocking and RuleId.R1_ACTIVE_BOOKING_BLOCKED in f,
        lambda s: "The customer is blocked during an active booking; the operator can act on site.",
        lambda s: (
            _subcategory(s) + booking_record_evidence(s, "reference", "booking_status", "operator")
        ),
    ),
    Row(
        ID.BLOCKED_BOOKING_NOT_USABLE,
        lambda s, f: (
            s.blocking and s.booking == BookingSituation.VERIFIED and s.booking_status in NOT_USABLE
        ),
        lambda s: (
            f"The booking is {s.booking_status}, not confirmed, but the customer reports "
            "an access or return problem. Check with the operator before the customer is "
            "turned away."
        ),
        lambda s: (
            _subcategory(s) + booking_record_evidence(s, "reference", "booking_status", "operator")
        ),
    ),
    Row(
        ID.BLOCKED_BOOKING_TIMES_UNKNOWN,
        lambda s, f: s.blocking and _confirmed(s) and s.window == Window.UNKNOWN,
        lambda s: (
            "The booking is confirmed, but its times are inconsistent, so whether it's "
            "active is unknown. Check with the operator before the customer is turned away."
        ),
        lambda s: (
            _subcategory(s)
            + booking_record_evidence(s, "reference", "booking_status", "operator")
            + (Evidence(kind="finding", path="inconsistencies", value="booking_ends_before_start"),)
        ),
    ),
    Row(
        ID.LEGAL_THREAT,
        lambda s, f: RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT in f,
        _legal_threat_reason,
        _threat_evidence,
    ),
    Row(
        ID.FEEDBACK,
        lambda s, f: s.subcategory == Subcategory.FEEDBACK,
        lambda s: "Feedback; acknowledge it.",
        _subcategory,
    ),
    Row(
        ID.BLOCKED_OUTSIDE_WINDOW,
        lambda s, f: s.blocking and _confirmed(s) and s.window == Window.OUTSIDE,
        lambda s: (
            "The booking is confirmed but not active now; the booking details and "
            "policies answer the question."
        ),
        lambda s: (
            _subcategory(s)
            + booking_record_evidence(s, "reference", "booking_status", "starts_at", "ends_at")
            + (received_evidence(s),)
            + policy_evidence(s)
        ),
    ),
    Row(
        ID.LOST_PROPERTY,
        lambda s, f: s.subcategory == Subcategory.LOST_PROPERTY,
        lambda s: "The operator keeps lost property.",
        _subcategory,
    ),
    Row(
        ID.BOOKING_NO_REFERENCE,
        lambda s, f: s.booking_related and s.reference_unresolved,
        unresolved_reference_reason,
        lambda s: label_evidence(s, "category") + booking_lookup_evidence(s),
    ),
    Row(
        ID.BOOKING_SERVICE_DOWN,
        lambda s, f: s.booking_related and s.booking == BookingSituation.SERVICE_DOWN,
        lambda s: "The booking service is unavailable; check the booking by hand.",
        lambda s: label_evidence(s, "category") + booking_lookup_evidence(s),
    ),
    Row(
        ID.PAYMENT_OR_REFUND,
        lambda s, f: s.subcategory in PAYMENT_OR_REFUND,
        lambda s: "A payment or refund problem goes to finance.",
        _subcategory,
    ),
    Row(
        ID.UNCLEAR,
        lambda s, f: s.subcategory == Subcategory.UNCLASSIFIABLE,
        lambda s: "The request is unclear.",
        _subcategory,
    ),
    Row(
        ID.DEFAULT,
        lambda s, f: True,
        lambda s: "Verified facts and policies are enough to answer.",
        lambda s: label_evidence(s, "category", "subcategory") + policy_evidence(s),
    ),
)
assert [row.rule_id for row in ROWS] == list(NextActionRuleId), "rows must follow the table order"


def r6_note(s: Situation) -> str:
    assert s.threat is not None
    return (
        f' Potential legal or chargeback threat also detected ("{s.threat.sentence}"): '
        "inform the team lead."
    )


def choose_next_action(s: Situation, fired: tuple[FiredRule, ...]) -> NextActionDecision:
    """The first row that matches. `default` always does."""
    fired_ids = frozenset(rule.rule_id for rule in fired)
    row = next(row for row in ROWS if row.applies(s, fired_ids))
    reason = row.reason(s)
    noted = (
        RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT in fired_ids
        and row.rule_id in ROWS_BEFORE_LEGAL_THREAT
    )
    if noted:
        reason += r6_note(s)
    return NextActionDecision(
        action=ROW_ACTIONS[row.rule_id],
        rule_id=row.rule_id,
        reason=reason,
        r6_noted=noted,
        evidence=row.evidence(s),
    )
