"""Decision models: the identifiers match the documents, and an incoherent decision can't be
built (docs/architecture/decision-engine.md, ADR 0019, 0020)."""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from core.taxonomy import Priority
from decision.models import (
    PRIORITY_RANK as RANK,
)
from decision.models import (
    ROW_ACTIONS,
    ROWS_BEFORE_LEGAL_THREAT,
    RULE_LEVELS,
    RULES_VERSION,
    Decision,
    Evidence,
    FiredRule,
    NextAction,
    NextActionDecision,
    NextActionRuleId,
    PriorityDecision,
    RuleId,
    highest,
)

DOCS = Path(__file__).resolve().parents[4] / "docs"
CONTRACT = (DOCS / "api" / "tickets-analyze.md").read_text(encoding="utf-8")
TAXONOMY = (DOCS / "product" / "ticket-taxonomy.md").read_text(encoding="utf-8")

R1, R2, R6, R7 = (
    RuleId.R1_ACTIVE_BOOKING_BLOCKED,
    RuleId.R2_REPORTED_VEHICLE_THEFT,
    RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT,
    RuleId.R7_UNVERIFIED_BOOKING_BLOCKED,
)


def fired(rule_id: RuleId, reason: str = "Because.") -> FiredRule:
    return FiredRule(rule_id=rule_id, raised_to=RULE_LEVELS[rule_id], reason=reason, evidence=())


def priority(*rules: FiredRule, ai: str = "normal", counted: str | None = None) -> PriorityDecision:
    # As the engine counts it: as given, capped at high; `counted` overrides (spam counts low).
    ai_counted = Priority(counted) if counted else min(Priority(ai), Priority.HIGH, key=RANK.get)
    final = highest(ai_counted, *(r.raised_to for r in rules))
    return PriorityDecision(
        final=final, ai_suggestion=ai, ai_counted_as=ai_counted, rules_fired=rules
    )


def action(row: NextActionRuleId, *, noted: bool = False) -> NextActionDecision:
    return NextActionDecision(
        action=ROW_ACTIONS[row], rule_id=row, reason="Why.", r6_noted=noted, evidence=()
    )


# The identifiers match the contract and the taxonomy


def test_next_actions_are_exactly_the_contracts() -> None:
    section = CONTRACT.split("### `decision.next_action.action`", 1)[1].split("###", 1)[0]
    assert {v.value for v in NextAction} == set(re.findall(r"^\| `([a-z_]+)` \|", section, re.M))


def test_rule_ids_are_exactly_the_taxonomys() -> None:
    documented = dict.fromkeys(re.findall(r"^\| `(R\d_[a-z_]+)` \|", TAXONOMY, re.M))
    assert [r.value for r in RuleId] == list(documented)


def test_row_ids_and_actions_match_the_taxonomy_table_in_order() -> None:
    rows = re.findall(r"^\| \d+ \| `([a-z_]+)`[^|]*\|[^|]*\| `([a-z_]+)` \|", TAXONOMY, re.M)
    assert [(row.value, ROW_ACTIONS[row].value) for row in NextActionRuleId] == rows


def test_only_r1_and_r2_reach_urgent() -> None:
    assert {r for r, level in RULE_LEVELS.items() if level == Priority.URGENT} == {R1, R2}


def test_rows_two_to_seven_carry_the_r6_note() -> None:
    rows = list(NextActionRuleId)
    assert set(rows[1:7]) == ROWS_BEFORE_LEGAL_THREAT
    assert rows[7] == NextActionRuleId.LEGAL_THREAT


def test_every_action_is_returned_by_some_row() -> None:
    assert set(ROW_ACTIONS.values()) == set(NextAction)


# Fired rules and priority


def test_a_rule_raises_only_to_its_own_level() -> None:
    with pytest.raises(ValidationError, match="raises to"):
        FiredRule(rule_id=R6, raised_to="urgent", reason="x", evidence=())


def test_evidence_kind_is_restricted() -> None:
    Evidence(kind="verified_fact", path="verified_facts.booking.data.starts_at", value="x")
    with pytest.raises(ValidationError):
        Evidence(kind="llm_guess", path="x", value="y")


def test_final_is_the_highest_of_the_bounded_ai_and_the_rules() -> None:
    decision = priority(fired(R1), fired(R6), ai="urgent")
    assert (decision.final, decision.ai_counted_as) == (Priority.URGENT, Priority.HIGH)

    with pytest.raises(ValidationError, match="highest"):
        PriorityDecision(
            final="normal", ai_suggestion="low", ai_counted_as="low", rules_fired=(fired(R6),)
        )


