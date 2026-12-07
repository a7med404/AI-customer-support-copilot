"""The evaluation command line: provider selection, the live guard and run metadata.

OpenAI is never called: the SDK client gets a fake HTTP transport.
"""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from openai import OpenAI

from supportpilot.ai import ANALYZE_PROMPT_VERSION
from supportpilot.evaluation import run as run_module
from supportpilot.evaluation.run import main
from supportpilot.evaluation.storage import read_predictions

DATASET = Path(__file__).resolve().parents[4] / "data" / "evaluation" / "development-v1.jsonl"


def only_dirs(path: Path) -> list[Path]:
    return [p for p in path.iterdir() if p.is_dir()]


def test_keyword_baseline_writes_report_and_run_folder(tmp_path: Path) -> None:
    report = tmp_path / "report.md"

    assert main(["--report", str(report), "--results-dir", str(tmp_path / "results")]) == 0

    (run_dir,) = only_dirs(tmp_path / "results")
    assert run_dir.name.endswith("-keyword-baseline")
    assert "How to read these numbers" in report.read_text()
    assert run_dir.name in report.read_text()
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["provider"] == "keyword-baseline"
    assert manifest["rules_version"] == "keyword-rules-v1"
    assert manifest["outcome"] == "completed"
    assert len(read_predictions(run_dir)) == 50


def test_openai_without_live_makes_no_call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def must_not_build(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("an OpenAI client was built without --live")

    monkeypatch.setattr(run_module, "build_openai_client", must_not_build)

    assert main(["--provider", "openai", "--results-dir", str(tmp_path)]) == 2
    assert not tmp_path.exists() or not any(tmp_path.iterdir())


def test_openai_evaluation_needs_a_key_and_model(tmp_path: Path) -> None:
    # The test suite runs without OpenAI settings (tests/conftest.py).
    with pytest.raises(SystemExit, match="OPENAI_API_KEY"):
        main(["--provider", "openai", "--live", "--results-dir", str(tmp_path)])


def fake_openai(status_for: dict[str, int] | None = None) -> OpenAI:
    """Answers every ticket with the same valid interpretation, unless its body is in
    `status_for`, which maps a ticket body to an HTTP error status."""
    answer = {
        "summary": "Customer asks something.",
        "category": "general",
        "subcategory": "general_question",
        "intent": "get_information",
        "sentiment": "neutral",
        "priority_suggestion": {"level": "low", "reason": "A question."},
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

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(json.loads(request.content)["input"][0]["content"])["body"]
        if status_for and body in status_for:
            error = {
                "message": "failed",
                "type": "insufficient_quota",
                "code": "insufficient_quota",
            }
            return httpx.Response(status_for[body], json={"error": error})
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
                        "content": [
                            {"type": "output_text", "text": json.dumps(answer), "annotations": []}
                        ],
                    }
                ],
                "usage": {"input_tokens": 1000, "output_tokens": 150, "total_tokens": 1150},
            },
        )

    return OpenAI(
        api_key="sk-test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


@pytest.fixture
def openai_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("SUPPORTPILOT_OPENAI_MODEL", "test-model")


@pytest.mark.usefixtures("openai_configured")
def test_live_openai_run_records_metadata_and_usage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run_module, "build_openai_client", lambda *args: fake_openai())

    assert main(["--provider", "openai", "--live", "--results-dir", str(tmp_path)]) == 0

    (run_dir,) = only_dirs(tmp_path)
    assert run_dir.name.endswith("-openai-test-model")
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["provider"] == "openai"
    assert manifest["configured_model"] == "test-model"
    assert manifest["prompt_version"] == ANALYZE_PROMPT_VERSION
    assert len(manifest["prompt_sha256"]) == 64
    assert manifest["taxonomy_version"] == "1"
    assert manifest["dataset"]["cases"] == 50
    assert set(manifest["code"]) == {"git_commit", "uncommitted_changes"}
    assert manifest["outcome"] == "completed"

    predictions = read_predictions(run_dir)
    assert len(predictions) == 50
    first = predictions[0]
    assert first["case_id"] == "ev-001"
    assert first["status"] == "ok"
    assert first["provider"] == "openai"
    assert first["model"] == "test-model-2026-01-01"
    assert first["prompt_version"] == ANALYZE_PROMPT_VERSION
    assert first["taxonomy_version"] == "1"
    assert first["usage"] == {"input_tokens": 1000, "output_tokens": 150, "total_tokens": 1150}
    assert first["attempts"] == 1
    assert first["estimated_cost_usd"] is None  # no price configured
    assert manifest["transient_retries"] == 2
    assert manifest["corrective_retries"] == 1
    assert manifest["price_per_1m_usd"] is None
    assert isinstance(first["latency_ms"], int)
    assert "expected" not in first

    metrics = json.loads((run_dir / "metrics.json").read_text())
    assert metrics["reliability"]["input_tokens"] == 50_000


@pytest.mark.usefixtures("openai_configured")
def test_an_unusable_openai_account_aborts_with_partial_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bodies = [json.loads(line)["request"]["body"] for line in DATASET.read_text().splitlines()]
    failing = dict.fromkeys(bodies, 429)
    monkeypatch.setattr(run_module, "build_openai_client", lambda *args: fake_openai(failing))

    assert main(["--provider", "openai", "--live", "--results-dir", str(tmp_path)]) == 1

    (run_dir,) = only_dirs(tmp_path)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["outcome"].startswith("aborted: Provider unavailable for 3 cases")
    assert [p["status"] for p in read_predictions(run_dir)] == ["unavailable"] * 3
    assert not (run_dir / "metrics.json").exists()
