"""The evaluation runner, with fake providers: provider-independent behaviour."""

import json
from pathlib import Path
from typing import Any

import pytest

from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.config import Settings
from supportpilot.domain.errors import (
    InvalidProviderOutputError,
    NoReplayRecordingError,
    ProviderUnavailableError,
)
from supportpilot.domain.models import RawInterpretation, TicketText
from supportpilot.domain.ports import ProviderResult, TokenUsage
from supportpilot.evaluation.dataset import load_dataset
from supportpilot.evaluation.report import render_markdown
from supportpilot.evaluation.run import main
from supportpilot.evaluation.runner import (
    MAX_CONSECUTIVE_UNAVAILABLE,
    CaseStatus,
    EvaluationAborted,
    EvaluationError,
    evaluate,
)
from supportpilot.evaluation.storage import RunWriter, prediction_record, read_predictions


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
    """Answers by ticket body; raises for bodies mapped to an exception. Remembers what it saw."""

    def __init__(
        self,
        answers: dict[str, dict | Exception],
        model: str = "fake-model",
        usage: TokenUsage | None = None,
    ) -> None:
        self.answers = answers
        self.model = model
        self.usage = usage
        self.seen: list[object] = []

    def interpret(self, ticket: TicketText) -> ProviderResult:
        self.seen.append(ticket)
        answer = self.answers[ticket.body]
        if isinstance(answer, Exception):
            raise answer
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(answer),
            model=self.model,
            prompt_version="p-1",
            usage=self.usage,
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


def test_the_provider_sees_only_ticket_text(small_dataset) -> None:
    answer = output("damage_incident", "vehicle_damage", "high")
    provider = ScriptedProvider({b: answer for b in ("gate", "dent", "boom")})

    evaluate(small_dataset, provider)

    assert provider.seen == [case.ticket for case in small_dataset.cases]
    for ticket in provider.seen:
        assert isinstance(ticket, TicketText)
        assert set(ticket.model_dump()) == {"subject", "body"}  # no labels, no email


def test_each_case_records_how_it_was_produced(small_dataset) -> None:
    usage = TokenUsage(input_tokens=900, output_tokens=200, total_tokens=1100)
    answer = output("damage_incident", "vehicle_damage", "high")
    provider = ScriptedProvider({b: answer for b in ("gate", "dent", "boom")}, usage=usage)
    ticks = iter([0.0, 1.25, 2.0, 2.5, 3.0, 3.1])

    run = evaluate(small_dataset, provider, clock=lambda: next(ticks))

    first = run.results[0]
    assert first.status == CaseStatus.OK
    assert (first.model, first.prompt_version, first.usage) == ("fake-model", "p-1", usage)
    assert [r.latency_ms for r in run.results] == [1250, 500, 100]
    reliability = run.metrics.reliability
    assert (reliability.ok, reliability.latency_p50_ms, reliability.latency_max_ms) == (
        3,
        500,
        1250,
    )
    assert (reliability.input_tokens, reliability.output_tokens) == (2700, 600)


def test_failures_are_kept_with_their_status_and_count_as_wrong(small_dataset) -> None:
    provider = ScriptedProvider(
        {
            "gate": ProviderUnavailableError("OpenAI returned HTTP 503"),
            "dent": InvalidProviderOutputError("OpenAI model refused (response resp_1)."),
            "boom": output("damage_incident", "vehicle_damage", "high"),
        }
    )

    run = evaluate(small_dataset, provider)

    assert [r.status for r in run.results] == [
        CaseStatus.UNAVAILABLE,
        CaseStatus.INVALID_OUTPUT,
        CaseStatus.OK,
    ]
    assert run.results[0].prediction is None
    assert run.results[0].error == "ProviderUnavailableError"
    assert run.results[1].error_detail == "OpenAI model refused (response resp_1)."
    assert run.metrics.category.missing == 2
    assert run.metrics.category.accuracy == pytest.approx(1 / 3)
    assert run.metrics.urgent.recall == 0.0  # the only urgent case had no prediction
    reliability = run.metrics.reliability
    assert reliability.invalid_output_rate == pytest.approx(1 / 3)
    assert reliability.unavailable_rate == pytest.approx(1 / 3)


