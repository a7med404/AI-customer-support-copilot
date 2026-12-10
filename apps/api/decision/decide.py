"""`decide()`: the decision engine's entry point (docs/architecture/decision-engine.md).

Derives the situation once, evaluates every escalation rule, computes the final priority, and
chooses the next action. Deterministic: no LLM, no I/O, no clock. Not yet wired into the
analysis (that's the next task).
"""

from core.taxonomy import Priority
from decision.escalation import evaluate_rules
from decision.models import (
    PRIORITY_RANK,
    Decision,
    DecisionInput,
    DecisionThresholds,
    PriorityDecision,
    highest,
)
from decision.next_action import choose_next_action
from decision.situation import Situation, derive


def decide(decision_input: DecisionInput, thresholds: DecisionThresholds | None = None) -> Decision:
    thresholds = thresholds or DecisionThresholds()
    situation = derive(decision_input, thresholds)
    ai_suggestion = decision_input.interpretation.priority_suggestion.level
    return decide_situation(situation, ai_suggestion, thresholds)


def decide_situation(
    situation: Situation, ai_suggestion: Priority, thresholds: DecisionThresholds
) -> Decision:
    """The decision for an already derived situation (also used by the invariant tests)."""
    fired = evaluate_rules(situation, thresholds)
    # ADR 0019: the AI suggestion counts as at most high. ADR 0020: as low for spam.
    ai_counted_as = (
        Priority.LOW
        if situation.spam
        else min(ai_suggestion, Priority.HIGH, key=PRIORITY_RANK.__getitem__)
    )
    return Decision(
        priority=PriorityDecision(
            final=highest(ai_counted_as, *(rule.raised_to for rule in fired)),
            ai_suggestion=ai_suggestion,
            ai_counted_as=ai_counted_as,
            rules_fired=fired,
        ),
        next_action=choose_next_action(situation, fired),
    )
