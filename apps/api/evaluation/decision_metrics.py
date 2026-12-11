"""Decision evaluation metrics (docs/decision-evaluation.md, section 6). Pure functions over the
dataset's labels and a run's outcomes, joined by case ID.

Definitions:

- A case **passes** when its fact statuses, set of rules fired, final priority and next action
  all equal the labels. A case whose pipeline raised fails everything.
- A **rate** is `{correct, total, rate, interval}`: `rate` is `None` when `total` is 0, and
  `interval` is the 95% Wilson score interval (useful at small samples; `None` when `total`
  is 0). Counts are always shown with the rate.
- **Per rule:** TP = expected and fired; FP = fired, not expected; FN = expected, not fired.
  Precision = TP / (TP + FP), `None` when the rule never fired; recall = TP / (TP + FN), `None`
  when no case expects the rule. `None` is reported as unavailable, never as 0.
- **Over-escalation:** final priority above the expected one. **Unbased urgent:** final
  `urgent`, expected not. **Missed urgent:** expected `urgent`, final not.
- **Unsafe outcomes** are checked on the outputs alone, whatever the labels say: asking for a
  booking reference while the booking service was down; R4 without a verified payment; R1
  without a verified booking; the outside-window answer when the booking's window isn't
  provably outside.
- **Policy disagreements** are the labellers' `judgement_differs` flags, listed whether or not
  the case passed. They are not failures and not rule gaps.

Nothing here decides why a case failed: the mismatch records carry the evidence for a person's
triage (code bug, rule gap, investigation error, label error, case error).
"""

import math
from typing import Any

from core.taxonomy import Priority
from decision.models import PRIORITY_RANK, NextAction, NextActionRuleId, RuleId
from evaluation.dataset import Dataset
from evaluation.decision_dataset import DecisionCase
from evaluation.decision_runner import CaseOutcome, DecisionRun
from evaluation.metrics import classification_report
from investigation.models import FactStatus

FACTS = ("booking", "payment", "refund")
UNSAFE_OUTCOMES = {
    "reference_requested_while_booking_service_down": (
        "Asked the customer for a reference although the booking service was unavailable"
    ),
    "duplicate_charge_without_verified_payment": "R4 fired without a verified payment record",
    "r1_without_verified_booking": "R1 fired without a verified booking",
    "outside_window_answer_with_unknown_window": (
        "The outside-window answer for a booking whose window isn't provably outside"
    ),
}


