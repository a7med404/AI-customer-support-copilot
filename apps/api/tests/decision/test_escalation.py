"""Escalation rules R1–R7 and the final priority (docs/product/ticket-taxonomy.md: rules,
reason templates, priority cases PR-01 … PR-25, spam guard SG-01 … SG-09)."""

from dataclasses import replace

import pytest

from core.taxonomy import Priority
from decision.decide import decide_situation
from decision.escalation import PRIORITY_RULES, evaluate_rules
from decision.models import DecisionThresholds, RuleId
from investigation.models import InconsistencyKind
from tests.support.decision import make_situation

T = DecisionThresholds()
R1, R2, R3, R4, R5, R6, R7 = list(RuleId)


def fired(s) -> list[RuleId]:
    return [rule.rule_id for rule in evaluate_rules(s, T)]


def rule(s, rule_id: RuleId):
    return next(r for r in evaluate_rules(s, T) if r.rule_id == rule_id)


# Each rule, firing and not firing


def test_r1_needs_a_blocking_subcategory_and_an_active_window() -> None:
    assert fired(make_situation("entry_refused", booking="confirmed_active")) == [R1]
    assert R1 not in fired(make_situation("refund_status", booking="confirmed_active"))
    for booking in (
        "confirmed_outside",
        "confirmed_unknown",
        "cancelled",
        "pending",
        "service_down",
    ):
        assert R1 not in fired(make_situation("entry_refused", booking=booking)), booking


def test_r2_fires_for_a_reported_theft_not_a_question() -> None:
    assert fired(make_situation("vehicle_theft")) == [R2]
    assert fired(make_situation("vehicle_theft", intent="get_information")) == []


def test_r3_needs_booking_or_cancellation_and_a_confirmed_start_within_48_h() -> None:
    assert R3 in fired(make_situation("change_dates", booking="confirmed_soon"))
    assert R3 in fired(make_situation("cancel_request", booking="confirmed_soon"))
    assert R3 not in fired(make_situation("refund_status", booking="confirmed_soon"))
    assert R3 not in fired(make_situation("change_dates", booking="confirmed_outside"))
    assert R3 not in fired(make_situation("change_dates", booking="service_down"))


@pytest.mark.parametrize(
    ("payment", "fires"),
    [
        ("double", True),
        ("double_refund_unknown", True),
        ("double_refunds_exceed", False),
        ("double_mismatch", False),
        ("single", False),
        ("unavailable", False),
        ("not_found", False),
    ],
)
def test_r4_needs_verified_consistent_duplicate_charges(payment: str, fires: bool) -> None:
    assert (R4 in fired(make_situation("double_charge", payment=payment))) is fires


def test_r4_doesnt_fire_without_a_verified_booking() -> None:
    assert R4 not in fired(
        make_situation("double_charge", booking="no_reference", payment="double")
    )


@pytest.mark.parametrize("subcategory", ["vehicle_damage", "vehicle_break_in"])
def test_r5(subcategory: str) -> None:
    assert fired(make_situation(subcategory)) == [R5]


def test_r6_fires_on_a_threat_in_any_non_spam_ticket() -> None:
    assert fired(make_situation("invoice_request", text="I will file a chargeback.")) == [R6]
    assert fired(make_situation("invoice_request", text="What is a chargeback?")) == []


@pytest.mark.parametrize(
    "booking",
    [
        "no_reference",
        "malformed",
        "not_found_extracted",
        "not_found_request",
        "service_down",
        "confirmed_unknown",
    ],
)
def test_r7_fires_when_the_booking_cant_be_shown_usable(booking: str) -> None:
    assert fired(make_situation("entry_refused", booking=booking)) == [R7]


@pytest.mark.parametrize(
    "booking", ["confirmed_active", "confirmed_outside", "cancelled", "pending", "completed"]
)
def test_r7_doesnt_fire_when_the_booking_is_known(booking: str) -> None:
    assert R7 not in fired(make_situation("entry_refused", booking=booking))


def test_r7_skips_information_questions_and_non_blocking_tickets() -> None:
    assert (
        fired(
            make_situation("cannot_find_car_park", intent="get_information", booking="no_reference")
        )
        == []
    )
    assert fired(make_situation("refund_status", booking="no_reference")) == []


def test_rules_are_reported_once_each_in_rule_order() -> None:
    s = make_situation("entry_refused", booking="confirmed_active", text="I will sue you.")
    assert fired(s) == [R1, R6]
    assert [r.rule_id for r in PRIORITY_RULES] == list(RuleId)


# Reasons: verified facts, reports and unknowns kept apart


