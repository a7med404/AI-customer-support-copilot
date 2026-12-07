"""Replay provider (docs/adr/0008-replay-llm-provider.md)."""

import json
from pathlib import Path
from typing import Any

import pytest

from supportpilot.ai import ANALYZE_PROMPT_VERSION
from supportpilot.ai.replay_provider import (
    ReplayInterpretationProvider,
    ReplayRecordingError,
    recording_key,
)
from supportpilot.domain.errors import InterpretationError, NoReplayRecordingError
from supportpilot.domain.interpretation import normalize_interpretation
from supportpilot.domain.models import TicketText, WarningCode
from supportpilot.domain.ports import InterpretationProvider

REPO_RECORDINGS = Path(__file__).resolve().parents[4] / "data" / "recordings"
SHUTTLE_TICKET = TicketText(
    subject="Shuttle not here!!",
    body=(
        "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for "
        "40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!"
    ),
)


def write_recording(directory: Path, name: str, output: dict[str, Any], **overrides: Any) -> Path:
    recording = {
        "ticket": {"subject": None, "body": "Gate won't open."},
        "model": "synthetic-fixture",
        "prompt_version": ANALYZE_PROMPT_VERSION,
        "taxonomy_version": "1",
        "output": output,
        **overrides,
    }
    path = directory / f"{name}.json"
    path.write_text(json.dumps(recording), encoding="utf-8")
    return path


# Committed synthetic recordings


@pytest.fixture(scope="module")
def provider() -> ReplayInterpretationProvider:
    return ReplayInterpretationProvider(REPO_RECORDINGS)


def test_satisfies_the_provider_interface(provider: ReplayInterpretationProvider) -> None:
    implementation: InterpretationProvider = provider  # checked by type checkers
    assert callable(implementation.interpret)


def test_returns_the_recorded_interpretation(provider: ReplayInterpretationProvider) -> None:
    result = provider.interpret(SHUTTLE_TICKET)
    assert result.interpretation.subcategory == "shuttle_not_arrived"
    recorded_model = json.loads((REPO_RECORDINGS / "shuttle-not-arrived.json").read_text())["model"]
    assert result.model == f"replay:{recorded_model}"
    assert result.prompt_version == ANALYZE_PROMPT_VERSION


def test_replay_is_consistent(provider: ReplayInterpretationProvider) -> None:
    assert provider.interpret(SHUTTLE_TICKET) == provider.interpret(SHUTTLE_TICKET)


def test_callers_cannot_change_the_recording(provider: ReplayInterpretationProvider) -> None:
    provider.interpret(SHUTTLE_TICKET).interpretation.entities.dates.clear()
    first = provider.interpret(SHUTTLE_TICKET)
    first.interpretation.entities.booking_reference = "PF-00000"
    assert (
        provider.interpret(SHUTTLE_TICKET).interpretation.entities.booking_reference == "PF-48213"
    )


def test_whitespace_differences_still_match(provider: ReplayInterpretationProvider) -> None:
    reformatted = TicketText(
        subject="  Shuttle not here!!  ",
        body="Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for\n\n"
        "40 minutes.   My flight leaves at 10:15. Booking PF-48213. Please help!",
    )
    assert provider.interpret(reformatted) == provider.interpret(SHUTTLE_TICKET)


@pytest.mark.parametrize(
    "ticket",
    [
        pytest.param(TicketText(body="Something nobody recorded."), id="unknown ticket"),
        pytest.param(TicketText(subject=None, body=SHUTTLE_TICKET.body), id="subject differs"),
        pytest.param(
            TicketText(subject=SHUTTLE_TICKET.subject, body=SHUTTLE_TICKET.body + " Thanks"),
            id="body differs",
        ),
    ],
)
def test_unknown_tickets_raise_instead_of_inventing(
    provider: ReplayInterpretationProvider, ticket: TicketText
) -> None:
    with pytest.raises(NoReplayRecordingError):
        provider.interpret(ticket)


def test_no_recording_error_is_an_interpretation_error() -> None:
    assert issubclass(NoReplayRecordingError, InterpretationError)


def test_all_committed_recordings_normalize() -> None:
    provider = ReplayInterpretationProvider(REPO_RECORDINGS)
    malformed = TicketText(
        subject="Charged twice",
        body=(
            "I was charged twice for booking PF-4821 on 2026-12-01, 64.50 EUR each time. "
            "Please refund one of them."
        ),
    )
    interpretation, warnings = normalize_interpretation(
        provider.interpret(malformed).interpretation
    )
    assert interpretation.entities.booking_reference is None
    assert [w.code for w in warnings] == [WarningCode.INVALID_ENTITY_DROPPED]


# Recording files with problems (all detected when the provider is created)


def test_missing_folder_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ReplayRecordingError, match="not found"):
        ReplayInterpretationProvider(tmp_path / "missing")


def test_invalid_json_is_reported(tmp_path: Path) -> None:
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ReplayRecordingError, match="broken.json"):
        ReplayInterpretationProvider(tmp_path)


def test_recording_missing_a_field_is_reported(tmp_path: Path, valid_output: dict) -> None:
    path = write_recording(tmp_path, "no-model", valid_output)
    data = json.loads(path.read_text())
    del data["model"]
    path.write_text(json.dumps(data))
    with pytest.raises(ReplayRecordingError, match="no-model.json"):
        ReplayInterpretationProvider(tmp_path)


def test_recording_with_invalid_output_is_reported(tmp_path: Path, valid_output: dict) -> None:
    write_recording(tmp_path, "bad-label", {**valid_output, "category": "parking"})
    with pytest.raises(ReplayRecordingError, match="bad-label.json"):
        ReplayInterpretationProvider(tmp_path)


def test_stale_taxonomy_version_is_reported(tmp_path: Path, valid_output: dict) -> None:
    write_recording(tmp_path, "old", valid_output, taxonomy_version="0")
    with pytest.raises(ReplayRecordingError, match="taxonomy version 0"):
        ReplayInterpretationProvider(tmp_path)


def test_duplicate_tickets_are_reported(tmp_path: Path, valid_output: dict) -> None:
    write_recording(tmp_path, "a", valid_output)
    write_recording(tmp_path, "b", valid_output)
    with pytest.raises(ReplayRecordingError, match="duplicates"):
        ReplayInterpretationProvider(tmp_path)


def test_other_prompt_versions_are_not_served(tmp_path: Path, valid_output: dict) -> None:
    write_recording(tmp_path, "old", valid_output, prompt_version="analyze-old")
    provider = ReplayInterpretationProvider(tmp_path)  # the current prompt version by default
    with pytest.raises(NoReplayRecordingError):
        provider.interpret(TicketText(body="Gate won't open."))
    assert (
        ReplayInterpretationProvider(tmp_path, "analyze-old")
        .interpret(TicketText(body="Gate won't open."))
        .prompt_version
        == "analyze-old"
    )


def test_key_depends_on_prompt_version() -> None:
    ticket = TicketText(body="Gate won't open.")
    assert recording_key(ticket, "analyze-v1") != recording_key(ticket, "analyze-v2")
