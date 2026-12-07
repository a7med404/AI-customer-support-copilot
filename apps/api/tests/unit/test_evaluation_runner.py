"""The evaluation runner, with fake providers: provider-independent behaviour."""

import json
from pathlib import Path
from typing import Any

import pytest

from supportpilot.domain.errors import ProviderUnavailableError
from supportpilot.domain.models import RawInterpretation, TicketText
from supportpilot.domain.ports import ProviderResult
from supportpilot.evaluation.dataset import load_dataset
from supportpilot.evaluation.report import render_markdown, results_as_json
from supportpilot.evaluation.run import main
from supportpilot.evaluation.runner import EvaluationError, evaluate


def case(case_id: str, body: str, category: str, subcategory: str, priority: str) -> dict:
    return {
        "case_id": case_id,
        "origin": "hand_written",
        "request": {
            "channel": "chat",
            "body": body,
            "customer_email": "a@example.com",
            "received_at": "2026-12-05T09:00:00Z",
        },
        "expected": {
            "category": category,
            "subcategory": subcategory,
            "intent": "report_problem",
            "sentiment": "negative",
            "priority": priority,
        },
    }


@pytest.fixture
def small_dataset(tmp_path: Path):
    path = tmp_path / "small.jsonl"
    cases = [
        case("c-1", "gate", "arrival_access", "entry_refused", "urgent"),
        case("c-2", "dent", "damage_incident", "vehicle_damage", "high"),
        case("c-3", "boom", "damage_incident", "vehicle_damage", "high"),
    ]
    path.write_text("\n".join(json.dumps(c) for c in cases) + "\n")
    return load_dataset(path)


def output(category: str, subcategory: str, priority: str) -> dict[str, Any]:
    return {
        "summary": "s",
        "category": category,
        "subcategory": subcategory,
        "intent": "report_problem",
        "sentiment": "negative",
        "priority_suggestion": {"level": priority, "reason": "r"},
        "entities": {
            "booking_reference": None,
            "airport": None,
            "car_park": None,
            "flight_time": None,
            "flight_number": None,
            "licence_plate": None,
            "dates": [],
            "amounts": [],
        },
    }


class ScriptedProvider:
    """Answers by ticket body; raises for bodies mapped to an exception."""

    def __init__(self, answers: dict[str, dict | Exception], model: str = "fake-model") -> None:
        self.answers = answers
        self.model = model

    def interpret(self, ticket: TicketText) -> ProviderResult:
        answer = self.answers[ticket.body]
        if isinstance(answer, Exception):
            raise answer
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(answer),
            model=self.model,
            prompt_version="p-1",
        )


def test_scores_any_provider(small_dataset) -> None:
    provider = ScriptedProvider(
        {
            "gate": output("arrival_access", "entry_refused", "urgent"),
            "dent": output("damage_incident", "vehicle_damage", "high"),
            "boom": output("arrival_access", "entry_refused", "urgent"),
        }
    )

    run = evaluate(small_dataset, provider)

    assert run.model == "fake-model"
    assert run.prompt_version == "p-1"
    assert run.dataset_version == small_dataset.version
    assert run.metrics.category.accuracy == pytest.approx(2 / 3)
    assert run.metrics.urgent.recall == 1.0
    assert run.metrics.urgent.precision == 0.5


def test_provider_errors_become_missing_predictions(small_dataset) -> None:
    provider = ScriptedProvider(
        {
            "gate": ProviderUnavailableError("down"),
            "dent": output("damage_incident", "vehicle_damage", "high"),
            "boom": output("damage_incident", "vehicle_damage", "high"),
        }
    )

    run = evaluate(small_dataset, provider)

    assert run.results[0].prediction is None
    assert run.results[0].error == "ProviderUnavailableError"
    assert run.metrics.category.missing == 1
    assert run.metrics.urgent.recall == 0.0  # the only urgent case had no prediction
    assert run.metrics.booking_reference_accuracy == pytest.approx(2 / 3)


def test_refuses_replay_mode(small_dataset) -> None:
    answer = output("arrival_access", "entry_refused", "urgent")
    provider = ScriptedProvider({b: answer for b in ("gate", "dent", "boom")}, model="replay:x")

    with pytest.raises(EvaluationError, match="replay"):
        evaluate(small_dataset, provider)


def test_report_and_results_contain_the_run(small_dataset) -> None:
    provider = ScriptedProvider(
        {
            "gate": output("arrival_access", "entry_refused", "high"),
            "dent": output("damage_incident", "vehicle_damage", "high"),
            "boom": ProviderUnavailableError("down"),
        }
    )
    run = evaluate(small_dataset, provider)

    report = render_markdown(run, notes="## Notes\n\nHand-written.")
    for section in (
        "## Run",
        "## Overall metrics",
        "## Per category",
        "## Category confusion matrix",
        "## Failures",
        "## Notes",
    ):
        assert section in report
    assert small_dataset.version in report
    assert "### Missed urgent tickets (1)" in report
    assert "no prediction (ProviderUnavailableError)" in report

    raw = results_as_json(run)
    assert [c["case_id"] for c in raw["cases"]] == ["c-1", "c-2", "c-3"]
    assert raw["cases"][2]["prediction"] is None


def test_command_line_writes_report_and_results(tmp_path: Path) -> None:
    report = tmp_path / "report.md"

    assert main(["--report", str(report), "--results-dir", str(tmp_path / "results")]) == 0

    assert "keyword-baseline" in report.read_text()
    assert "How to read these numbers" in report.read_text()
    assert len(list((tmp_path / "results").glob("*.json"))) == 1