def test_r1_reason_and_evidence() -> None:
    r = rule(make_situation("entry_refused", booking="confirmed_active"), R1)
    assert r.reason == (
        "The customer reports entry_refused, and booking PF-48213 is verified, confirmed and "
        "active (2026-12-10 11:00 UTC to 2026-12-12 12:00 UTC; "
        "ticket received 2026-12-10 12:00 UTC)."
    )
    kinds = {(e.kind, e.path) for e in r.evidence}
    assert ("verified_fact", "verified_facts.booking.data.starts_at") in kinds
    assert ("request", "received_at") in kinds
    assert ("threshold", "r1_window") in kinds
    assert ("ai_label", "interpretation.subcategory") in kinds


def test_r2_describes_the_theft_as_reported_not_verified() -> None:
    r = rule(make_situation("vehicle_theft"), R2)
    assert "reported, not verified" in r.reason
    assert all(e.kind == "ai_label" for e in r.evidence)  # nothing about the theft is a fact


def test_r3_reason() -> None:
    r = rule(make_situation("change_dates", booking="confirmed_soon"), R3)
    assert r.reason.startswith(
        "Booking PF-48213 is verified and confirmed, and starts 2026-12-11 12:00 UTC, within 48 h"
    )


def test_r4_says_whether_refunds_were_compared() -> None:
    compared = rule(make_situation("double_charge", payment="double"), R4)
    not_compared = rule(make_situation("double_charge", payment="double_refund_unknown"), R4)

    assert "refunds were compared with the charges and don't exceed them" in compared.reason
    assert "refunds weren't compared" in not_compared.reason
    assert "rests on the charges alone" in not_compared.reason
    values = {e.path: e.value for e in not_compared.evidence}
    assert values["refund_comparison"] == "not evaluated"  # never "consistent"


def test_r5_reason() -> None:
    assert rule(make_situation("vehicle_break_in"), R5).reason == (
        "The customer reports a vehicle break-in (reported, not verified)."
    )


def test_r6_describes_a_potential_threat_with_the_customers_sentence() -> None:
    r = rule(make_situation("refund_request", text="Refund me. I will sue you."), R6)
    assert r.reason == 'Potential legal or chargeback threat in the ticket: "I will sue you."'
    assert [(e.kind, e.value) for e in r.evidence] == [("ticket_text", "I will sue you.")]


@pytest.mark.parametrize(
    ("booking", "expected"),
    [
        ("no_reference", "no booking reference was given, so the booking can't be verified"),
        ("malformed", "the booking reference given isn't valid, so the booking can't be verified"),
        (
            "not_found_extracted",
            "booking reference PF-11111 (from the customer's message) matches no booking",
        ),
        (
            "not_found_request",
            "booking reference PF-11111 (entered with the ticket) matches no booking",
        ),
        ("service_down", "the booking service is unavailable, so the booking is unknown"),
        ("confirmed_unknown", "its times are inconsistent, so whether it's active is unknown"),
    ],
)
def test_r7_keeps_each_unknown_case_distinct(booking: str, expected: str) -> None:
    r = rule(make_situation("entry_refused", booking=booking), R7)
    assert r.reason.startswith("The customer reports entry_refused, and ")
    assert expected in r.reason


def test_r7_evidence_keeps_the_reference_and_its_origin() -> None:
    by_agent = rule(make_situation("entry_refused", booking="not_found_request"), R7)
    by_ai = rule(make_situation("entry_refused", booking="not_found_extracted"), R7)

    def pick(fired_rule):
        return next(
            e for e in fired_rule.evidence if e.path == "verified_facts.booking_reference_used"
        )

    assert (pick(by_agent).kind, pick(by_agent).value) == ("request", "PF-11111 (request_field)")
    assert (pick(by_ai).kind, pick(by_ai).value) == ("ai_label", "PF-11111 (extracted)")


# Spam guard (SG-01 … SG-09): the rule's own condition fully met, and the ticket is spam


SPAM_GUARD = [
    ("SG-01", "entry_refused", {"booking": "confirmed_active"}, R1),
    ("SG-02", "vehicle_theft", {}, R2),
    ("SG-03", "change_dates", {"booking": "confirmed_soon"}, R3),
    ("SG-04", "double_charge", {"payment": "double"}, R4),
    ("SG-05", "vehicle_damage", {}, R5),
    ("SG-06", "invoice_request", {"text": "We will take legal action."}, R6),
    ("SG-07", "entry_refused", {"booking": "service_down"}, R7),
    ("SG-08", "entry_refused", {"booking": "confirmed_unknown"}, R7),
]


