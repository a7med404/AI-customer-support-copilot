"""Replay interpretation provider (docs/adr/0008-replay-llm-provider.md).

Serves recorded interpretations for known tickets, so the demo runs without an OpenAI key and
tests are deterministic. It never makes up an analysis: an unknown ticket raises
`NoReplayRecordingError`. It must never be used for evaluation.

Recording files (`*.json` in the recordings folder, normally `data/recordings/`):

    {
      "ticket": {"subject": "...", "body": "..."},
      "model": "<model that produced the output>",
      "prompt_version": "analyze-v1",
      "taxonomy_version": "1",
      "output": { ...RawInterpretation... }
    }

All recordings are loaded and validated when the provider is created, so a broken or stale
recording fails at startup rather than in the middle of a request.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from supportpilot.ai import ANALYZE_PROMPT_VERSION
from supportpilot.domain.errors import InvalidProviderOutputError, NoReplayRecordingError
from supportpilot.domain.interpretation import parse_provider_output
from supportpilot.domain.models import TicketText
from supportpilot.domain.ports import ProviderResult
from supportpilot.domain.taxonomy import TAXONOMY_VERSION


class ReplayRecordingError(Exception):
    """A recording file is unreadable, malformed, invalid or stale. Raised at load time."""


class _Recording(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket: TicketText
    model: str
    prompt_version: str
    taxonomy_version: str
    output: dict[str, Any]


def recording_key(ticket: TicketText, prompt_version: str) -> str:
    """Hash of the normalised ticket text plus prompt version.

    Normalisation: subject and body each have leading and trailing whitespace removed and inner
    runs of whitespace collapsed to one space, so formatting differences don't miss a recording.
    """
    parts = [" ".join((ticket.subject or "").split()), " ".join(ticket.body.split())]
    text = "\n".join([prompt_version, *parts])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ReplayInterpretationProvider:
    """An `InterpretationProvider` backed by recording files."""

    def __init__(self, recordings_dir: Path, prompt_version: str = ANALYZE_PROMPT_VERSION) -> None:
        self._prompt_version = prompt_version
        self._results = _load_recordings(recordings_dir, prompt_version)

    def interpret(self, ticket: TicketText) -> ProviderResult:
        result = self._results.get(recording_key(ticket, self._prompt_version))
        if result is None:
            raise NoReplayRecordingError(
                f"No replay recording for this ticket (prompt version {self._prompt_version})."
            )
        # A copy, so callers can't change the recording for later requests.
        return result.model_copy(deep=True)


def _load_recordings(directory: Path, prompt_version: str) -> dict[str, ProviderResult]:
    if not directory.is_dir():
        raise ReplayRecordingError(f"Recordings folder not found: {directory}")

    results: dict[str, ProviderResult] = {}
    for path in sorted(directory.glob("*.json")):
        recording = _read(path)
        if recording.prompt_version != prompt_version:
            continue  # recorded for another prompt version; not servable now
        if recording.taxonomy_version != TAXONOMY_VERSION:
            raise ReplayRecordingError(
                f"{path.name}: recorded for taxonomy version {recording.taxonomy_version}, "
                f"current is {TAXONOMY_VERSION}. Regenerate it."
            )
        try:
            interpretation = parse_provider_output(recording.output)
        except InvalidProviderOutputError as error:
            raise ReplayRecordingError(f"{path.name}: {error}") from error

        key = recording_key(recording.ticket, prompt_version)
        if key in results:
            raise ReplayRecordingError(f"{path.name}: duplicates another recording's ticket.")
        results[key] = ProviderResult(
            interpretation=interpretation,
            model=f"replay:{recording.model}",
            prompt_version=recording.prompt_version,
        )
    return results


def _read(path: Path) -> _Recording:
    try:
        return _Recording.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValidationError) as error:
        raise ReplayRecordingError(
            f"{path.name}: unreadable or malformed recording: {error}"
        ) from error
