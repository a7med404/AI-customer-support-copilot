"""Level A decision evaluation: runner, metrics, report and command line."""

import copy
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import evaluation.decision_runner as runner
from decision.models import DecisionThresholds
from evaluation import DATASETS_DIR
from evaluation.decision_dataset import load_decision_dataset
from evaluation.decision_metrics import rate, score, unsafe_outcomes, wilson
from evaluation.decision_report import DEVELOPMENT_NOTE, render
from evaluation.decision_runner import (
    case_services,
    evaluate_level_a,
    gold_interpretation,
    run_case,
)
from evaluation.decisions import main
from policies.library import load_policy_library

DATASET = DATASETS_DIR / "decision-dev-v1.jsonl"
LINES = DATASET.read_text(encoding="utf-8").splitlines()
POLICIES = load_policy_library()
R1, R4 = "R1_active_booking_blocked", "R4_duplicate_charge_confirmed"


@pytest.fixture(scope="module")
def dataset():
    return load_decision_dataset(DATASET)


@pytest.fixture(scope="module")
def run(dataset):
    return evaluate_level_a(dataset, POLICIES)


def raw(number: int) -> dict[str, Any]:
    return copy.deepcopy(json.loads(LINES[number - 1]))


def dataset_of(tmp_path: Path, *cases: dict[str, Any]):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    return load_decision_dataset(path)


# The runner


def test_the_gold_interpretation_is_the_cases_labels(dataset) -> None:
    case = dataset.cases[10]  # scenario 11: the reference comes from the extracted entity
    gold = gold_interpretation(case)
    e = case.expected
    assert (gold.category, gold.subcategory, gold.intent, gold.sentiment) == (
        e.category,
        e.subcategory,
        e.intent,
        e.sentiment,
    )
    assert gold.priority_suggestion.level == e.priority
    assert gold.entities.booking_reference == "PF-11111"


def test_no_provider_is_called(monkeypatch, dataset) -> None:
    def no_model(*_args, **_kwargs):
        raise AssertionError("Level A must not call an interpretation provider")

    monkeypatch.setattr("interpretation.analyze.analyze_ticket", no_model)
    monkeypatch.setattr("tickets.use_cases.analyze_ticket", no_model)
    assert all(o.error is None for o in evaluate_level_a(dataset, POLICIES).outcomes)


def test_the_real_investigation_and_decision_run_for_every_case(monkeypatch, dataset) -> None:
    calls: dict[str, list] = {"investigate": [], "decide": [], "derive": []}
    for name in calls:
        real = getattr(runner, name)

        def spy(*args, _real=real, _name=name, **kwargs):
            calls[_name].append(args[0])
            return _real(*args, **kwargs)

        monkeypatch.setattr(runner, name, spy)
    evaluate_level_a(dataset, POLICIES)
    assert {name: len(c) for name, c in calls.items()} == {
        "investigate": 19,
        "decide": 19,
        "derive": 19,
    }
    # Each investigation got the gold interpretation of its own case.
    assert [i.interpretation for i in calls["investigate"]] == [
        gold_interpretation(c) for c in dataset.cases
    ]


def test_each_case_gets_its_own_services(dataset) -> None:
    first, theft = dataset.cases[0], dataset.cases[3]
    assert case_services(first) is not case_services(first)
    assert case_services(first).bookings.find("PF-48213") is not None
    assert case_services(theft).bookings.find("PF-48213") is None  # theft's world is empty


def test_no_case_sees_another_cases_records(tmp_path) -> None:
    # Scenario 11's PF-11111 isn't found, even right after cases whose worlds hold bookings,
    # and even when another case in the same run holds PF-11111.
    holder = raw(1)
    holder["case_id"] = "holder"
    holder["world"]["bookings"][0]["reference"] = "PF-11111"
    holder["request"]["booking_reference"] = "PF-11111"
    data = dataset_of(tmp_path, raw(2), holder, raw(11))
    outcomes = {o.case_id: o for o in evaluate_level_a(data, POLICIES).outcomes}
    assert outcomes["holder"].fact_status["booking"] == "verified"
    assert outcomes["dec-dev-11"].fact_status["booking"] == "not_found"


def test_simulated_failures_make_a_service_unavailable(run, tmp_path) -> None:
    outcomes = {o.case_id: o for o in run.outcomes}
    assert outcomes["dec-dev-10"].fact_status["payment"] == "unavailable"
    assert outcomes["dec-dev-12"].fact_status["booking"] == "unavailable"
    assert "payment" in outcomes["dec-dev-10"].unknowns

    refund_down = raw(2)
    refund_down["world"]["simulations"] = {"refund_service": {"bk_27741": "timeout"}}
    (case,) = dataset_of(tmp_path, refund_down).cases
    outcome = run_case(case, POLICIES, DecisionThresholds())
    assert outcome.fact_status == {
        "booking": "verified",
        "payment": "verified",
        "refund": "unavailable",
    }


