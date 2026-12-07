"""Comparing two stored runs: matching, failures, metrics, reports and reproducibility."""

import json
from pathlib import Path
from typing import Any

import pytest

from supportpilot.evaluation.compare import (
    ComparisonError,
    compare,
    load_run,
    macro_average,
    main,
)
from supportpilot.evaluation.compare_report import render_comparison
from supportpilot.evaluation.dataset import Dataset, load_dataset
from supportpilot.evaluation.metrics import classification_report

REPO = Path(__file__).resolve().parents[4]
REAL_RUNS = REPO / "docs" / "evaluation-reports" / "runs"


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
        case("c-3", "invoice", "payment", "invoice_request", "low"),
    ]
    path.write_text("\n".join(json.dumps(c) for c in cases) + "\n")
    return load_dataset(path)


def prediction(category: str, subcategory: str, priority: str) -> dict[str, Any]:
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


def ok(case_id: str, *labels: str) -> dict[str, Any]:
    return {"case_id": case_id, "status": "ok", "model": "m", "prediction": prediction(*labels)}


def failed(case_id: str, status: str = "invalid_output") -> dict[str, Any]:
    return {
        "case_id": case_id,
        "status": status,
        "model": None,
        "prediction": None,
        "error": {"type": "InvalidProviderOutputError", "detail": "x"},
    }


