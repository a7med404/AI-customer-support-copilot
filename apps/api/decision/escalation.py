"""Escalation rules R1–R7 (docs/product/ticket-taxonomy.md#escalation-rules, ADR 0019, 0020).

Rules are data: each reads only the `Situation` and either fires, with its reason and
evidence, or doesn't. They don't depend on each other's order. For spam, no rule is evaluated
at all (the spam guard), so the guarantee doesn't rest on spam's category.
"""

from collections.abc import Callable
from dataclasses import dataclass

from core.taxonomy import Category, Intent, Subcategory
from decision.explain import (
    booking_lookup_evidence,
    booking_record_evidence,
    label_evidence,
    received_evidence,
    utc,
    why_booking_is_unknown,
)
from decision.models import RULE_LEVELS, DecisionThresholds, Evidence, FiredRule, RuleId
from decision.situation import (
    BookingSituation,
    ChargeConsistency,
    RefundComparison,
    Situation,
    Window,
)


@dataclass(frozen=True)
class PriorityRule:
    rule_id: RuleId
    applies: Callable[[Situation, DecisionThresholds], FiredRule | None]


def _fired(rule_id: RuleId, reason: str, *evidence: Evidence) -> FiredRule:
    return FiredRule(
        rule_id=rule_id, raised_to=RULE_LEVELS[rule_id], reason=reason, evidence=evidence
    )


def _r1(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    if not (s.blocking and s.window == Window.ACTIVE):
        return None
    data = s.booking_fact.data
    assert data is not None
    return _fired(
        RuleId.R1_ACTIVE_BOOKING_BLOCKED,
        f"The customer reports {s.subcategory}, and booking {data.reference} is verified, "
        f"confirmed and active ({utc(data.starts_at)} to {utc(data.ends_at)}; "
        f"ticket received {utc(s.received_at)}).",
        *label_evidence(s, "subcategory"),
        *booking_record_evidence(s, "reference", "booking_status", "starts_at", "ends_at"),
        received_evidence(s),
        Evidence(
            kind="threshold",
            path="r1_window",
            value=f"{_hours(t.r1_before_start)} before start to "
            f"{_hours(t.r1_after_end)} after end, inclusive",
        ),
    )


def _r2(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    if not (s.subcategory == Subcategory.VEHICLE_THEFT and s.intent != Intent.GET_INFORMATION):
        return None
    return _fired(
        RuleId.R2_REPORTED_VEHICLE_THEFT,
        "The customer reports a vehicle theft (reported, not verified); escalated as a precaution.",
        *label_evidence(s, "subcategory", "intent"),
    )


def _r3(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    if not (s.category in (Category.BOOKING, Category.CANCELLATION) and s.starts_within_r3_window):
        return None
    data = s.booking_fact.data
    assert data is not None
    return _fired(
        RuleId.R3_IMMINENT_TRAVEL,
        f"Booking {data.reference} is verified and confirmed, and starts {utc(data.starts_at)}, "
        f"within {_hours(t.r3_ahead)} of the ticket ({utc(s.received_at)}).",
        *label_evidence(s, "category"),
        *booking_record_evidence(s, "reference", "booking_status", "starts_at"),
        received_evidence(s),
        Evidence(kind="threshold", path="r3_window", value=f"{_hours(t.r3_ahead)}, inclusive"),
    )


def _r4(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    duplicate = (
        s.charges == ChargeConsistency.VERIFIED_CONSISTENT
        and s.successful_charges is not None
        and s.successful_charges > 1
        and s.refund_comparison != RefundComparison.INCONSISTENT
    )
    if not duplicate:
        return None
    if s.refund_comparison == RefundComparison.CONSISTENT:
        refunds = "refunds were compared with the charges and don't exceed them"
        refund_value = "consistent"
    else:
        refunds = (
            "refunds weren't compared with the charges (refund record not verified), "
            "so this rests on the charges alone"
        )
        refund_value = "not evaluated"
    return _fired(
        RuleId.R4_DUPLICATE_CHARGE_CONFIRMED,
        f"The payment record shows {s.successful_charges} successful charges, each matching the "
        f"booking price; {refunds}.",
        Evidence(
            kind="verified_fact",
            path="verified_facts.payment.data.successful_charges",
            value=str(s.successful_charges),
        ),
        Evidence(
            kind="finding", path="charges", value="verified, consistent with the booking price"
        ),
        Evidence(kind="finding", path="refund_comparison", value=refund_value),
    )


def _r5(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    if s.subcategory not in (Subcategory.VEHICLE_DAMAGE, Subcategory.VEHICLE_BREAK_IN):
        return None
    what = "vehicle damage" if s.subcategory == Subcategory.VEHICLE_DAMAGE else "a vehicle break-in"
    return _fired(
        RuleId.R5_VEHICLE_DAMAGE_OR_BREAK_IN,
        f"The customer reports {what} (reported, not verified).",
        *label_evidence(s, "subcategory"),
    )


def _r6(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    if s.threat is None:
        return None
    return _fired(
        RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT,
        f'Potential legal or chargeback threat in the ticket: "{s.threat.sentence}"',
        Evidence(kind="ticket_text", path=s.threat.field, value=s.threat.sentence),
    )


def _r7(s: Situation, t: DecisionThresholds) -> FiredRule | None:
    if not s.blocking or s.intent == Intent.GET_INFORMATION:
        return None
    unverified = s.booking != BookingSituation.VERIFIED
    times_unknown = s.window == Window.UNKNOWN
    if not (unverified or times_unknown):
        return None
    evidence = list(label_evidence(s, "subcategory", "intent")) + list(booking_lookup_evidence(s))
    if times_unknown:
        evidence.append(
            Evidence(kind="finding", path="inconsistencies", value="booking_ends_before_start")
        )
    return _fired(
        RuleId.R7_UNVERIFIED_BOOKING_BLOCKED,
        f"The customer reports {s.subcategory}, and {why_booking_is_unknown(s)}.",
        *evidence,
    )


PRIORITY_RULES: tuple[PriorityRule, ...] = (
    PriorityRule(RuleId.R1_ACTIVE_BOOKING_BLOCKED, _r1),
    PriorityRule(RuleId.R2_REPORTED_VEHICLE_THEFT, _r2),
    PriorityRule(RuleId.R3_IMMINENT_TRAVEL, _r3),
    PriorityRule(RuleId.R4_DUPLICATE_CHARGE_CONFIRMED, _r4),
    PriorityRule(RuleId.R5_VEHICLE_DAMAGE_OR_BREAK_IN, _r5),
    PriorityRule(RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT, _r6),
    PriorityRule(RuleId.R7_UNVERIFIED_BOOKING_BLOCKED, _r7),
)
assert [rule.rule_id for rule in PRIORITY_RULES] == list(RuleId), "rules must follow RuleId order"


def evaluate_rules(s: Situation, thresholds: DecisionThresholds) -> tuple[FiredRule, ...]:
    """Every rule that fires, in rule order. None for spam (ADR 0020)."""
    if s.spam:
        return ()
    return tuple(fired for rule in PRIORITY_RULES if (fired := rule.applies(s, thresholds)))


def _hours(delta) -> str:
    return f"{int(delta.total_seconds() // 3600)} h"
