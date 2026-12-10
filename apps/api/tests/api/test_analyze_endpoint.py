"""`POST /api/v1/tickets/analyze` (docs/api/tickets-analyze.md), Milestone 2 scope."""

import json
import logging
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import Settings
from core.errors import InvalidProviderOutputError, ProviderUnavailableError
from interpretation.models import RawInterpretation, TicketText
from interpretation.prompts import ANALYZE_PROMPT_VERSION
from interpretation.provider_interface import ProviderResult, TokenUsage
from main import create_app

RECORDINGS = Settings().recordings_dir

SHUTTLE_REQUEST: dict[str, Any] = {
    "external_id": "T-10293",
    "channel": "email",
    "subject": "Shuttle not here!!",
    "body": (
        "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for "
        "40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!"
    ),
    "customer_email": "sam.devries@example.com",
    "received_at": "2026-12-06T07:42:00Z",
    "booking_reference": None,
}


def recorded_output(name: str) -> dict[str, Any]:
    return json.loads((RECORDINGS / f"{name}.json").read_text())["output"]


def ticket_request(**changes: Any) -> dict[str, Any]:
    return {**SHUTTLE_REQUEST, **changes}


# Fake providers for failure cases


class FakeProvider:
    """Returns a fixed result or raises a fixed error, and remembers what it was asked."""

    def __init__(self, result: ProviderResult | None = None, error: Exception | None = None):
        self.result = result
        self.error = error
        self.tickets: list[TicketText] = []

    def interpret(self, ticket: TicketText) -> ProviderResult:
        self.tickets.append(ticket)
        if self.error:
            raise self.error
        assert self.result is not None
        return self.result


def client_with(provider: FakeProvider) -> TestClient:
    app = create_app(Settings(), interpretation_provider=provider)
    return TestClient(app, raise_server_exceptions=False)


def fake_result(output: dict[str, Any]) -> ProviderResult:
    return ProviderResult(
        interpretation=RawInterpretation.model_validate(output),
        model="fake-model",
        prompt_version="analyze-v1",
    )


@pytest.fixture(scope="module")
def client() -> TestClient:
    """The real app with its default (replay) provider and the committed recordings."""
    return TestClient(create_app())


# Successful analysis


def test_analysis_returns_interpretation_and_investigation(client: TestClient) -> None:
    response = client.post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "analysis_id",
        "external_id",
        "advisory",
        "interpretation",
        "verified_facts",
        "claim_checks",
        "policies",
        "decision",
        "warnings",
        "meta",
    }
    uuid.UUID(body["analysis_id"])
    assert body["external_id"] == "T-10293"
    assert body["advisory"] is True
    assert body["warnings"] == []


def test_interpretation_matches_the_recording_and_is_marked_ai(client: TestClient) -> None:
    interpretation = client.post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST).json()[
        "interpretation"
    ]

    assert interpretation == {"source": "llm", **recorded_output("shuttle-not-arrived")}


def test_meta_reports_replay_without_usage_or_cost(client: TestClient) -> None:
    meta = client.post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST).json()["meta"]

    recording = json.loads((RECORDINGS / "shuttle-not-arrived.json").read_text())
    assert meta["model"] == f"replay:{recording['model']}"
    assert meta["prompt_version"] == ANALYZE_PROMPT_VERSION
    assert meta["taxonomy_version"] == "1"
    assert set(meta["latency_ms"]) == {"total", "llm"}
    assert 0 <= meta["latency_ms"]["llm"] <= meta["latency_ms"]["total"]
    assert meta["usage"] is None
    assert meta["estimated_cost_usd"] is None


def test_meta_reports_the_providers_usage_and_cost() -> None:
    result = fake_result(recorded_output("shuttle-not-arrived")).model_copy(
        update={
            "usage": TokenUsage(input_tokens=2100, output_tokens=210, total_tokens=2310),
            "attempts": 2,
            "estimated_cost_usd": "0.001176",
        }
    )

    meta = (
        client_with(FakeProvider(result))
        .post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)
        .json()["meta"]
    )

    assert meta["usage"] == {"input_tokens": 2100, "output_tokens": 210}
    assert meta["estimated_cost_usd"] == "0.001176"


def test_every_analysis_has_a_decision_and_its_rules_version(client: TestClient) -> None:
    body = client.post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST).json()

    assert body["decision"]["source"] == "rules"
    assert body["decision"]["next_action"]["rule_id"] == "blocked_active_booking"
    assert body["meta"]["rules_version"] == "1"


def test_each_analysis_gets_its_own_id(client: TestClient) -> None:
    first = client.post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST).json()
    second = client.post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST).json()

    assert first["analysis_id"] != second["analysis_id"]
    assert first["interpretation"] == second["interpretation"]


# Replay fixture selection


