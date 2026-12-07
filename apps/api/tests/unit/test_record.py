"""Recording replay files from the OpenAI provider (with a fake OpenAI server)."""

import json
from pathlib import Path
from typing import Any

import httpx
from openai import OpenAI

from supportpilot.ai import ANALYZE_PROMPT_VERSION
from supportpilot.ai.openai_provider import OpenAIInterpretationProvider
from supportpilot.ai.prompts import ANALYZE_PROMPT
from supportpilot.ai.record import record
from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.domain.models import TicketText


def test_a_recording_is_served_by_the_replay_provider(
    tmp_path: Path, valid_output: dict[str, Any]
) -> None:
    reply = {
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
                    {"type": "output_text", "text": json.dumps(valid_output), "annotations": []}
                ],
            }
        ],
    }
    client = OpenAI(
        api_key="sk-test",
        max_retries=0,
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=reply))
        ),
    )
    provider = OpenAIInterpretationProvider(client, "test-model", ANALYZE_PROMPT)
    ticket = TicketText(subject="Shuttle", body="Waiting 40 minutes at P3.")

    record(provider, ticket, tmp_path / "shuttle.json")

    result = ReplayInterpretationProvider(tmp_path).interpret(ticket)
    assert result.model == "replay:test-model-2026-01-01"
    assert result.prompt_version == ANALYZE_PROMPT_VERSION
    assert result.interpretation.model_dump(mode="json") == valid_output


def test_committed_recordings_are_real_runs_of_the_current_prompt() -> None:
    recordings = Path(__file__).resolve().parents[4] / "data" / "recordings"
    for path in recordings.glob("*.json"):
        recording = json.loads(path.read_text())
        assert recording["prompt_version"] == ANALYZE_PROMPT_VERSION, path.name
        assert recording["model"] != "synthetic-fixture", path.name