def test_repeated_unavailability_aborts_the_run(tmp_path: Path) -> None:
    bodies = [f"ticket {n}" for n in range(MAX_CONSECUTIVE_UNAVAILABLE + 2)]
    path = tmp_path / "set.jsonl"
    path.write_text(
        "\n".join(
            json.dumps(case(f"c-{n}", body, "general", "general_question", "low"))
            for n, body in enumerate(bodies)
        )
    )
    answers: dict[str, dict | Exception] = {
        body: ProviderUnavailableError("HTTP 429 (insufficient_quota)") for body in bodies
    }
    recorded: list[object] = []

    with pytest.raises(EvaluationAborted, match="unavailable for 3 cases") as aborted:
        evaluate(load_dataset(path), ScriptedProvider(answers), on_result=recorded.append)

    assert len(aborted.value.results) == MAX_CONSECUTIVE_UNAVAILABLE
    assert len(recorded) == MAX_CONSECUTIVE_UNAVAILABLE  # every attempted case was saved


# Replay protection (ADR 0008)


def test_the_replay_provider_is_refused_before_any_call(small_dataset) -> None:
    replay = ReplayInterpretationProvider(Settings().recordings_dir)

    with pytest.raises(EvaluationError, match="replay"):
        evaluate(small_dataset, replay)


def test_a_missing_replay_recording_stops_the_run(small_dataset) -> None:
    # A replay provider hidden behind another object: its first case has no recording.
    provider = ScriptedProvider({"gate": NoReplayRecordingError("no recording")})

    with pytest.raises(EvaluationError, match="replay"):
        evaluate(small_dataset, provider)


def test_replay_output_is_refused(small_dataset) -> None:
    answer = output("arrival_access", "entry_refused", "urgent")
    provider = ScriptedProvider({b: answer for b in ("gate", "dent", "boom")}, model="replay:x")

    with pytest.raises(EvaluationError, match="replay"):
        evaluate(small_dataset, provider)


def test_the_command_line_has_no_replay_choice(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["--provider", "replay", "--results-dir", str(tmp_path)])


# Stored predictions


def test_prediction_records_hold_no_expected_labels(small_dataset) -> None:
    provider = ScriptedProvider(
        {
            "gate": ProviderUnavailableError("down"),
            "dent": output("damage_incident", "vehicle_damage", "high"),
            "boom": output("damage_incident", "vehicle_damage", "high"),
        }
    )
    run = evaluate(small_dataset, provider)

    ok = prediction_record(run.results[1], provider="fake")
    failed = prediction_record(run.results[0], provider="fake")

    assert "expected" not in ok
    assert ok["status"] == "ok"
    assert ok["provider"] == "fake"
    assert ok["model"] == "fake-model"
    assert ok["prediction"]["subcategory"] == "vehicle_damage"
    assert failed["prediction"] is None
    assert failed["error"] == {"type": "ProviderUnavailableError", "kind": None, "detail": "down"}


def test_run_writer_saves_each_case_and_the_outcome(tmp_path: Path, small_dataset) -> None:
    answer = output("damage_incident", "vehicle_damage", "high")
    provider = ScriptedProvider({b: answer for b in ("gate", "dent", "boom")})
    writer = RunWriter(tmp_path / "run-1", {"run_id": "run-1"}, provider="fake")

    run = evaluate(small_dataset, provider, on_result=writer.record)
    writer.finish("completed", run.metrics)

    lines = read_predictions(tmp_path / "run-1")
    assert [line["case_id"] for line in lines] == ["c-1", "c-2", "c-3"]
    manifest = json.loads((tmp_path / "run-1" / "manifest.json").read_text())
    assert manifest["outcome"] == "completed"
    metrics = json.loads((tmp_path / "run-1" / "metrics.json").read_text())
    assert metrics["category"]["accuracy"] == pytest.approx(2 / 3)
    assert metrics["reliability"]["invalid_output_rate"] == 0.0


def test_a_run_folder_is_never_overwritten(tmp_path: Path) -> None:
    RunWriter(tmp_path / "run-1", {}, provider="fake")
    with pytest.raises(FileExistsError):
        RunWriter(tmp_path / "run-1", {}, provider="fake")


def test_report_contains_the_run(small_dataset) -> None:
    provider = ScriptedProvider(
        {
            "gate": output("arrival_access", "entry_refused", "high"),
            "dent": output("damage_incident", "vehicle_damage", "high"),
            "boom": ProviderUnavailableError("down"),
        }
    )
    run = evaluate(small_dataset, provider)

    report = render_markdown(run, notes="## Notes\n\nHand-written.", run_id="r-1", provider="x")
    for section in (
        "## Run",
        "## Overall metrics",
        "## Reliability, latency and tokens",
        "## Per category",
        "## Category confusion matrix",
        "## Failures",
        "## Notes",
    ):
        assert section in report
    assert small_dataset.version in report
    assert "`r-1`" in report
    assert "### Missed urgent tickets (1)" in report
    assert "no prediction: unavailable (ProviderUnavailableError)" in report
    assert "| Tokens | not reported by this provider |" in report