@pytest.mark.parametrize(
    ("changes", "recording"),
    [
        pytest.param({}, "shuttle-not-arrived", id="shuttle"),
        pytest.param(
            {
                "subject": None,
                "body": "Where is my refund?? I cancelled two weeks ago and still nothing.",
            },
            "refund-status-no-reference",
            id="refund",
        ),
        pytest.param(
            {"subject": None, "body": "The gate won't open and nobody answers. Booking PF-48213."},
            "entry-refused",
            id="gate",
        ),
        pytest.param(
            {"body": "  " + SHUTTLE_REQUEST["body"].replace(" 40 ", "\n40 ") + "\n"},
            "shuttle-not-arrived",
            id="whitespace differences",
        ),
        pytest.param(
            {
                "customer_email": "someone.else@example.org",
                "external_id": None,
                "booking_reference": "PF-11111",
            },
            "shuttle-not-arrived",
            id="non-text fields don't affect selection",
        ),
    ],
)
def test_the_matching_recording_is_selected(
    client: TestClient, changes: dict[str, Any], recording: str
) -> None:
    interpretation = client.post("/api/v1/tickets/analyze", json=ticket_request(**changes)).json()[
        "interpretation"
    ]

    assert interpretation == {"source": "llm", **recorded_output(recording)}


def test_dropped_entities_are_reported_as_warnings(client: TestClient) -> None:
    request = ticket_request(
        subject="Charged twice",
        body=(
            "I was charged twice for booking PF-4821 on 2026-12-01, 64.50 EUR each time. "
            "Please refund one of them."
        ),
    )
    body = client.post("/api/v1/tickets/analyze", json=request).json()

    assert body["interpretation"]["entities"]["booking_reference"] is None
    assert [warning["code"] for warning in body["warnings"]] == ["invalid_entity_dropped"]
    assert "booking_reference" in body["warnings"][0]["message"]


# Errors


def assert_error(response, status: int, code: str) -> dict[str, Any]:  # noqa: ANN001
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert error["code"] == code
    assert error["message"]
    uuid.UUID(error["request_id"])
    return error


def test_unknown_ticket_has_no_recording(client: TestClient) -> None:
    response = client.post("/api/v1/tickets/analyze", json=ticket_request(body="A new question."))

    error = assert_error(response, 422, "no_replay_recording")
    assert "fields" not in error


def test_invalid_provider_output_is_a_502() -> None:
    provider = FakeProvider(error=InvalidProviderOutputError("bad output"))

    response = client_with(provider).post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)

    error = assert_error(response, 502, "llm_invalid_output")
    assert "bad output" not in error["message"]  # no internal details


@pytest.mark.filterwarnings(
    "ignore:Pydantic serializer warnings:UserWarning"
)  # deliberately invalid object
def test_output_that_breaks_the_contract_is_caught_even_if_the_provider_misses_it() -> None:
    bad = recorded_output("shuttle-not-arrived") | {"subcategory": "double_charge"}
    result = ProviderResult.model_construct(
        interpretation=RawInterpretation.model_construct(**bad),
        model="faulty",
        prompt_version="analyze-v1",
    )

    response = client_with(FakeProvider(result)).post(
        "/api/v1/tickets/analyze", json=SHUTTLE_REQUEST
    )

    assert_error(response, 502, "llm_invalid_output")


def test_unavailable_provider_is_a_503() -> None:
    provider = FakeProvider(error=ProviderUnavailableError("timeout"))

    response = client_with(provider).post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)

    assert_error(response, 503, "llm_unavailable")


def test_unavailable_cause_is_logged_but_not_returned(caplog: pytest.LogCaptureFixture) -> None:
    provider = FakeProvider(error=ProviderUnavailableError("HTTP 429 (insufficient_quota)"))

    with caplog.at_level(logging.WARNING, logger="supportpilot.api"):
        response = client_with(provider).post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)

    error = assert_error(response, 503, "llm_unavailable")
    assert "insufficient_quota" not in error["message"]
    assert "insufficient_quota" in caplog.text


def test_invalid_output_detail_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    # Contract errors can quote model output, which can echo the ticket's text.
    provider = FakeProvider(error=InvalidProviderOutputError("summary='Waiting at P3'"))

    with caplog.at_level(logging.WARNING, logger="supportpilot.api"):
        client_with(provider).post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)

    assert "llm_invalid_output" in caplog.text
    assert "Waiting at P3" not in caplog.text


def test_unexpected_provider_failure_is_a_500_without_details() -> None:
    provider = FakeProvider(error=RuntimeError("secret internals"))

    response = client_with(provider).post("/api/v1/tickets/analyze", json=SHUTTLE_REQUEST)

    error = assert_error(response, 500, "internal_error")
    assert "secret" not in error["message"]


# Request validation


