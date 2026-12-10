"""Invariants over every combination of the decision's inputs (docs/architecture/decision-engine.md,
section 6): every subcategory × intent kind × booking variant × payment variant × threat × AI
priority. Each decision is also validated by the models themselves (a decision that breaks a
consistency rule can't even be built)."""

from functools import cache
from itertools import product

import pytest

from core.taxonomy import Priority, Subcategory
from decision.decide import decide_situation
from decision.models import (
    PRIORITY_RANK,
    ROWS_BEFORE_LEGAL_THREAT,
    Decision,
    DecisionThresholds,
    NextAction,
    NextActionRuleId,
    RuleId,
)
from decision.situation import (
    BookingSituation,
    ChargeConsistency,
    RefundComparison,
    Situation,
    Window,
)
from tests.support.decision import BOOKING_VARIANTS, PAYMENT_VARIANTS, make_situation

T = DecisionThresholds()
INTENTS = (
    "report_problem",
    "get_information",
    "get_status",
)  # get_information is the one rules read
THREATS = ("Please help.", "I will sue you.")


@cache
def all_decisions() -> list[tuple[Situation, Decision]]:
    out = []
    for sub, intent, booking, payment, text in product(
        Subcategory, INTENTS, BOOKING_VARIANTS, PAYMENT_VARIANTS, THREATS
    ):
        s = make_situation(sub, intent=intent, booking=booking, payment=payment, text=text)
        for ai in Priority:
            out.append((s, decide_situation(s, ai, T)))
    return out


def test_the_enumeration_covers_every_combination() -> None:
    assert len(all_decisions()) == len(Subcategory) * 3 * 12 * 7 * 2 * 4


def fired(d: Decision) -> set[RuleId]:
    return {r.rule_id for r in d.priority.rules_fired}


def test_final_is_never_below_the_bounded_ai_suggestion() -> None:
    for _, d in all_decisions():
        assert PRIORITY_RANK[d.priority.final] >= PRIORITY_RANK[d.priority.ai_counted_as]
        assert PRIORITY_RANK[d.priority.ai_counted_as] <= PRIORITY_RANK[Priority.HIGH]


def test_urgent_only_from_r1_or_r2() -> None:
    for _, d in all_decisions():
        if d.priority.final == Priority.URGENT:
            assert fired(d) & {RuleId.R1_ACTIVE_BOOKING_BLOCKED, RuleId.R2_REPORTED_VEHICLE_THEFT}


def test_spam_guard() -> None:
    for s, d in all_decisions():
        if s.spam:
            assert d.priority.rules_fired == ()
            assert d.priority.final == Priority.LOW
            assert d.next_action.rule_id == NextActionRuleId.SPAM


def test_a_fired_r6_is_the_action_or_the_note() -> None:
    for _, d in all_decisions():
        if RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT in fired(d):
            row = d.next_action.rule_id
            assert row == NextActionRuleId.LEGAL_THREAT or (
                d.next_action.r6_noted and row in ROWS_BEFORE_LEGAL_THREAT
            )


def test_no_action_needed_never_hides_a_threat() -> None:
    for _, d in all_decisions():
        if d.next_action.action == NextAction.NO_ACTION_NEEDED:
            assert RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT not in fired(d)


def test_an_unverified_booking_never_gets_operator_contact_for_a_blocked_customer() -> None:
    for s, d in all_decisions():
        if s.blocking and s.booking != BookingSituation.VERIFIED:
            assert d.next_action.action != NextAction.CONTACT_CAR_PARK_OPERATOR


def test_an_outage_never_asks_for_the_reference_again() -> None:
    for s, d in all_decisions():
        if s.booking == BookingSituation.SERVICE_DOWN:
            assert d.next_action.action != NextAction.REQUEST_BOOKING_REFERENCE


def test_unknown_booking_times_are_never_outside_and_never_r1() -> None:
    for s, d in all_decisions():
        if s.window == Window.UNKNOWN:
            assert d.next_action.rule_id != NextActionRuleId.BLOCKED_OUTSIDE_WINDOW
            assert RuleId.R1_ACTIVE_BOOKING_BLOCKED not in fired(d)
            if s.blocking and not s.spam and s.intent != "get_information":
                assert RuleId.R7_UNVERIFIED_BOOKING_BLOCKED in fired(d)
                assert d.priority.final == Priority.HIGH


def test_r4_only_from_verified_consistent_charges() -> None:
    for s, d in all_decisions():
        if RuleId.R4_DUPLICATE_CHARGE_CONFIRMED in fired(d):
            assert s.charges == ChargeConsistency.VERIFIED_CONSISTENT
            assert s.refund_comparison != RefundComparison.INCONSISTENT


def test_answer_rows_and_policy_evidence() -> None:
    answer_rows = {NextActionRuleId.BLOCKED_OUTSIDE_WINDOW, NextActionRuleId.DEFAULT}
    for _, d in all_decisions():
        if any(e.kind == "policy" for e in d.next_action.evidence):
            assert d.next_action.rule_id in answer_rows


@pytest.mark.parametrize("sentiment", ["positive", "neutral", "negative", "very_negative"])
def test_sentiment_changes_nothing(sentiment: str) -> None:
    from decision.decide import decide
    from decision.models import DecisionInput
    from interpretation.models import TicketText
    from investigation.investigate import investigate
    from tests.support.investigation import (
        NOW,
        POLICIES,
        business_services,
        interpretation,
        request,
    )

    found = investigate(
        request(
            "The gate won't open.",
            reference="PF-48213",
            category="arrival_access",
            subcategory="entry_refused",
        ),
        business_services(),
        POLICIES,
        now=lambda: NOW,
    )

    def decide_with(feeling: str) -> Decision:
        labels = interpretation("arrival_access", "entry_refused").model_copy(
            update={"sentiment": feeling}
        )
        return decide(
            DecisionInput(
                ticket=TicketText(subject=None, body="The gate won't open."),
                received_at=NOW,
                interpretation=labels,
                investigation=found,
            )
        )

    assert decide_with(sentiment) == decide_with("neutral")
