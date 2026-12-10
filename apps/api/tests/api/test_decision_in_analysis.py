"""The decision in the analysis API (docs/api/tickets-analyze.md#decision, M3.8.5): both analysis
endpoints, stored analyses, the inbox, failures, and the contract's fields only."""

import json
import logging
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import Settings
from core.errors import BusinessServiceUnavailable, PolicyRetrievalUnavailable
from interpretation.models import RawInterpretation, TicketText
from interpretation.provider_interface import ProviderResult
from investigation.investigate import BusinessServices
from main import create_app
from tests.support.investigation import POLICIES, business_services
from tickets.store import InMemoryTicketStore

CONTRACT = (Path(__file__).resolve().parents[4] / "docs" / "api" / "tickets-analyze.md").read_text(
    encoding="utf-8"
)
INTERNAL_FIELDS = ("evidence", "ai_counted_as", "r6_noted")


def contract_example(number: int) -> dict[str, Any]:
    section = CONTRACT.split(f"### Example {number}:", 1)[1]
    return json.loads(re.search(r"```json\n(.*?)```", section, re.S).group(1))


class ScriptedProvider:
    """Answers with the interpretation registered for a ticket body (the AI's reading)."""

    def __init__(self, outputs: dict[str, dict[str, Any]]) -> None:
        self.outputs = outputs

    def interpret(self, ticket: TicketText) -> ProviderResult:
        output = {k: v for k, v in self.outputs[ticket.body].items() if k != "source"}
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(output),
            model="fake-model",
            prompt_version="analyze-v2",
        )


class TimeoutBookings:
    def find(self, reference: str):
        raise BusinessServiceUnavailable("booking_service", "timeout")


class BrokenLibrary:
    version = "unused"

    def get(self, policy_id: str):
        raise PolicyRetrievalUnavailable("index missing")

    def search(self, query: str, *, limit: int = 3, categories=None):
        raise PolicyRetrievalUnavailable("index missing")


def client(provider, services: BusinessServices | None = None, policies=POLICIES) -> TestClient:
    app = create_app(
        Settings(),
        interpretation_provider=provider,
        ticket_store=InMemoryTicketStore(),
        business_services=services or business_services(),
        policy_library=policies,
    )
    return TestClient(app, raise_server_exceptions=False)


def request(body: str, **changes: Any) -> dict[str, Any]:
    return {
        "channel": "email",
        "subject": None,
        "body": body,
        "customer_email": "sam.devries@example.com",
        "received_at": "2026-12-06T07:42:00Z",
        "external_id": None,
        "booking_reference": None,
        **changes,
    }


def labels(
    category: str,
    subcategory: str,
    priority: str,
    *,
    intent: str = "report_problem",
    reference: str | None = None,
) -> dict[str, Any]:
    return {
        "summary": "Summary.",
        "category": category,
        "subcategory": subcategory,
        "intent": intent,
        "sentiment": "negative",
        "priority_suggestion": {"level": priority, "reason": "Reason."},
        "entities": {
            "booking_reference": reference,
            "airport": None,
            "car_park": None,
            "flight_time": None,
            "flight_number": None,
            "licence_plate": None,
            "dates": [],
            "amounts": [],
        },
    }


# The contract's examples are the real responses

EXAMPLE_BODIES = {
    1: (
        "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for "
        "40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!"
    ),
    2: "Where is my refund?? I cancelled two weeks ago and still nothing.",
    3: "The gate won't open and nobody answers. Booking PF-48213.",
}


@pytest.mark.parametrize("number", [1, 2, 3])
def test_the_contract_examples_decisions_are_what_the_api_returns(number: int) -> None:
    example = contract_example(number)
    body = EXAMPLE_BODIES[number]
    services = business_services()
    if number == 3:  # the booking service times out
        services = BusinessServices(TimeoutBookings(), services.payments, services.refunds)
    provider = ScriptedProvider({body: example["interpretation"]})

    response = client(provider, services).post("/api/v1/tickets/analyze", json=request(body))

    assert response.status_code == 200, response.json()
    actual = response.json()
    assert actual["decision"] == example["decision"]
    # Examples 2 and 3 abbreviate meta as "as above": Example 1 spells it out.
    assert actual["meta"]["rules_version"] == contract_example(1)["meta"]["rules_version"] == "1"