def test_an_urgent_ai_suggestion_alone_gives_high() -> None:
    assert priority(ai="urgent").final == Priority.HIGH
    with pytest.raises(ValidationError, match="counts as high"):
        PriorityDecision(
            final="urgent", ai_suggestion="urgent", ai_counted_as="urgent", rules_fired=()
        )


def test_the_ai_suggestion_is_never_counted_higher_than_given() -> None:
    with pytest.raises(ValidationError, match="counts as low"):
        PriorityDecision(final="high", ai_suggestion="low", ai_counted_as="high", rules_fired=())


@pytest.mark.parametrize(
    ("ai", "counted", "allowed"),
    [
        ("urgent", "high", True),  # capped
        ("urgent", "low", True),  # spam
        ("high", "high", True),
        ("high", "low", True),  # spam
        ("normal", "normal", True),
        ("low", "low", True),
        ("high", "normal", False),  # neither capped nor spam
        ("urgent", "normal", False),
        ("normal", "high", False),  # never higher than given
        ("low", "normal", False),
    ],
)
def test_the_ai_suggestion_counts_as_given_capped_or_low_for_spam(ai, counted, allowed) -> None:
    def build() -> PriorityDecision:
        return PriorityDecision(
            final=counted, ai_suggestion=ai, ai_counted_as=counted, rules_fired=()
        )

    if allowed:
        assert build().ai_counted_as == counted
    else:
        with pytest.raises(ValidationError, match="counts as"):
            build()


def test_spam_counts_the_ai_suggestion_as_low() -> None:
    assert priority(ai="urgent", counted="low").final == Priority.LOW


@pytest.mark.parametrize("rules", [(fired(R6), fired(R1)), (fired(R1), fired(R1))])
def test_rules_fired_once_each_in_rule_order(rules) -> None:
    with pytest.raises(ValidationError, match="rule order"):
        priority(*rules)


# Next action


def test_a_row_returns_only_its_own_action() -> None:
    with pytest.raises(ValidationError, match="returns"):
        NextActionDecision(
            action="forward_to_finance", rule_id="spam", reason="x", r6_noted=False, evidence=()
        )


@pytest.mark.parametrize(
    "row", [NextActionRuleId.SPAM, NextActionRuleId.LEGAL_THREAT, NextActionRuleId.DEFAULT]
)
def test_only_rows_before_legal_threat_carry_the_note(row) -> None:
    with pytest.raises(ValidationError, match="R6 note"):
        action(row, noted=True)


# The whole decision


def test_scenario_14_a_blocked_customer_who_threatens_to_sue() -> None:
    decision = Decision(
        priority=priority(fired(R1), fired(R6), ai="urgent"),
        next_action=action(NextActionRuleId.BLOCKED_ACTIVE_BOOKING, noted=True),
    )
    assert (decision.source, decision.rules_version) == ("rules", RULES_VERSION)
    assert decision.priority.final == Priority.URGENT
    with pytest.raises(ValidationError):
        decision.priority = priority()  # frozen


def test_a_fired_r6_is_never_lost() -> None:
    with pytest.raises(ValidationError, match="action or noted"):
        Decision(priority=priority(fired(R6)), next_action=action(NextActionRuleId.FEEDBACK))
    with pytest.raises(ValidationError, match="action or noted"):
        Decision(
            priority=priority(fired(R1), fired(R6)),
            next_action=action(NextActionRuleId.BLOCKED_ACTIVE_BOOKING),
        )


def test_legal_threat_and_the_note_need_r6() -> None:
    with pytest.raises(ValidationError, match="need R6"):
        Decision(priority=priority(), next_action=action(NextActionRuleId.LEGAL_THREAT))
    with pytest.raises(ValidationError, match="need R6"):
        Decision(
            priority=priority(fired(R7)),
            next_action=action(NextActionRuleId.BLOCKED_NO_REFERENCE, noted=True),
        )


def test_spam_is_low_and_fires_nothing() -> None:
    Decision(
        priority=priority(ai="urgent", counted="low"), next_action=action(NextActionRuleId.SPAM)
    )
    with pytest.raises(ValidationError, match="spam"):
        Decision(priority=priority(ai="high"), next_action=action(NextActionRuleId.SPAM))
    with pytest.raises(ValidationError, match="spam"):
        Decision(
            priority=priority(fired(R2), counted="low"), next_action=action(NextActionRuleId.SPAM)
        )
