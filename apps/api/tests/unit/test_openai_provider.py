"""OpenAI provider against a fake OpenAI server.

The client is the real SDK client; only its HTTP transport is replaced (`httpx.MockTransport`).
That tests what the SDK really does with each response (parsing, error classes) without a key
or network access.
"""

import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from openai import OpenAI

from supportpilot.ai.openai_provider import (
    OUTPUT_FORMAT,
    OpenAIInterpretationProvider,
    build_openai_client,
)
from supportpilot.ai.prompts import Prompt
from supportpilot.domain.errors import InvalidProviderOutputError, ProviderUnavailableError
from supportpilot.domain.models import TicketText

API_KEY = "sk-test-secret-key"
PROMPT = Prompt(version="test-prompt", instructions="Test instructions.")
TICKET = TicketText(subject="Shuttle", body="Waiting 40 minutes at P3.")

Handler = Callable[[httpx.Request], httpx.Response]


def openai_response(text: str, status: str = "completed") -> dict[str, Any]:
    """A Responses API reply holding one text output."""
    return {
        "id": "resp_123",
        "object": "response",
        "created_at": 1_765_000_000,
        "model": "test-model-2026-01-01",
        "status": status,
        "output": [
            {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ],
        "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
    }


def provider_with(handler: Handler) -> OpenAIInterpretationProvider:
    client = OpenAI(
        api_key=API_KEY,
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    return OpenAIInterpretationProvider(client, "test-model", PROMPT)


def replying(status_code: int, body: dict[str, Any]) -> Handler:
    return lambda request: httpx.Response(status_code, json=body)


def test_valid_output_becomes_a_provider_result(valid_output: dict[str, Any]) -> None:
    provider = provider_with(replying(200, openai_response(json.dumps(valid_output))))

    result = provider.interpret(TICKET)

    assert result.interpretation.subcategory == "shuttle_not_arrived"
    assert result.model == "test-model-2026-01-01"  # the snapshot that answered
    assert result.prompt_version == "test-prompt"


def test_request_carries_prompt_ticket_and_output_schema(
    valid_output: dict[str, Any],
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=openai_response(json.dumps(valid_output)))

    provider_with(handler).interpret(TICKET)

    (request,) = requests
    body = json.loads(request.content)
    assert request.url.path == "/v1/responses"
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    assert body["model"] == "test-model"
    assert body["instructions"] == "Test instructions."
    assert json.loads(body["input"]) == {"subject": "Shuttle", "body": "Waiting 40 minutes at P3."}
    assert body["text"] == {"format": OUTPUT_FORMAT}
    assert set(body) == {"model", "instructions", "input", "text"}


def schema_objects(node: Any) -> list[dict[str, Any]]:
    """Every object schema in a JSON schema, however deeply nested."""
    found = []
    if isinstance(node, dict):
        if node.get("type") == "object":
            found.append(node)
        for value in node.values():
            found.extend(schema_objects(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(schema_objects(value))
    return found


def test_output_schema_meets_strict_mode_rules() -> None:
    # OpenAI strict mode: every object closed, and every property listed as required
    # (optional values are expressed as nullable instead).
    assert OUTPUT_FORMAT["strict"] is True
    objects = schema_objects(OUTPUT_FORMAT["schema"])
    assert len(objects) >= 5
    for schema in objects:
        assert schema["additionalProperties"] is False, schema.get("title")
        assert set(schema["required"]) == set(schema["properties"]), schema.get("title")


def refusal_response() -> dict[str, Any]:
    response = openai_response("")
    response["output"][0]["content"] = [{"type": "refusal", "refusal": "I can't help with that."}]
    return response


def test_a_refusal_is_invalid_output_without_its_text() -> None:
    provider = provider_with(replying(200, refusal_response()))

    with pytest.raises(InvalidProviderOutputError, match="refused") as error:
        provider.interpret(TICKET)
    assert "can't help" not in str(error.value)


def test_a_cut_off_response_names_the_reason() -> None:
    response = openai_response('{"summary": "cut', status="incomplete")
    response["incomplete_details"] = {"reason": "max_output_tokens"}
    provider = provider_with(replying(200, response))

    with pytest.raises(InvalidProviderOutputError, match="incomplete: max_output_tokens"):
        provider.interpret(TICKET)


@pytest.mark.parametrize(
    ("text", "status", "match"),
    [
        pytest.param("{}", "completed", "output contract", id="breaks the contract"),
        pytest.param("The ticket is about a shuttle.", "completed", "not JSON", id="prose"),
        pytest.param("[1, 2]", "completed", "not a JSON object", id="JSON list"),
        pytest.param('{"summary": "cut', "incomplete", "incomplete", id="cut off"),
    ],
)
def test_unusable_output_is_invalid_output(text: str, status: str, match: str) -> None:
    provider = provider_with(replying(200, openai_response(text, status)))

    with pytest.raises(InvalidProviderOutputError, match=match):
        provider.interpret(TICKET)


@pytest.mark.parametrize(
    ("status_code", "error_name"),
    [
        (401, "AuthenticationError"),
        (404, "NotFoundError"),
        (429, "RateLimitError"),
        (500, "InternalServerError"),
        (503, "InternalServerError"),
    ],
)
def test_error_statuses_make_the_provider_unavailable(status_code: int, error_name: str) -> None:
    provider = provider_with(replying(status_code, {"error": {"message": "failed"}}))

    with pytest.raises(ProviderUnavailableError, match=f"HTTP {status_code} \\({error_name}"):
        provider.interpret(TICKET)


def test_openai_error_code_is_kept_to_tell_429s_apart() -> None:
    body = {"error": {"message": "No credit.", "type": "insufficient_quota", "code": "quota"}}
    provider = provider_with(replying(429, body))

    with pytest.raises(ProviderUnavailableError, match="RateLimitError, quota, request"):
        provider.interpret(TICKET)


def raising(error: type[httpx.TransportError]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error("failed", request=request)

    return handler


def test_timeout_makes_the_provider_unavailable() -> None:
    with pytest.raises(ProviderUnavailableError, match="timed out"):
        provider_with(raising(httpx.ReadTimeout)).interpret(TICKET)


def test_connection_failure_makes_the_provider_unavailable() -> None:
    with pytest.raises(ProviderUnavailableError, match="connect"):
        provider_with(raising(httpx.ConnectError)).interpret(TICKET)


def test_the_api_key_never_reaches_errors_or_logs(caplog: pytest.LogCaptureFixture) -> None:
    # OpenAI's real 401 message repeats the key it was given.
    body = {"error": {"message": f"Incorrect API key provided: {API_KEY}"}}
    provider = provider_with(replying(401, body))

    with caplog.at_level(logging.DEBUG), pytest.raises(ProviderUnavailableError) as error:
        provider.interpret(TICKET)

    assert API_KEY not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__  # the SDK error isn't shown in a traceback
    assert API_KEY not in caplog.text


def test_the_client_does_not_retry_or_wait_forever() -> None:
    client = build_openai_client(API_KEY, timeout_seconds=12.5)

    assert client.max_retries == 0
    assert client.timeout == 12.5
    assert client.api_key == API_KEY


def test_a_failed_call_is_made_once() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    client = build_openai_client(API_KEY, timeout_seconds=5)
    client = client.with_options(http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    provider = OpenAIInterpretationProvider(client, "test-model", PROMPT)

    with pytest.raises(ProviderUnavailableError):
        provider.interpret(TICKET)
    assert len(calls) == 1


def test_token_usage_is_passed_on_as_reported(valid_output: dict[str, Any]) -> None:
    provider = provider_with(replying(200, openai_response(json.dumps(valid_output))))

    usage = provider.interpret(TICKET).usage

    assert usage is not None
    assert (usage.input_tokens, usage.output_tokens, usage.total_tokens) == (10, 5, 15)


def test_missing_usage_stays_missing(valid_output: dict[str, Any]) -> None:
    response = openai_response(json.dumps(valid_output))
    del response["usage"]

    assert provider_with(replying(200, response)).interpret(TICKET).usage is None


@pytest.mark.parametrize(
    ("response", "kind"),
    [
        pytest.param(refusal_response(), "refusal", id="refusal"),
        pytest.param(
            openai_response('{"summary": "cut', status="incomplete"), "truncated", id="cut off"
        ),
        pytest.param(openai_response("Not JSON."), "not_json", id="prose"),
        pytest.param(openai_response("{}"), "contract", id="breaks the contract"),
    ],
)
def test_invalid_output_says_how_it_failed(response: dict[str, Any], kind: str) -> None:
    with pytest.raises(InvalidProviderOutputError) as error:
        provider_with(replying(200, response)).interpret(TICKET)
    assert error.value.kind == kind