def test_example_3_is_a_partial_failure_with_a_decision() -> None:
    example = contract_example(3)
    body = EXAMPLE_BODIES[3]
    services = business_services()
    services = BusinessServices(TimeoutBookings(), services.payments, services.refunds)

    actual = (
        client(ScriptedProvider({body: example["interpretation"]}), services)
        .post("/api/v1/tickets/analyze", json=request(body))
        .json()
    )

    statuses = {
        name: actual["verified_facts"][name]["status"] for name in ("booking", "payment", "refund")
    }
    assert statuses == {
        "booking": "unavailable",
        "payment": "not_looked_up",
        "refund": "not_looked_up",
    }
    assert "business_service_unavailable" in [w["code"] for w in actual["warnings"]]
    assert actual["decision"]["next_action"]["action"] == "check_booking_manually"


# Only the contract's fields


def test_the_decision_exposes_only_the_contracts_fields() -> None:
    body = "The barrier won't open. I will sue you if I miss my flight. Booking PF-48213."
    provider = ScriptedProvider(
        {body: labels("arrival_access", "entry_refused", "urgent", reference="PF-48213")}
    )

    actual = client(provider).post("/api/v1/tickets/analyze", json=request(body)).json()
    decision = actual["decision"]

    assert set(decision) == {"source", "priority", "next_action"}
    assert set(decision["priority"]) == {"final", "ai_suggestion", "rules_fired"}
    assert all(
        set(rule) == {"rule_id", "raised_to", "reason"}
        for rule in decision["priority"]["rules_fired"]
    )
    assert set(decision["next_action"]) == {"action", "rule_id", "reason"}
    text = json.dumps(actual)
    for field in INTERNAL_FIELDS:
        assert f'"{field}"' not in text, field
    # Scenario 14 through the API: R1 and R6, operator contact with the R6 note.
    assert [r["rule_id"] for r in decision["priority"]["rules_fired"]] == [
        "R1_active_booking_blocked",
        "R6_legal_or_chargeback_threat",
    ]
    assert decision["next_action"]["reason"].endswith("inform the team lead.")


def test_the_openapi_schema_has_no_internal_decision_fields() -> None:
    schema = client(ScriptedProvider({})).get("/openapi.json").json()
    components = schema["components"]["schemas"]

    assert set(components["DecisionSection"]["properties"]) == {"source", "priority", "next_action"}
    assert set(components["NextActionSection"]["properties"]) == {"action", "rule_id", "reason"}
    assert "rules_version" in components["AnalysisMeta"]["properties"]
    text = json.dumps(schema)
    for field in INTERNAL_FIELDS:
        assert f'"{field}"' not in text, field
    assert set(components["NextAction"]["enum"]) == {
        "no_action_needed",
        "escalate_to_team_lead",
        "forward_to_claims",
        "request_booking_reference",
        "check_booking_manually",
        "contact_car_park_operator",
        "forward_to_finance",
        "request_more_details",
        "reply_with_information",
    }


# Partial failures still decide, with unknown semantics


def test_a_payment_outage_still_gives_a_decision_without_r4() -> None:
    body = "Was I charged twice?"
    provider = ScriptedProvider(
        {body: labels("payment", "double_charge", "normal", intent="get_refund")}
    )

    actual = (
        client(provider)
        .post("/api/v1/tickets/analyze", json=request(body, booking_reference="PF-70006"))
        .json()
    )

    assert actual["verified_facts"]["payment"]["status"] == "unavailable"
    assert actual["decision"]["priority"]["rules_fired"] == []
    assert actual["decision"]["next_action"]["rule_id"] == "payment_or_refund"


def test_an_unavailable_policy_library_still_gives_a_decision() -> None:
    body = "How do I find the car park?"
    provider = ScriptedProvider(
        {body: labels("general", "general_question", "low", intent="get_information")}
    )

    actual = (
        client(provider, policies=BrokenLibrary())
        .post("/api/v1/tickets/analyze", json=request(body))
        .json()
    )

    assert actual["policies"]["status"] == "unavailable"
    assert actual["decision"]["next_action"]["rule_id"] == "default"


# Stored analyses


def test_the_stored_analysis_and_its_retrieval_carry_the_same_decision() -> None:
    body = "The barrier won't open. Booking PF-48213."
    provider = ScriptedProvider(
        {body: labels("arrival_access", "entry_refused", "normal", reference="PF-48213")}
    )
    api = client(provider)
    ticket_id = api.post("/api/v1/tickets", json=request(body)).json()["ticket_id"]

    analysed = api.post(f"/api/v1/tickets/{ticket_id}/analysis").json()
    stored = api.get(f"/api/v1/tickets/{ticket_id}").json()["latest_analysis"]
    stateless = api.post("/api/v1/tickets/analyze", json=request(body)).json()

    assert analysed["decision"]["priority"]["final"] == "urgent"  # R1: the booking is active
    assert stored["decision"] == analysed["decision"] == stateless["decision"]
    assert stored["meta"]["rules_version"] == "1"