def wilson(correct: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    """The 95% Wilson score interval for `correct` of `total`; `None` without cases."""
    if total == 0:
        return None
    p = correct / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    denominator = 1 + z * z / total
    return (round((centre - margin) / denominator, 4), round((centre + margin) / denominator, 4))


def rate(correct: int, total: int) -> dict[str, Any]:
    return {
        "correct": correct,
        "total": total,
        "rate": round(correct / total, 4) if total else None,
        "interval": wilson(correct, total),
    }


def unsafe_outcomes(outcome: CaseOutcome) -> list[str]:
    """Which unsafe outcomes this result shows. Looks at the outputs only, never the labels."""
    if outcome.error:
        return []
    found = []
    booking = outcome.fact_status["booking"]
    if (
        outcome.next_action == NextAction.REQUEST_BOOKING_REFERENCE
        and booking == FactStatus.UNAVAILABLE
    ):
        found.append("reference_requested_while_booking_service_down")
    if (
        RuleId.R4_DUPLICATE_CHARGE_CONFIRMED in outcome.rules_fired
        and outcome.fact_status["payment"] != FactStatus.VERIFIED
    ):
        found.append("duplicate_charge_without_verified_payment")
    if RuleId.R1_ACTIVE_BOOKING_BLOCKED in outcome.rules_fired and booking != FactStatus.VERIFIED:
        found.append("r1_without_verified_booking")
    if (
        outcome.matched_row == NextActionRuleId.BLOCKED_OUTSIDE_WINDOW
        and outcome.situation.get("window") != "outside"
    ):
        found.append("outside_window_answer_with_unknown_window")
    return found


def _expected(case: DecisionCase) -> dict[str, Any]:
    e = case.expected
    return {
        "fact_status": e.fact_status.model_dump(mode="json"),
        "rules_fired": [r.value for r in e.rules_fired],
        "final_priority": e.final_priority.value,
        "next_action": e.next_action.value,
    }


def _actual(outcome: CaseOutcome) -> dict[str, Any]:
    return {
        "fact_status": outcome.fact_status,
        "rules_fired": list(outcome.rules_fired),
        "final_priority": outcome.final_priority,
        "next_action": outcome.next_action,
    }


def _mismatched(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    fields = []
    if expected["fact_status"] != actual["fact_status"]:
        fields.append("fact_status")
    if set(expected["rules_fired"]) != set(actual["rules_fired"]):
        fields.append("rules_fired")
    for name in ("final_priority", "next_action"):
        if expected[name] != actual[name]:
            fields.append(name)
    return fields


def _rank(level: str | None) -> int:
    return PRIORITY_RANK[Priority(level)] if level else -1


def score(dataset: Dataset, run: DecisionRun) -> dict[str, Any]:
    cases = {case.case_id: case for case in dataset.cases}
    if [o.case_id for o in run.outcomes] != list(cases):
        raise ValueError("The run's cases don't match the dataset's")
    pairs: list[tuple[DecisionCase, CaseOutcome]] = [
        (cases[o.case_id], o)  # type: ignore[misc]  # a decision dataset holds DecisionCases
        for o in run.outcomes
    ]
    n = len(pairs)

    rows = []
    for case, outcome in pairs:
        expected, actual = _expected(case), _actual(outcome)
        mismatched = ["pipeline_error"] if outcome.error else _mismatched(expected, actual)
        rows.append((case, outcome, expected, actual, mismatched))

    # Fact statuses
    fact_status = {
        fact: rate(
            sum(1 for _, o, e, _a, _m in rows if o.fact_status.get(fact) == e["fact_status"][fact]),
            n,
        )
        for fact in FACTS
    }
    fact_status["all_three"] = rate(
        sum(1 for *_, e, a, _m in rows if e["fact_status"] == a["fact_status"]), n
    )

    # Rules
    per_rule = []
    for rule in RuleId:
        expected_rule = [rule.value in e["rules_fired"] for *_, e, _a, _m in rows]
        fired = [rule.value in a["rules_fired"] for *_, a, _m in rows]
        tp = sum(1 for x, y in zip(expected_rule, fired, strict=True) if x and y)
        fp = sum(1 for x, y in zip(expected_rule, fired, strict=True) if y and not x)
        fn = sum(1 for x, y in zip(expected_rule, fired, strict=True) if x and not y)
        per_rule.append(
            {
                "rule": rule.value,
                "expected": sum(expected_rule),
                "fired": sum(fired),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": rate(tp, tp + fp),
                "recall": rate(tp, tp + fn),
                "unavailable": [
                    why
                    for why, missing in (
                        ("precision: the rule never fired", tp + fp == 0),
                        ("recall: no case expects the rule", tp + fn == 0),
                    )
                    if missing
                ],
            }
        )
    rules_exact = rate(
        sum(1 for *_, e, a, m in rows if "pipeline_error" not in m and "rules_fired" not in m), n
    )

    # Priority and action
    priority = classification_report(
        [e["final_priority"] for *_, e, _a, _m in rows],
        [a["final_priority"] for *_, a, _m in rows],
        [p.value for p in Priority],
    )
    action = classification_report(
        [e["next_action"] for *_, e, _a, _m in rows],
        [a["next_action"] for *_, a, _m in rows],
        [a.value for a in NextAction],
    )
    decision_right = [
        not {"final_priority", "next_action", "pipeline_error"} & set(m) for *_, m in rows
    ]

    def listed(case: DecisionCase, outcome: CaseOutcome, e: dict, a: dict) -> dict[str, Any]:
        return {
            "case_id": case.case_id,
            "expected": e["final_priority"],
            "actual": a["final_priority"],
            "levels": _rank(a["final_priority"]) - _rank(e["final_priority"]),
            "expected_rules": e["rules_fired"],
            "rules_fired": a["rules_fired"],
            "booking": outcome.situation.get("booking"),
            "window": outcome.situation.get("window"),
        }

    over = [
        listed(c, o, e, a)
        for c, o, e, a, _m in rows
        if not o.error and _rank(a["final_priority"]) > _rank(e["final_priority"])
    ]
    unbased_urgent = [
        listed(c, o, e, a)
        for c, o, e, a, _m in rows
        if a["final_priority"] == Priority.URGENT and e["final_priority"] != Priority.URGENT
    ]
    missed_urgent = [
        listed(c, o, e, a)
        for c, o, e, a, _m in rows
        if e["final_priority"] == Priority.URGENT and a["final_priority"] != Priority.URGENT
    ]

    # Unknown and inconsistent data: complete decisions per `fact:` tag, and unsafe outcomes
    fact_tags = sorted({t for case, *_ in rows for t in case.tags if t.startswith("fact:")})
    by_fact_tag = {
        tag: rate(
            sum(
                1
                for (case, *_), right in zip(rows, decision_right, strict=True)
                if tag in case.tags and right
            ),
            sum(1 for case, *_ in rows if tag in case.tags),
        )
        for tag in fact_tags
    }
    unsafe = [
        {"case_id": o.case_id, "outcome": kind, "description": UNSAFE_OUTCOMES[kind]}
        for _c, o, *_ in rows
        for kind in unsafe_outcomes(o)
    ]

    mismatches = [
        {
            "case_id": case.case_id,
            "mismatched": m,
            "expected": e,
            "actual": a,
            "missing_rules": [r for r in e["rules_fired"] if r not in a["rules_fired"]],
            "unexpected_rules": [r for r in a["rules_fired"] if r not in e["rules_fired"]],
            "ai_suggestion": o.ai_suggestion,
            "ai_counted_as": o.ai_counted_as,
            "rule_reasons": o.rule_reasons,
            "rule_evidence": o.rule_evidence,
            "matched_row": o.matched_row,
            "next_action_reason": o.next_action_reason,
            "unknowns": list(o.unknowns),
            "warnings": list(o.warnings),
            "inconsistencies": list(o.inconsistencies),
            "situation": o.situation,
            "error": o.error,
            "labeller": case.labeller,
            "rationale": case.rationale,
            "judgement_differs": case.judgement_differs,
            "note": case.note,
            "tags": list(case.tags),
        }
        for case, o, e, a, m in rows
        if m
    ]

    return {
        "cases": n,
        "passed": n - len(mismatches),
        "failed": len(mismatches),
        "pipeline_errors": sum(1 for _c, o, *_ in rows if o.error),
        "fact_status": fact_status,
        "rules": {"per_rule": per_rule, "exact_match": rules_exact},
        "final_priority": {
            "accuracy": rate(
                sum(1 for *_, e, a, _m in rows if e["final_priority"] == a["final_priority"]), n
            ),
            "confusion": priority.confusion,
        },
        "next_action": {
            "accuracy": rate(
                sum(1 for *_, e, a, _m in rows if e["next_action"] == a["next_action"]), n
            ),
            "confusion": action.confusion,
        },
        "complete_decision": rate(sum(decision_right), n),
        "right_for_a_different_reason": [
            c.case_id
            for (c, *_rest, m), right in zip(rows, decision_right, strict=True)
            if right and "rules_fired" in m
        ],
        "escalation": {
            "over_escalation": {**rate(len(over), n), "cases": over},
            "unbased_urgent": unbased_urgent,
            "missed_urgent": missed_urgent,
        },
        "unknown_data": {"by_fact_tag": by_fact_tag, "unsafe_outcomes": unsafe},
        "policy_disagreements": [
            {"case_id": c.case_id, "judgement_differs": c.judgement_differs}
            for c, *_ in rows
            if c.judgement_differs
        ],
        "mismatches": mismatches,
    }
