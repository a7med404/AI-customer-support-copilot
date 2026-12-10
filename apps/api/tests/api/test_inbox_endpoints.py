"""Ticket inbox endpoints (docs/api/tickets-inbox.md), with the replay provider and an empty
or seeded in-memory store."""

import json
import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import ConfigurationError, Settings
from evaluation import DATASETS_DIR
from main import create_app, load_seed_tickets
from tickets.store import InMemoryTicketStore

SEED_FILE = Settings().seed_tickets
RECORDINGS = Settings().recordings_dir
EVALUATION = DATASETS_DIR / "development-v1.jsonl"

SHUTTLE: dict[str, Any] = {
    "external_id": "T-1",
    "channel": "email",
    "subject": "Shuttle not here!!",
    "body": (
        "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for "
        "40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!"
    ),
    "customer_email": "sam.devries@example.com",
    "received_at": "2026-12-07T07:42:00+01:00",
    "booking_reference": "PF-48213",
}
REFUND = {
    **SHUTTLE,
    "external_id": "T-2",
    "subject": None,
    "body": "Where is my refund?? I cancelled two weeks ago and still nothing.",
    "received_at": "2026-12-07T06:00:00+01:00",
}
UNRECORDED = {**SHUTTLE, "external_id": "T-3", "body": "Is there a height limit for roof boxes?"}


def client(store: InMemoryTicketStore | None = None) -> TestClient:
    app = create_app(Settings(), ticket_store=store if store is not None else InMemoryTicketStore())
    return TestClient(app, raise_server_exceptions=False)