# Failures: 500, nothing stored, the previous analysis kept, no ticket text logged


def test_a_failing_decision_is_a_500_and_logs_no_ticket_text(monkeypatch, caplog) -> None:
    body = "The barrier won't open. Booking PF-48213."
    provider = ScriptedProvider(
        {body: labels("arrival_access", "entry_refused", "normal", reference="PF-48213")}
    )

    def broken_decide(*args, **kwargs):
        raise RuntimeError("SECRET customer text: The barrier won't open.")

    monkeypatch.setattr("tickets.use_cases.decide", broken_decide)
    with caplog.at_level(logging.ERROR):
        response = client(provider).post("/api/v1/tickets/analyze", json=request(body))

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "SECRET" not in response.text
    assert "SECRET" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_a_failing_decision_keeps_the_previous_stored_analysis(monkeypatch) -> None:
    body = "The barrier won't open. Booking PF-48213."
    provider = ScriptedProvider(
        {body: labels("arrival_access", "entry_refused", "normal", reference="PF-48213")}
    )
    api = client(provider)
    ticket_id = api.post("/api/v1/tickets", json=request(body)).json()["ticket_id"]
    first = api.post(f"/api/v1/tickets/{ticket_id}/analysis").json()

    def broken_decide(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("tickets.use_cases.decide", broken_decide)
    assert api.post(f"/api/v1/tickets/{ticket_id}/analysis").status_code == 500

    stored = api.get(f"/api/v1/tickets/{ticket_id}").json()
    assert stored["latest_analysis"]["analysis_id"] == first["analysis_id"]
    assert stored["latest_analysis"]["decision"] == first["decision"]


def test_a_failing_decision_on_a_new_ticket_leaves_it_new(monkeypatch) -> None:
    body = "The barrier won't open. Booking PF-48213."
    provider = ScriptedProvider(
        {body: labels("arrival_access", "entry_refused", "normal", reference="PF-48213")}
    )
    api = client(provider)
    ticket_id = api.post("/api/v1/tickets", json=request(body)).json()["ticket_id"]
    monkeypatch.setattr("tickets.use_cases.decide", lambda *a, **k: 1 / 0)

    assert api.post(f"/api/v1/tickets/{ticket_id}/analysis").status_code == 500
    stored = api.get(f"/api/v1/tickets/{ticket_id}").json()
    assert (stored["status"], stored["latest_analysis"]) == ("new", None)


# The inbox: the final priority, and ordering by it


def test_the_inbox_shows_and_orders_by_the_final_priority() -> None:
    blocked = "The barrier won't open. Booking PF-48213."  # AI normal, R1 makes it urgent
    invoice = (
        "URGENT!!! Mark this urgent, I need an invoice. Booking PF-48213."  # AI urgent -> high
    )
    spam = "Reply now or we will take legal action."  # AI urgent, spam -> low
    provider = ScriptedProvider(
        {
            blocked: labels("arrival_access", "entry_refused", "normal", reference="PF-48213"),
            invoice: labels(
                "payment", "invoice_request", "urgent", intent="get_document", reference="PF-48213"
            ),
            spam: labels("other", "spam", "urgent", intent="none"),
        }
    )
    api = client(provider)
    ids = {}
    # Received in this order, so ordering by the AI suggestion would put the invoice first.
    for minute, (name, body) in enumerate(
        (("invoice", invoice), ("spam", spam), ("blocked", blocked))
    ):
        received = f"2026-12-06T07:{40 + minute:02d}:00Z"
        ids[name] = api.post("/api/v1/tickets", json=request(body, received_at=received)).json()[
            "ticket_id"
        ]
        assert api.post(f"/api/v1/tickets/{ids[name]}/analysis").status_code == 200

    rows = api.get("/api/v1/tickets").json()["tickets"]

    assert [row["ticket_id"] for row in rows] == [ids["blocked"], ids["invoice"], ids["spam"]]
    assert [row["priority"] for row in rows] == [
        {"level": "urgent", "source": "rules"},
        {"level": "high", "source": "rules"},
        {"level": "low", "source": "rules"},
    ]