def write_run(
    root: Path,
    name: str,
    source: Dataset,
    lines: list[dict[str, Any]],
    **manifest: Any,
) -> Path:
    directory = root / name
    directory.mkdir()
    (directory / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": name,
                "provider": name,
                "taxonomy_version": "1",
                "dataset": {"name": source.name, "version": source.version, "cases": 3},
                **manifest,
            }
        )
    )
    (directory / "predictions.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    return directory


ALL_RIGHT = [
    ("c-1", "arrival_access", "entry_refused", "urgent"),
    ("c-2", "damage_incident", "vehicle_damage", "high"),
    ("c-3", "payment", "invoice_request", "low"),
]


@pytest.fixture
def runs(tmp_path: Path, dataset: Dataset) -> tuple[Path, Path]:
    a = write_run(tmp_path, "a", dataset, [ok(*row) for row in ALL_RIGHT])
    b = write_run(
        tmp_path,
        "b",
        dataset,
        [
            # Written out of order: matching is by case ID, not position.
            ok("c-3", "general", "general_question", "low"),
            ok("c-2", "damage_incident", "vehicle_damage", "normal"),
            ok("c-1", "arrival_access", "entry_refused", "high"),
        ],
    )
    return a, b


# Matching


def test_predictions_are_matched_by_case_id(dataset: Dataset, runs: tuple[Path, Path]) -> None:
    result = compare(dataset, load_run(runs[0]), load_run(runs[1]))

    rows = {row["case_id"]: row for row in result["cases"]}
    assert rows["c-1"]["b"]["priority"] == "high"
    assert rows["c-3"]["b"]["category"] == "general"
    assert result["systems"]["a"]["metrics"]["category"]["accuracy"] == 1.0
    assert result["systems"]["b"]["metrics"]["category"]["accuracy"] == pytest.approx(2 / 3)


def test_missing_predictions_are_reported_and_counted_wrong(
    tmp_path: Path, dataset: Dataset, runs: tuple[Path, Path]
) -> None:
    partial = write_run(tmp_path, "partial", dataset, [ok(*ALL_RIGHT[1]), ok(*ALL_RIGHT[2])])

    result = compare(dataset, load_run(partial), load_run(runs[1]))

    system = result["systems"]["a"]
    assert system["missing"] == ["c-1"]
    assert system["metrics"]["missing"] == 1
    assert system["metrics"]["category"]["accuracy"] == pytest.approx(2 / 3)
    # c-1 is the urgent case: no prediction is a missed urgent ticket.
    assert system["metrics"]["urgent"]["caught"] == 0
    assert system["priority_mistakes"]["missed_urgent"][0]["status"] == "missing"


def test_failed_predictions_are_kept_and_counted_wrong(
    tmp_path: Path, dataset: Dataset, runs: tuple[Path, Path]
) -> None:
    lines = [ok(*ALL_RIGHT[0]), failed("c-2"), failed("c-3", "unavailable")]
    run = write_run(tmp_path, "failing", dataset, lines)

    result = compare(dataset, load_run(run), load_run(runs[1]))

    system = result["systems"]["a"]
    assert [f["case_id"] for f in system["failed"]] == ["c-2", "c-3"]
    assert system["missing"] == []
    reliability = system["metrics"]["reliability"]
    assert reliability["invalid_output_rate"] == pytest.approx(1 / 3)
    assert reliability["unavailable_rate"] == pytest.approx(1 / 3)
    assert system["metrics"]["category"]["accuracy"] == pytest.approx(1 / 3)
    assert system["metrics"]["category"]["missing"] == 2


def test_duplicate_predictions_are_refused(tmp_path: Path, dataset: Dataset) -> None:
    run = write_run(tmp_path, "dup", dataset, [ok(*ALL_RIGHT[0]), ok(*ALL_RIGHT[0])])

    with pytest.raises(ComparisonError, match="duplicate case_id c-1"):
        load_run(run)


@pytest.mark.parametrize(
    ("change", "match"),
    [
        pytest.param({"dataset": {"version": "other"}}, "dataset version", id="dataset version"),
        pytest.param({"taxonomy_version": "2"}, "taxonomy", id="taxonomy version"),
    ],
)
def test_runs_on_different_versions_are_refused(
    tmp_path: Path, dataset: Dataset, runs: tuple[Path, Path], change: dict, match: str
) -> None:
    other = write_run(tmp_path, "other", dataset, [ok(*row) for row in ALL_RIGHT], **change)

    with pytest.raises(ComparisonError, match=match):
        compare(dataset, load_run(runs[0]), load_run(other))


@pytest.mark.parametrize(
    ("line", "match"),
    [
        pytest.param(ok("c-9", *ALL_RIGHT[0][1:]), "not in the dataset", id="unknown case"),
        pytest.param({"case_id": "c-1", "status": "skipped"}, "unknown status", id="bad status"),
        pytest.param(
            {"case_id": "c-1", "status": "ok", "prediction": {"category": "x"}},
            "invalid prediction",
            id="ok without a valid prediction",
        ),
    ],
)
def test_bad_prediction_lines_are_refused(
    tmp_path: Path, dataset: Dataset, runs: tuple[Path, Path], line: dict, match: str
) -> None:
    with pytest.raises(ComparisonError, match=match):
        run = write_run(tmp_path, "bad", dataset, [line])
        compare(dataset, load_run(run), load_run(runs[1]))


# Metrics and error analysis


def test_macro_precision_and_recall_average_expected_labels_only() -> None:
    # expected a a b ; predicted a b b ; label c never expected or predicted
    report = classification_report(list("aab"), list("abb"), ["a", "b", "c"])
    # a: P 1, R 0.5 ; b: P 0.5, R 1
    assert macro_average(report, "precision") == pytest.approx(0.75)
    assert macro_average(report, "recall") == pytest.approx(0.75)


def test_agreement_buckets(dataset: Dataset, runs: tuple[Path, Path]) -> None:
    result = compare(dataset, load_run(runs[0]), load_run(runs[1]))

    assert result["agreement"]["category"] == {
        "both_correct": ["c-1", "c-2"],
        "only_a": ["c-3"],
        "only_b": [],
        "both_wrong": [],
    }
    assert result["agreement"]["priority"]["only_a"] == ["c-1", "c-2"]


def test_priority_mistakes_by_kind(dataset: Dataset, runs: tuple[Path, Path]) -> None:
    mistakes = compare(dataset, load_run(runs[0]), load_run(runs[1]))["systems"]["b"][
        "priority_mistakes"
    ]

    assert [m["case_id"] for m in mistakes["missed_urgent"]] == ["c-1"]
    assert mistakes["missed_urgent"][0]["predicted"] == "high"
    assert [(m["case_id"], m["levels"]) for m in mistakes["under_called"]] == [("c-2", -1)]
    assert mistakes["false_urgent"] == []
    assert mistakes["over_called"] == []


# Reports and reproducibility


def test_reports_carry_versions_metrics_failures_and_limitations(
    tmp_path: Path, dataset: Dataset, runs: tuple[Path, Path]
) -> None:
    run_a = write_run(
        tmp_path,
        "openai",
        dataset,
        [ok(*ALL_RIGHT[0]), failed("c-2"), ok(*ALL_RIGHT[2])],
        configured_model="test-model",
        prompt_version="analyze-v2",
        started_at="2026-12-07T15:00:00+00:00",
    )
    result = compare(dataset, load_run(run_a), load_run(runs[1]))

    json.dumps(result)  # machine-readable as plain JSON
    report = render_comparison(result, dataset)
    for text in (
        "## Inputs",
        "## Metrics",
        "## Per category",
        "## Confusion matrices",
        "## Who got it right",
        "## Priority mistakes",
        "## Missing and failed predictions",
        "## Limitations",
        dataset.version,
        "openai (test-model)",
        "`analyze-v2`",
        "2026-12-07T15:00:00+00:00",
        "c-2 (invalid_output)",
        "Same-author bias in the keyword baseline",
    ):
        assert text in report, text


def test_the_same_inputs_give_identical_output(
    tmp_path: Path, runs: tuple[Path, Path], dataset: Dataset
) -> None:
    dataset_path = tmp_path / "small.jsonl"
    outputs = []
    for attempt in (1, 2):
        json_path, report_path = tmp_path / f"c{attempt}.json", tmp_path / f"c{attempt}.md"
        args = [str(runs[0]), str(runs[1]), "--dataset", str(dataset_path)]
        assert main([*args, "--json", str(json_path), "--report", str(report_path)]) == 0
        outputs.append((json_path.read_bytes(), report_path.read_bytes()))

    assert outputs[0] == outputs[1]


def test_comparison_of_the_committed_runs_matches_their_own_metrics() -> None:
    """The comparison recomputes metrics from stored predictions; they must agree with the
    metrics each run computed when it ran."""
    dataset = load_dataset(REPO / "data" / "evaluation" / "development-v1.jsonl")
    # Evaluation runs only (the consistency experiment's folder has attempts, not predictions).
    directories = sorted(path.parent for path in REAL_RUNS.glob("*/predictions.jsonl"))
    assert len(directories) == 2
    result = compare(dataset, load_run(directories[0]), load_run(directories[1]))

    for key, directory in zip(("a", "b"), directories, strict=True):
        stored = json.loads((directory / "metrics.json").read_text())
        compared = result["systems"][key]["metrics"]
        for label in ("category", "subcategory", "intent", "sentiment", "priority"):
            assert compared[label]["accuracy"] == stored[label]["accuracy"], (key, label)
            assert compared[label]["macro_f1"] == stored[label]["macro_f1"], (key, label)
        assert compared["urgent"] == stored["urgent"]