def assert_error(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    error = response.json()["error"]
    assert error["code"] == code
    uuid.UUID(error["request_id"])
    return error


# POST /api/v1/tickets


def test_creating_a_ticket_stores_it_unanalysed() -> None:
    response = client().post("/api/v1/tickets", json=SHUTTLE)

    assert response.status_code == 201
    body = response.json()
    uuid.UUID(body["ticket_id"])
    assert body["status"] == "new"
    assert body["latest_analysis"] is None
    for field in (
        "external_id",
        "channel",
        "subject",
        "body",
        "customer_email",
        "booking_reference",
    ):
        assert body[field] == SHUTTLE[field]
    assert body["created_at"].endswith("Z")


def test_creating_uses_the_analyze_request_validation() -> None:
    response = client().post("/api/v1/tickets", json={**SHUTTLE, "booking_reference": "PF-1"})

    error = assert_error(response, 422, "validation_error")
    assert error["fields"] == [
        {"field": "booking_reference", "message": "Must be PF- followed by 5 digits."}
    ]


def test_a_full_store_refuses_new_tickets() -> None:
    api = client(InMemoryTicketStore(max_tickets=1))
    assert api.post("/api/v1/tickets", json=SHUTTLE).status_code == 201

    assert_error(api.post("/api/v1/tickets", json=REFUND), 409, "ticket_store_full")


# GET /api/v1/tickets/{ticket_id}


def test_a_stored_ticket_can_be_fetched() -> None:
    api = client()
    created = api.post("/api/v1/tickets", json=SHUTTLE).json()

    assert api.get(f"/api/v1/tickets/{created['ticket_id']}").json() == created


@pytest.mark.parametrize("ticket_id", [str(uuid.uuid4()), "not-a-uuid", "1"])
def test_unknown_ids_are_not_found(ticket_id: str) -> None:
    api = client()
    assert_error(api.get(f"/api/v1/tickets/{ticket_id}"), 404, "ticket_not_found")
    assert_error(api.post(f"/api/v1/tickets/{ticket_id}/analysis"), 404, "ticket_not_found")


# POST /api/v1/tickets/{ticket_id}/analysis


def test_analysing_returns_and_stores_the_analysis() -> None:
    api = client()
    ticket_id = api.post("/api/v1/tickets", json=SHUTTLE).json()["ticket_id"]

    response = api.post(f"/api/v1/tickets/{ticket_id}/analysis")

    assert response.status_code == 200
    analysis = response.json()
    assert analysis["external_id"] == "T-1"
    assert analysis["advisory"] is True
    assert analysis["interpretation"]["subcategory"] == "shuttle_not_arrived"
    stored = api.get(f"/api/v1/tickets/{ticket_id}").json()
    assert stored["status"] == "analysed"
    assert stored["latest_analysis"] == analysis


def test_the_stored_analysis_matches_the_stateless_endpoint() -> None:
    api = client()
    ticket_id = api.post("/api/v1/tickets", json=SHUTTLE).json()["ticket_id"]
    stored = api.post(f"/api/v1/tickets/{ticket_id}/analysis").json()
    stateless = api.post("/api/v1/tickets/analyze", json=SHUTTLE).json()

    for body in (stored, stateless):
        del body["analysis_id"], body["meta"]["latency_ms"]
        for fact in ("booking", "payment", "refund"):
            body["verified_facts"][fact].pop("retrieved_at")  # looked up at different moments
    assert stored == stateless


def test_a_failed_analysis_leaves_the_ticket_unchanged() -> None:
    api = client()
    ticket_id = api.post("/api/v1/tickets", json=UNRECORDED).json()["ticket_id"]

    assert_error(api.post(f"/api/v1/tickets/{ticket_id}/analysis"), 422, "no_replay_recording")

    stored = api.get(f"/api/v1/tickets/{ticket_id}").json()
    assert stored["status"] == "new"
    assert stored["latest_analysis"] is None


# GET /api/v1/tickets


def test_the_inbox_lists_new_tickets_first_then_by_priority() -> None:
    api = client()
    shuttle = api.post("/api/v1/tickets", json=SHUTTLE).json()["ticket_id"]  # urgent once analysed
    refund = api.post("/api/v1/tickets", json=REFUND).json()["ticket_id"]  # older, analysed
    new = api.post("/api/v1/tickets", json=UNRECORDED).json()["ticket_id"]  # stays new
    for ticket_id in (shuttle, refund):
        assert api.post(f"/api/v1/tickets/{ticket_id}/analysis").status_code == 200

    rows = api.get("/api/v1/tickets").json()["tickets"]

    assert [row["ticket_id"] for row in rows] == [new, shuttle, refund]
    new_row, shuttle_row = rows[0], rows[1]
    assert new_row["status"] == "new"
    assert (new_row["category"], new_row["subcategory"], new_row["priority"]) == (None, None, None)
    assert shuttle_row["priority"] == {"level": "urgent", "source": "rules"}  # final, R1
    assert shuttle_row["category"] == "arrival_access"
    assert shuttle_row["preview"] == SHUTTLE["body"]  # 149 characters: under the 160 limit
    assert "body" not in shuttle_row


def test_an_empty_inbox() -> None:
    assert client().get("/api/v1/tickets").json() == {"tickets": []}


def test_the_endpoints_are_documented_with_their_errors() -> None:
    paths = client().get("/openapi.json").json()["paths"]

    assert set(paths["/api/v1/tickets"]) == {"get", "post"}
    assert {"404", "422", "502", "503"} <= set(
        paths["/api/v1/tickets/{ticket_id}/analysis"]["post"]["responses"]
    )
    assert "409" in paths["/api/v1/tickets"]["post"]["responses"]
    assert "404" in paths["/api/v1/tickets/{ticket_id}"]["get"]["responses"]


# Seed tickets (ADR 0013)


def test_the_app_starts_with_the_seed_tickets_unanalysed() -> None:
    api = TestClient(create_app(Settings()))

    rows = api.get("/api/v1/tickets").json()["tickets"]

    assert len(rows) == len(json.loads(SEED_FILE.read_text())["tickets"])
    assert {row["status"] for row in rows} == {"new"}


def test_seed_tickets_cover_replay_and_its_missing_recording_state() -> None:
    recorded = {
        json.loads(path.read_text())["ticket"]["body"] for path in RECORDINGS.glob("*.json")
    }
    seeds = [request.body for request in load_seed_tickets(SEED_FILE)]

    assert recorded <= set(seeds)  # every recording can be analysed from the inbox
    assert any(body not in recorded for body in seeds)  # and no_replay_recording can be seen


def test_seed_tickets_are_not_evaluation_tickets() -> None:
    evaluation = {
        json.loads(line)["request"]["body"] for line in EVALUATION.read_text().splitlines()
    }

    assert not evaluation & {request.body for request in load_seed_tickets(SEED_FILE)}


def test_an_invalid_seed_file_stops_startup(tmp_path: Path) -> None:
    bad = tmp_path / "seed.json"
    bad.write_text(json.dumps({"tickets": [{**SHUTTLE, "received_at": "2026-12-07T07:42:00"}]}))

    with pytest.raises(ConfigurationError, match="Invalid seed tickets"):
        create_app(Settings(seed_tickets=bad))


def test_a_stored_analysis_keeps_usage_and_cost() -> None:
    from interpretation.models import RawInterpretation, TicketText
    from interpretation.provider_interface import ProviderResult, TokenUsage

    output = json.loads((RECORDINGS / "shuttle-not-arrived.json").read_text())["output"]

    class Provider:
        def interpret(self, ticket: TicketText) -> ProviderResult:
            return ProviderResult(
                interpretation=RawInterpretation.model_validate(output),
                model="m",
                prompt_version="p",
                usage=TokenUsage(input_tokens=2000, output_tokens=200, total_tokens=2200),
                estimated_cost_usd="0.001120",
            )

    app = create_app(
        Settings(), interpretation_provider=Provider(), ticket_store=InMemoryTicketStore()
    )
    api = TestClient(app)
    ticket_id = api.post("/api/v1/tickets", json=SHUTTLE).json()["ticket_id"]
    api.post(f"/api/v1/tickets/{ticket_id}/analysis")

    meta = api.get(f"/api/v1/tickets/{ticket_id}").json()["latest_analysis"]["meta"]
    assert meta["usage"] == {"input_tokens": 2000, "output_tokens": 200}
    assert meta["estimated_cost_usd"] == "0.001120"