@pytest.mark.parametrize(
    ("request_body", "fields"),
    [
        pytest.param(ticket_request(body=""), {"body"}, id="empty body"),
        pytest.param(
            {k: v for k, v in SHUTTLE_REQUEST.items() if k != "customer_email"},
            {"customer_email"},
            id="missing field",
        ),
        pytest.param(ticket_request(priority="urgent"), {"priority"}, id="unknown field"),
        pytest.param(
            ticket_request(received_at="2026-12-06T07:42:00", booking_reference="PF-1"),
            {"received_at", "booking_reference"},
            id="two invalid fields",
        ),
        pytest.param(
            {"ticket": SHUTTLE_REQUEST},
            {"ticket", "channel", "body", "customer_email", "received_at"},
            id="nested ticket wrapper",
        ),
    ],
)
def test_invalid_requests_list_each_invalid_field(
    client: TestClient, request_body: dict[str, Any], fields: set[str]
) -> None:
    response = client.post("/api/v1/tickets/analyze", json=request_body)

    error = assert_error(response, 422, "validation_error")
    assert {item["field"] for item in error["fields"]} == fields
    assert all(item["message"] for item in error["fields"])


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("booking_reference", "PF-1", "Must be PF- followed by 5 digits."),
        ("received_at", "2026-12-06T07:42:00", "Must include a time zone offset."),
    ],
)
def test_field_messages_are_the_contract_messages(
    client: TestClient, field: str, value: str, message: str
) -> None:
    response = client.post("/api/v1/tickets/analyze", json=ticket_request(**{field: value}))

    error = assert_error(response, 422, "validation_error")
    assert error["fields"] == [{"field": field, "message": message}]


WHOLE_BODY_MESSAGE = "The request body must be a JSON object matching the API contract."


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        # Valid JSON that isn't an object
        pytest.param(b"[1, 2]", "application/json", id="array"),
        pytest.param(b"[]", "application/json", id="empty array"),
        pytest.param(b'"hello"', "application/json", id="string"),
        pytest.param(b"42", "application/json", id="number"),
        pytest.param(b"true", "application/json", id="boolean"),
        pytest.param(b"null", "application/json", id="null"),
        # No usable JSON at all
        pytest.param(b"", "application/json", id="empty body"),
        pytest.param(b"{not json", "application/json", id="malformed JSON"),
        pytest.param(b'{"channel": "email"}', "text/plain", id="not sent as JSON"),
    ],
)
def test_bodies_that_are_not_a_json_object_have_no_field_errors(
    client: TestClient, content: bytes, content_type: str
) -> None:
    response = client.post(
        "/api/v1/tickets/analyze", content=content, headers={"content-type": content_type}
    )

    error = assert_error(response, 422, "validation_error")
    assert error["fields"] == []
    assert error["message"] == WHOLE_BODY_MESSAGE


def test_a_request_without_a_body_has_no_field_errors(client: TestClient) -> None:
    error = assert_error(client.post("/api/v1/tickets/analyze"), 422, "validation_error")

    assert error["fields"] == []
    assert error["message"] == WHOLE_BODY_MESSAGE


def test_an_empty_object_lists_every_required_field(client: TestClient) -> None:
    error = assert_error(client.post("/api/v1/tickets/analyze", json={}), 422, "validation_error")

    assert {item["field"] for item in error["fields"]} == {
        "channel",
        "body",
        "customer_email",
        "received_at",
    }


# HTTP 422 carries two different errors; clients must read error.code


def test_validation_error_and_no_replay_recording_are_told_apart_by_code(
    client: TestClient,
) -> None:
    invalid = client.post("/api/v1/tickets/analyze", json=ticket_request(channel="fax"))
    unrecorded = client.post("/api/v1/tickets/analyze", json=ticket_request(body="Hello?"))

    assert invalid.status_code == unrecorded.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"
    assert unrecorded.json()["error"]["code"] == "no_replay_recording"
    # Only validation errors carry a fields list.
    assert "fields" in invalid.json()["error"]
    assert "fields" not in unrecorded.json()["error"]


def test_both_422_codes_are_in_the_documented_error_codes(client: TestClient) -> None:
    schemas = client.get("/openapi.json").json()["components"]["schemas"]

    assert {"validation_error", "no_replay_recording"} <= set(schemas["ErrorCode"]["enum"])


def test_invalid_requests_never_reach_the_provider() -> None:
    provider = FakeProvider(error=AssertionError("must not be called"))

    response = client_with(provider).post("/api/v1/tickets/analyze", json=ticket_request(body=""))

    assert response.status_code == 422
    assert provider.tickets == []


# What the provider sees


def test_the_provider_sees_only_the_ticket_text() -> None:
    provider = FakeProvider(fake_result(recorded_output("shuttle-not-arrived")))

    client_with(provider).post(
        "/api/v1/tickets/analyze", json=ticket_request(body="  Gate closed.  ")
    )

    assert provider.tickets == [TicketText(subject="Shuttle not here!!", body="Gate closed.")]


def test_the_endpoint_is_documented_with_its_error_responses(client: TestClient) -> None:
    operation = client.get("/openapi.json").json()["paths"]["/api/v1/tickets/analyze"]["post"]

    assert {"200", "422", "500", "502", "503"} <= set(operation["responses"])
