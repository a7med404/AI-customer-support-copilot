"""Consistency, latency and reliability experiment. OpenAI is never called: providers are
scripted, and the command-line test gives the real SDK client a fake HTTP transport."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import pytest
from openai import OpenAI

from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.config import Settings
from supportpilot.domain.errors import InvalidProviderOutputError, ProviderUnavailableError
from supportpilot.domain.models import RawInterpretation, TicketText
from supportpilot.domain.ports import ProviderResult, TokenUsage
from supportpilot.domain.taxonomy import Category, Priority
from supportpilot.evaluation import run as run_module
from supportpilot.evaluation.consistency import (
    DEFAULT_SUBSET,
    SubsetError,
    analyse,
    load_subset,
    main,
    run_repetitions,
)
from supportpilot.evaluation.consistency_report import render_consistency
from supportpilot.evaluation.dataset import Dataset, load_dataset
from supportpilot.evaluation.runner import EvaluationAborted, EvaluationError

REPO = Path(__file__).resolve().parents[4]
DATASET = REPO / "data" / "evaluation" / "development-v1.jsonl"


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


GATE = output("arrival_access", "entry_refused", "urgent")
DENT_HIGH = output("damage_incident", "vehicle_damage", "high")
DENT_NORMAL = output("damage_incident", "vehicle_damage", "normal")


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
def dataset(tmp_path: Path) -> Dataset:
    path = tmp_path / "small.jsonl"
    cases = [
        case("c-1", "gate", "arrival_access", "entry_refused", "urgent"),
        case("c-2", "dent", "damage_incident", "vehicle_damage", "high"),
        case("c-3", "boom", "damage_incident", "vehicle_damage", "high"),
    ]
    path.write_text("\n".join(json.dumps(c) for c in cases) + "\n")
    return load_dataset(path)


def write_subset(tmp_path: Path, dataset: Dataset, ids: list[str], **changes: Any) -> Path:
    path = tmp_path / "subset.json"
    data = {
        "name": "test-subset",
        "dataset": dataset.name,
        "dataset_version": dataset.version,
        "cases": [{"case_id": i, "why": f"reason {i}"} for i in ids],
        **changes,
    }
    path.write_text(json.dumps(data))
    return path


class SequenceProvider:
    """Answers each ticket body from a list, one entry per call (repetition)."""

    def __init__(self, answers: dict[str, list[dict | Exception]]) -> None:
        self.answers = answers
        self.calls: Counter[str] = Counter()
        self.seen: list[object] = []

    def interpret(self, ticket: TicketText) -> ProviderResult:
        self.seen.append(ticket)
        answer = self.answers[ticket.body][self.calls[ticket.body]]
        self.calls[ticket.body] += 1
        if isinstance(answer, Exception):
            raise answer
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(answer),
            model="fake-model",
            prompt_version="p-1",
            usage=TokenUsage(input_tokens=100, output_tokens=20, total_tokens=120),
        )


def collect(subset, provider, repetitions=3, clock=None) -> list[dict]:
    attempts: list[dict] = []
    run_repetitions(subset, provider, "fake", repetitions, attempts.append, clock=clock)
    return attempts


# Subset


def test_the_committed_subset_is_representative() -> None:
    subset = load_subset(DEFAULT_SUBSET, load_dataset(DATASET))
    cases = subset.dataset.cases

    assert 10 <= len(cases) <= 15
    assert {c.expected.category for c in cases} == set(Category)
    assert {c.expected.priority for c in cases} == set(Priority)
    assert sum(c.expected.priority == Priority.URGENT for c in cases) >= 3
    tags = {tag for c in cases for tag in c.tags}
    assert {"short", "overlap", "adversarial", "language"} <= tags
    assert all(subset.reasons[c.case_id] for c in cases)


@pytest.mark.parametrize(
    ("ids", "changes", "match"),
    [
        pytest.param(["c-1", "c-9"], {}, "unknown", id="unknown case"),
        pytest.param(["c-1", "c-1"], {}, "duplicate", id="duplicate case"),
        pytest.param(["c-1"], {"dataset_version": "old"}, "version", id="other dataset version"),
    ],
)
def test_bad_subsets_are_refused(
    tmp_path: Path, dataset: Dataset, ids: list[str], changes: dict, match: str
) -> None:
    with pytest.raises(SubsetError, match=match):
        load_subset(write_subset(tmp_path, dataset, ids, **changes), dataset)


# Repetitions


def test_attempts_are_numbered_by_repetition_and_ticket(tmp_path: Path, dataset: Dataset) -> None:
    subset = load_subset(write_subset(tmp_path, dataset, ["c-1", "c-2"]), dataset)
    provider = SequenceProvider({"gate": [GATE] * 3, "dent": [DENT_HIGH] * 3})

    attempts = collect(subset, provider)

    assert [(a["attempt"], a["repetition"], a["case_id"]) for a in attempts] == [
        (1, 1, "c-1"),
        (2, 1, "c-2"),
        (3, 2, "c-1"),
        (4, 2, "c-2"),
        (5, 3, "c-1"),
        (6, 3, "c-2"),
    ]
    assert all(isinstance(t, TicketText) for t in provider.seen)  # never the labels
    assert "expected" not in attempts[0]


def test_the_replay_provider_is_refused(tmp_path: Path, dataset: Dataset) -> None:
    subset = load_subset(write_subset(tmp_path, dataset, ["c-1"]), dataset)

    with pytest.raises(EvaluationError, match="replay"):
        collect(subset, ReplayInterpretationProvider(Settings().recordings_dir))


def test_repeated_provider_errors_stop_the_experiment(tmp_path: Path, dataset: Dataset) -> None:
    subset = load_subset(write_subset(tmp_path, dataset, ["c-1", "c-2", "c-3"]), dataset)
    down = ProviderUnavailableError("HTTP 429")
    provider = SequenceProvider({"gate": [down], "dent": [down], "boom": [down]})
    attempts: list[dict] = []

    with pytest.raises(EvaluationAborted):
        run_repetitions(subset, provider, "fake", 3, attempts.append)

    assert [a["status"] for a in attempts] == ["unavailable"] * 3  # every attempt was kept


# Analysis


@pytest.fixture
def mixed(tmp_path: Path, dataset: Dataset):
    """c-1 identical; c-2 priority flips; c-3 has a refusal, a truncation and a success."""
    subset = load_subset(write_subset(tmp_path, dataset, ["c-1", "c-2", "c-3"]), dataset)
    provider = SequenceProvider(
        {
            "gate": [GATE] * 3,
            "dent": [DENT_HIGH, DENT_NORMAL, DENT_HIGH],
            "boom": [
                InvalidProviderOutputError("refused", kind="refusal"),
                InvalidProviderOutputError("cut off", kind="truncated"),
                DENT_HIGH,
            ],
        }
    )
    # Each attempt's clock is read twice (start, end): latencies 100, 200, ..., 900 ms.
    ticks = iter(t for n in range(1, 10) for t in (0.0, n / 10))
    attempts = collect(subset, provider, clock=lambda: next(ticks))
    return subset, attempts


def test_agreement_is_over_complete_tickets_per_field(mixed) -> None:
    subset, attempts = mixed

    result = analyse(subset, attempts, repetitions=3)

    consistency = result["consistency"]
    assert consistency["identical"] == ["c-1"]
    assert consistency["differing"] == ["c-2"]
    assert consistency["incomplete"] == ["c-3"]  # failed attempts: listed, not dropped
    assert consistency["agreement"]["category"] == {"agreeing": 2, "complete": 2, "rate": 1.0}
    assert consistency["agreement"]["priority"] == {"agreeing": 1, "complete": 2, "rate": 0.5}
    tickets = {t["case_id"]: t for t in result["tickets"]}
    assert tickets["c-2"]["changed_fields"] == ["priority"]
    assert [r["labels"]["priority"] for r in tickets["c-2"]["runs"]] == ["high", "normal", "high"]


def test_latency_keeps_successful_and_failed_attempts_apart(mixed) -> None:
    subset, attempts = mixed
    # attempt order: rep1 c-1,c-2,c-3(refusal); rep2 c-1,c-2,c-3(truncated); rep3 c-1,c-2,c-3
    latency = analyse(subset, attempts, repetitions=3)["latency"]

    assert latency["failed"] == {
        "count": 2,
        "mean_ms": 450,
        "p50_ms": 300,
        "p95_ms": 600,
        "min_ms": 300,
        "max_ms": 600,
    }
    assert latency["successful"]["count"] == 7
    assert latency["successful"]["min_ms"] == 100
    assert latency["successful"]["max_ms"] == 900


def test_reliability_rates_by_failure_kind(mixed) -> None:
    subset, attempts = mixed

    result = analyse(subset, attempts, repetitions=3)

    reliability = result["reliability"]
    assert reliability["attempts"] == 9
    assert reliability["successful"] == 7
    assert reliability["refusal_count"] == 1
    assert reliability["truncated_count"] == 1
    assert reliability["unavailable_count"] == 0
    assert reliability["invalid_structured_output_count"] == 0
    rates = [reliability[k] for k in reliability if k.endswith("_rate")]
    assert sum(rates) == pytest.approx(1.0)
    assert [f["kind"] for f in result["failures"]] == ["refusal", "truncated"]
    assert result["usage"] == {
        "attempts_reporting_usage": 7,
        "input_tokens": 700,
        "output_tokens": 140,
    }


# Command line, with a fake OpenAI server


def fake_openai() -> OpenAI:
    """Valid answers, except the Dutch ticket (ev-045): its third attempt gets prose twice, so
    the corrective retry fails too."""
    calls: Counter[str] = Counter()

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(json.loads(request.content)["input"][0]["content"])["body"]
        calls[body] += 1
        text = json.dumps(output("general", "general_question", "low"))
        if body == "Ik wil graag informatie." and calls[body] in (3, 4):
            text = "Sorry, I can only help in English."
        return httpx.Response(
            200,
            json={
                "id": "resp_1",
                "object": "response",
                "created_at": 1,
                "model": "test-model-2026-01-01",
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "id": "msg_1",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "output_text", "text": text, "annotations": []}],
                    }
                ],
                "usage": {"input_tokens": 2000, "output_tokens": 200, "total_tokens": 2200},
            },
        )

    return OpenAI(
        api_key="sk-test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_without_live_nothing_is_called(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def must_not_build(*args: Any) -> None:
        raise AssertionError("an OpenAI client was built without --live")

    monkeypatch.setattr(run_module, "build_openai_client", must_not_build)

    assert main(["--results-dir", str(tmp_path)]) == 2
    assert main(["--live", "--max-calls", "10", "--results-dir", str(tmp_path)]) == 2
    assert main(["--live", "--repetitions", "1", "--results-dir", str(tmp_path)]) == 2
    assert list(tmp_path.iterdir()) == []


def test_live_experiment_records_every_attempt_and_reports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("SUPPORTPILOT_OPENAI_MODEL", "test-model")
    monkeypatch.setattr(run_module, "build_openai_client", lambda *args: fake_openai())

    assert main(["--live", "--results-dir", str(tmp_path)]) == 0

    (directory,) = list(tmp_path.iterdir())
    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["kind"] == "consistency"
    assert manifest["repetitions"] == 3
    assert manifest["concurrency"] == 1
    assert manifest["outcome"] == "completed"
    assert len(manifest["subset"]["case_ids"]) == 15
    attempts = [json.loads(x) for x in (directory / "attempts.jsonl").read_text().splitlines()]
    assert len(attempts) == 45
    assert [a["attempt"] for a in attempts] == list(range(1, 46))

    report = json.loads((directory / "report.json").read_text())
    assert report["reliability"]["invalid_structured_output_count"] == 1
    assert report["consistency"]["incomplete"] == ["ev-045"]
    assert report["failures"][0]["case_id"] == "ev-045"
    assert report["failures"][0]["error"]["kind"] == "not_json"
    failed = next(a for a in attempts if a["status"] != "ok")
    assert failed["attempts"] == 2  # the corrective retry is recorded, not hidden
    assert report["reliability"]["retried"] == 1
    assert report["reliability"]["model_calls"] == 46
    assert report["usage"]["input_tokens"] == 44 * 2000
    markdown = (directory / "report.md").read_text()
    for section in (
        "## Experiment",
        "## Consistency",
        "## Selected tickets",
        "## Latency",
        "## Reliability",
        "## Token usage",
        "## Failed attempts",
        "## Limitations",
    ):
        assert section in markdown

    # Re-analysing the stored attempts reproduces the report exactly, without any call.
    monkeypatch.setattr(run_module, "build_openai_client", lambda *args: 1 / 0)
    before = (directory / "report.json").read_bytes(), markdown.encode()
    assert main(["--from", str(directory)]) == 0
    after = (directory / "report.json").read_bytes(), (directory / "report.md").read_bytes()
    assert before == after


def test_report_renders_without_differences_or_failures(tmp_path: Path, dataset: Dataset) -> None:
    subset = load_subset(write_subset(tmp_path, dataset, ["c-1"]), dataset)
    attempts = collect(subset, SequenceProvider({"gate": [GATE] * 3}))
    report = {
        "experiment": {
            "experiment_id": "x",
            "configured_model": "m",
            "dataset": {"name": dataset.name, "version": dataset.version},
            "subset": {"name": "test-subset", "sha256": "0" * 64, "case_ids": ["c-1"]},
            "repetitions": 3,
            "planned_calls": 3,
            "taxonomy_version": "1",
            "started_at": "t",
            "outcome": "completed",
            "answering_models": ["fake-model"],
        },
        **analyse(subset, attempts, repetitions=3),
    }

    markdown = render_consistency(report)

    assert "| Category | 1 of 1 | 100% |" in markdown
    assert "## Failed attempts\n\nNone." in markdown
