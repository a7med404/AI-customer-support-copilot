"""The development dataset and its validation."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from supportpilot.domain.taxonomy import Category, Priority, Sentiment, Subcategory
from supportpilot.evaluation.dataset import DatasetError, load_dataset

REPO = Path(__file__).resolve().parents[4]
DATASET = REPO / "data" / "evaluation" / "development-v1.jsonl"
RECORDINGS = REPO / "data" / "recordings"


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATASET)


def test_has_about_50_valid_cases(dataset) -> None:
    assert len(dataset.cases) == 50


def test_covers_every_category_and_subcategory(dataset) -> None:
    assert {c.expected.category for c in dataset.cases} == set(Category)
    assert {c.expected.subcategory for c in dataset.cases} == set(Subcategory)


def test_covers_every_sentiment_and_priority(dataset) -> None:
    assert {c.expected.sentiment for c in dataset.cases} == set(Sentiment)
    priorities = Counter(c.expected.priority for c in dataset.cases)
    assert set(priorities) == set(Priority)
    assert priorities[Priority.URGENT] >= 5


def test_includes_edge_cases(dataset) -> None:
    tags = {tag for c in dataset.cases for tag in c.tags}
    for required in ("overlap", "multi_issue", "adversarial", "not_urgent", "short"):
        assert required in tags


def test_is_separate_from_the_replay_recordings(dataset) -> None:
    recorded = {
        json.loads(path.read_text())["ticket"]["body"] for path in RECORDINGS.glob("*.json")
    }
    assert not recorded & {c.request.body for c in dataset.cases}


def test_version_is_a_stable_content_hash(dataset) -> None:
    assert load_dataset(DATASET).version == dataset.version
    assert len(dataset.version) == 12


# Validation of malformed datasets


def valid_case(**changes: Any) -> dict[str, Any]:
    case = {
        "case_id": "t-1",
        "origin": "hand_written",
        "request": {
            "channel": "chat",
            "body": "Gate won't open.",
            "customer_email": "a@example.com",
            "received_at": "2026-12-05T09:00:00Z",
        },
        "expected": {
            "category": "arrival_access",
            "subcategory": "entry_refused",
            "intent": "report_problem",
            "sentiment": "negative",
            "priority": "urgent",
        },
    }
    case.update(changes)
    return case


def write(tmp_path: Path, *cases: dict[str, Any]) -> Path:
    path = tmp_path / "set.jsonl"
    path.write_text("\n".join(json.dumps(c) for c in cases) + "\n")
    return path


def test_a_valid_file_loads(tmp_path: Path) -> None:
    assert len(load_dataset(write(tmp_path, valid_case())).cases) == 1


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            valid_case(expected={**valid_case()["expected"], "subcategory": "spam"}),
            id="subcategory outside category",
        ),
        pytest.param(
            valid_case(expected={**valid_case()["expected"], "category": "parking"}),
            id="unknown category",
        ),
        pytest.param(
            valid_case(expected={**valid_case()["expected"], "priority": "critical"}),
            id="unknown priority",
        ),
        pytest.param(
            valid_case(request={**valid_case()["request"], "received_at": "2026-12-05T09:00:00"}),
            id="request breaks the contract",
        ),
        pytest.param(
            valid_case(
                expected={k: v for k, v in valid_case()["expected"].items() if k != "sentiment"}
            ),
            id="missing label",
        ),
        pytest.param(valid_case(origin="scraped"), id="unknown origin"),
        pytest.param(valid_case(confidence=0.9), id="unknown field"),
        pytest.param(
            valid_case(
                expected={**valid_case()["expected"], "entities": {"booking_reference": "PF-1"}}
            ),
            id="bad expected reference",
        ),
    ],
)
def test_invalid_cases_are_rejected(tmp_path: Path, case: dict[str, Any]) -> None:
    with pytest.raises(DatasetError, match="line 1"):
        load_dataset(write(tmp_path, case))


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    second = valid_case(request={**valid_case()["request"], "body": "Other text."})
    with pytest.raises(DatasetError, match="duplicate case_id"):
        load_dataset(write(tmp_path, valid_case(), second))


def test_duplicate_ticket_text_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match="repeats"):
        load_dataset(write(tmp_path, valid_case(), valid_case(case_id="t-2")))


def test_invalid_json_and_empty_files_are_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{nope\n")
    with pytest.raises(DatasetError, match="line 1"):
        load_dataset(bad)
    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n")
    with pytest.raises(DatasetError, match="no cases"):
        load_dataset(empty)