def test_outcomes_record_the_pipelines_diagnostics(run) -> None:
    times_unknown = run.outcomes[18]
    assert times_unknown.matched_row == "blocked_booking_times_unknown"
    assert times_unknown.situation["window"] == "unknown"
    assert times_unknown.inconsistencies == ("booking_ends_before_start",)
    assert times_unknown.rule_evidence["R7_unverified_booking_blocked"]
    assert times_unknown.rule_reasons["R7_unverified_booking_blocked"].startswith("The customer")


def test_outcomes_never_hold_the_labels(run) -> None:
    stored = json.dumps([o.as_json() for o in run.outcomes])
    for label_only in ("expected", "rationale", "labeller", "judgement_differs", "tags"):
        assert f'"{label_only}"' not in stored


def test_a_crash_is_reported_and_the_run_goes_on(monkeypatch, dataset) -> None:
    real = runner.decide

    def crash_on_spam(decision_input, thresholds):
        if decision_input.interpretation.subcategory == "spam":
            raise RuntimeError("boom")
        return real(decision_input, thresholds)

    monkeypatch.setattr(runner, "decide", crash_on_spam)
    run = evaluate_level_a(dataset, POLICIES)
    crashed = [o for o in run.outcomes if o.error]
    assert [o.case_id for o in crashed] == ["dec-dev-16"]
    assert crashed[0].error == "RuntimeError: boom"
    metrics = score(dataset, run)
    assert metrics["pipeline_errors"] == 1
    assert metrics["failed"] == 1
    assert metrics["mismatches"][0]["mismatched"] == ["pipeline_error"]


def test_repeated_runs_give_identical_outcomes(dataset, run) -> None:
    again = evaluate_level_a(dataset, POLICIES)
    assert [o.as_json() for o in again.outcomes] == [o.as_json() for o in run.outcomes]


# Comparison: a wrong label is reported, never "fixed"


def test_a_wrong_label_is_reported_and_the_actual_result_is_untouched(tmp_path, run) -> None:
    wrong = raw(5)  # blocked during an active booking: R1, urgent, contact the operator
    wrong["expected"].update(
        rules_fired=[], final_priority="normal", next_action="reply_with_information"
    )
    wrong["expected"]["fact_status"]["refund"] = "unavailable"
    data = dataset_of(tmp_path, wrong)
    outcome = evaluate_level_a(data, POLICIES).outcomes[0]
    assert outcome.as_json() == run.outcomes[4].as_json()  # same as with the right labels

    metrics = score(data, evaluate_level_a(data, POLICIES))
    assert (metrics["passed"], metrics["failed"]) == (0, 1)
    (m,) = metrics["mismatches"]
    assert m["mismatched"] == ["fact_status", "rules_fired", "final_priority", "next_action"]
    assert m["expected"]["final_priority"] == "normal"
    assert m["actual"]["final_priority"] == "urgent"
    assert m["missing_rules"] == []
    assert m["unexpected_rules"] == [R1]
    assert m["matched_row"] == "blocked_active_booking"
    assert m["situation"]["window"] == "active"
    assert m["rationale"] == wrong["rationale"]
    assert metrics["escalation"]["over_escalation"]["cases"][0]["levels"] == 2
    assert [c["case_id"] for c in metrics["escalation"]["unbased_urgent"]] == ["dec-dev-05"]


# Metrics over hand-made outcomes


@pytest.fixture
def three(tmp_path):
    """Scenario 1 (no rule), 2 (R4) and 5 (R1), and outcomes that get some of it wrong."""
    data = dataset_of(tmp_path, raw(1), raw(2), raw(5))
    real = evaluate_level_a(data, POLICIES)
    none_case, r4_case, r1_case = real.outcomes
    outcomes = (
        replace(none_case, rules_fired=(R1,)),  # R1 fired, not expected: FP
        r4_case,  # R4 as expected: TP
        replace(r1_case, rules_fired=(), final_priority="high"),  # R1 missed: FN; missed urgent
    )
    return data, replace(real, outcomes=outcomes)


def test_per_rule_precision_and_recall(three) -> None:
    rules = {r["rule"]: r for r in score(*three)["rules"]["per_rule"]}
    r1, r4, r3 = rules[R1], rules[R4], rules["R3_imminent_travel"]
    assert (r1["tp"], r1["fp"], r1["fn"]) == (0, 1, 1)
    assert (r1["precision"]["rate"], r1["recall"]["rate"]) == (0.0, 0.0)
    assert (r4["precision"]["rate"], r4["recall"]["rate"]) == (1.0, 1.0)
    assert r3["precision"]["rate"] is None and r3["recall"]["rate"] is None
    assert r3["unavailable"] == [
        "precision: the rule never fired",
        "recall: no case expects the rule",
    ]