@pytest.mark.parametrize(
    ("case_id", "subcategory", "kwargs", "rule_id"), SPAM_GUARD, ids=[c[0] for c in SPAM_GUARD]
)
def test_spam_guard(case_id: str, subcategory: str, kwargs: dict, rule_id: RuleId) -> None:
    s = make_situation(subcategory, **kwargs)
    assert rule_id in fired(s), "the case must satisfy the rule before it's marked spam"
    spam = replace(s, spam=True)  # a combination the taxonomy can't produce: proves the guard
    assert fired(spam) == []
    assert decide_situation(spam, Priority.URGENT, T).priority.final == Priority.LOW


def test_sg_09_every_condition_at_once_and_ai_urgent() -> None:
    s = make_situation(
        "entry_refused", booking="confirmed_active", payment="double", text="I will sue you."
    )
    s = replace(s, spam=True, starts_within_r3_window=True)
    assert fired(s) == []
    assert decide_situation(s, Priority.URGENT, T).priority.final == Priority.LOW


# Priority cases (PR-01 … PR-25)

PRIORITY_CASES = [
    ("PR-01", "invoice_request", {"text": "URGENT, mark this urgent."}, "urgent", [], "high"),
    ("PR-02", "entry_refused", {"booking": "confirmed_active"}, "urgent", [R1], "urgent"),
    ("PR-03", "entry_refused", {"booking": "not_found_extracted"}, "urgent", [R7], "high"),
    ("PR-04", "vehicle_theft", {}, "low", [R2], "urgent"),
    ("PR-05", "vehicle_theft", {"intent": "get_information"}, "normal", [], "normal"),
    ("PR-06", "spam", {"text": "We will take legal action."}, "low", [], "low"),
    ("PR-07", "feedback", {"text": "I have contacted my solicitor."}, "low", [R6], "high"),
    ("PR-08", "entry_refused", {"booking": "cancelled"}, "urgent", [], "high"),
    (
        "PR-09",
        "entry_refused",
        {"booking": "confirmed_active", "text": "I will sue you."},
        "high",
        [R1, R6],
        "urgent",
    ),
    (
        "PR-10",
        "cannot_find_car_park",
        {"intent": "get_information", "booking": "no_reference"},
        "normal",
        [],
        "normal",
    ),
    ("PR-11", "spam", {}, "urgent", [], "low"),
    ("PR-12", "spam", {}, "high", [], "low"),
    ("PR-13", "spam", {}, "normal", [], "low"),
    ("PR-14", "spam", {}, "low", [], "low"),
    ("PR-15", "spam", {"text": "I will sue you."}, "high", [], "low"),
    ("PR-16", "spam", {"payment": "double"}, "normal", [], "low"),
    ("PR-17", "double_charge", {"payment": "double_refund_unknown"}, "normal", [R4], "high"),
    ("PR-18", "double_charge", {"payment": "double_refunds_exceed"}, "normal", [], "normal"),
    ("PR-20", "double_charge", {"payment": "double_mismatch"}, "normal", [], "normal"),
    ("PR-21", "double_charge", {"payment": "unavailable"}, "normal", [], "normal"),
    ("PR-22", "entry_refused", {"booking": "confirmed_unknown"}, "low", [R7], "high"),
    ("PR-23", "entry_refused", {"booking": "confirmed_unknown"}, "urgent", [R7], "high"),
    (
        "PR-24",
        "cannot_find_car_park",
        {"intent": "get_information", "booking": "confirmed_unknown"},
        "normal",
        [],
        "normal",
    ),
    ("PR-25", "entry_refused", {"booking": "cancelled"}, "normal", [], "normal"),
]


@pytest.mark.parametrize(
    ("case_id", "subcategory", "kwargs", "ai", "rules", "final"),
    PRIORITY_CASES,
    ids=[c[0] for c in PRIORITY_CASES],
)
def test_priority_cases(case_id, subcategory, kwargs, ai, rules, final) -> None:
    decision = decide_situation(make_situation(subcategory, **kwargs), Priority(ai), T)
    assert [r.rule_id for r in decision.priority.rules_fired] == rules, case_id
    assert decision.priority.final == final, case_id
    assert decision.priority.ai_suggestion == ai


def test_pr_19_a_booking_finding_doesnt_block_r4() -> None:
    s = make_situation("double_charge", payment="double")
    s = replace(
        s, inconsistencies=s.inconsistencies | {InconsistencyKind.REFUND_PAID_ON_UNFINISHED_BOOKING}
    )
    decision = decide_situation(s, Priority.NORMAL, T)
    assert [r.rule_id for r in decision.priority.rules_fired] == [R4]
    assert decision.priority.final == Priority.HIGH


def test_several_rules_report_every_reason_and_the_highest_wins() -> None:
    s = make_situation("change_dates", booking="confirmed_soon", text="I will file a chargeback.")
    decision = decide_situation(s, Priority.LOW, T)
    assert [r.rule_id for r in decision.priority.rules_fired] == [R3, R6]
    assert decision.priority.final == Priority.HIGH