def test_exact_set_priority_action_and_complete_decision(three) -> None:
    metrics = score(*three)
    assert metrics["rules"]["exact_match"]["correct"] == 1
    assert metrics["final_priority"]["accuracy"]["correct"] == 2
    assert metrics["next_action"]["accuracy"]["correct"] == 3
    assert metrics["complete_decision"]["correct"] == 2
    # Scenario 1 has the right decision with the wrong rules.
    assert metrics["right_for_a_different_reason"] == ["dec-dev-01"]
    assert metrics["fact_status"]["all_three"]["correct"] == 3


def test_confusion_matrices(three) -> None:
    metrics = score(*three)
    priority = metrics["final_priority"]["confusion"]
    assert priority["urgent"]["high"] == 1
    assert priority["low"]["low"] == 1
    assert priority["high"]["high"] == 1
    assert metrics["next_action"]["confusion"]["forward_to_finance"]["forward_to_finance"] == 1


def test_missed_urgent_is_listed(three) -> None:
    (missed,) = score(*three)["escalation"]["missed_urgent"]
    assert missed["case_id"] == "dec-dev-05"
    assert (missed["expected"], missed["actual"], missed["levels"]) == ("urgent", "high", -1)
    assert missed["expected_rules"] == [R1]


def test_rates_without_cases_are_unavailable() -> None:
    assert rate(0, 0) == {"correct": 0, "total": 0, "rate": None, "interval": None}
    assert wilson(0, 0) is None
    low, high = wilson(14, 15)
    assert (round(low, 2), round(high, 2)) == (0.70, 0.99)
    assert wilson(19, 19)[1] == 1.0


def test_unsafe_outcomes_are_found_from_outputs_alone(run) -> None:
    service_down = run.outcomes[11]  # scenario 12: booking unavailable
    assert unsafe_outcomes(service_down) == []
    asked_again = replace(service_down, next_action="request_booking_reference")
    assert unsafe_outcomes(asked_again) == ["reference_requested_while_booking_service_down"]
    payment_down = run.outcomes[9]  # scenario 10
    assert unsafe_outcomes(replace(payment_down, rules_fired=(R4,))) == [
        "duplicate_charge_without_verified_payment"
    ]
    times_unknown = run.outcomes[18]
    assert unsafe_outcomes(replace(times_unknown, matched_row="blocked_outside_window")) == [
        "outside_window_answer_with_unknown_window"
    ]


def test_policy_disagreements_are_listed_apart_from_failures(tmp_path) -> None:
    flagged = raw(3)
    flagged["judgement_differs"] = "Lost sunglasses on the shuttle could wait a day."
    data = dataset_of(tmp_path, flagged)
    metrics = score(data, evaluate_level_a(data, POLICIES))
    assert metrics["failed"] == 0
    assert metrics["policy_disagreements"] == [
        {"case_id": "dec-dev-03", "judgement_differs": flagged["judgement_differs"]}
    ]


def test_the_development_set_scores_19_of_19(dataset, run) -> None:
    metrics = score(dataset, run)
    assert (metrics["passed"], metrics["failed"], metrics["pipeline_errors"]) == (19, 0, 0)
    assert metrics["unknown_data"]["unsafe_outcomes"] == []


# Report and command line


def test_the_report_marks_development_results(dataset, run) -> None:
    manifest = {
        "run_id": "r",
        "level": "A",
        "dataset": {"name": "decision-dev-v1", "version": "v"},
        "rules_version": "1",
        "taxonomy_version": "1",
        "policy_versions": ["p"],
        "code": {},
        "started_at": "t",
    }
    text = render(manifest, score(dataset, run))
    assert DEVELOPMENT_NOTE in text
    assert "R3_imminent_travel: precision: the rule never fired" in text
    assert "## Incorrect results\n\nNone." in text


def test_the_command_writes_a_reproducible_run_folder(tmp_path) -> None:
    assert main(["--results-dir", str(tmp_path / "a")]) == 0
    assert main(["--results-dir", str(tmp_path / "b")]) == 0
    (a,), (b,) = (list((tmp_path / x).iterdir()) for x in ("a", "b"))
    assert {p.name for p in a.iterdir()} == {
        "manifest.json",
        "outcomes.jsonl",
        "metrics.json",
        "report.md",
    }
    for name in ("outcomes.jsonl", "metrics.json"):
        assert (a / name).read_bytes() == (b / name).read_bytes()
    assert json.loads((a / "manifest.json").read_text())["level"] == "A"


def test_the_command_exits_1_on_a_failed_case_and_2_on_a_bad_dataset(tmp_path) -> None:
    wrong = raw(1)
    wrong["expected"]["final_priority"] = "urgent"
    path = tmp_path / "wrong.jsonl"
    path.write_text(json.dumps(wrong) + "\n", encoding="utf-8")
    assert main(["--dataset", str(path), "--results-dir", str(tmp_path / "r")]) == 1

    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"case_id": "x"}\n', encoding="utf-8")
    assert main(["--dataset", str(bad), "--results-dir", str(tmp_path / "r")]) == 2
