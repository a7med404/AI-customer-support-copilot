"""Investigation inside the analysis (D19): both analysis endpoints return the verified facts,
claim checks and policies that follow the AI's interpretation. A fake provider stands in for
the model; the business services and policies are the real mocks unless a test needs a fault."""

import copy
from collections.abc import Iterable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from core.config import Settings
from core.errors import BusinessServiceUnavailable, PolicyRetrievalUnavailable
from core.taxonomy import Category
from interpretation.models import RawInterpretation, TicketText
from interpretation.provider_interface import ProviderResult
from investigation.investigate import BusinessServices
from main import create_app
from tests.support.investigation import POLICIES, business_services
from tickets.store import InMemoryTicketStore


def request_body(body: str, **changes: Any) -> dict[str, Any]:
    return {
        "channel": "email",
        "subject": None,
        "body": body,
        "customer_email": "lisa.bos@example.com",
        "received_at": "2026-12-07T09:30:00+01:00",
        "external_id": "T-1",
        "booking_reference": None,
        **changes,
    }


def interpretation(valid_output: dict[str, Any], **entities: Any) -> dict[str, Any]:
    """The model's output for a double-charge ticket, with the given entities."""
    output = copy.deepcopy(valid_output)
    output.update(
        category="payment",
        subcategory="double_charge",
        intent="get_refund",
        summary="Customer reports being charged twice.",
    )
    defaults = {"booking_reference": None, "airport": None, "car_park": None, "flight_time": None}
    output["entities"].update({**defaults, **entities})
    return output


class CountingProvider:
    def __init__(self, output: dict[str, Any]) -> None:
        self.output = output
        self.calls: list[TicketText] = []

    def interpret(self, ticket: TicketText) -> ProviderResult:
        self.calls.append(ticket)
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(self.output),
            model="fake-model",
            prompt_version="analyze-v2",
        )


class BrokenLibrary:
    version = "unused"

    def get(self, policy_id: str):
        raise PolicyRetrievalUnavailable("index missing")

    def search(self, query: str, *, limit: int = 3, categories: Iterable[Category] | None = None):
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


def analyse(provider, body: str, services=None, policies=POLICIES, **changes) -> dict[str, Any]:
    response = client(provider, services, policies).post(
        "/api/v1/tickets/analyze", json=request_body(body, **changes)
    )
    assert response.status_code == 200, response.json()
    return response.json()


DOUBLE_CHARGE = "I was charged twice for booking PF-27741, 89.00 EUR each time. Please refund one."


# The whole analysis


def test_one_request_returns_interpretation_and_investigation(valid_output) -> None:
    provider = CountingProvider(
        interpretation(
            valid_output,
            booking_reference="PF-27741",
            amounts=[{"value": "89.00", "currency": "EUR"}],
        )
    )
    body = analyse(provider, DOUBLE_CHARGE)

    assert len(provider.calls) == 1  # one LLM call; investigation adds none
    assert body["interpretation"]["source"] == "llm"
    facts = body["verified_facts"]
    assert facts["source"] == "business_api"
    assert facts["booking_reference_used"] == {"value": "PF-27741", "origin": "extracted"}
    assert [facts[f]["status"] for f in ("booking", "payment", "refund")] == ["verified"] * 3
    assert facts["payment"]["data"]["successful_charges"] == 2
    assert facts["unknowns"] == []
    assert body["claim_checks"]["source"] == "rules"
    assert [(c["field"], c["outcome"]) for c in body["claim_checks"]["checks"]] == [
        ("booking_reference", "matches"),
        ("amount", "matches"),
    ]
    assert body["policies"]["source"] == "policy_retrieval"
    assert body["policies"]["status"] == "retrieved"
    assert body["policies"]["passages"][0]["passage_id"] == "payments#double-charges"
    assert body["meta"]["policy_version"] == POLICIES.version
    assert body["warnings"] == []


def test_the_request_field_reference_is_used_and_marked_as_such(valid_output) -> None:
    body = analyse(
        CountingProvider(interpretation(valid_output)),
        "I was charged twice.",
        booking_reference="PF-27741",
    )

    assert body["verified_facts"]["booking_reference_used"] == {
        "value": "PF-27741",
        "origin": "request_field",
    }
    assert body["verified_facts"]["booking"]["status"] == "verified"


def test_each_business_source_is_asked_once(valid_output) -> None:
    calls: list[str] = []
    real = business_services()

    class Recording:
        def find(self, reference):
            calls.append(f"booking {reference}")
            return real.bookings.find(reference)

        def payment_for(self, booking_id):
            calls.append(f"payment {booking_id}")
            return real.payments.payment_for(booking_id)

        def refunds_for(self, booking_id):
            calls.append(f"refund {booking_id}")
            return real.refunds.refunds_for(booking_id)

    recording = Recording()
    analyse(
        CountingProvider(interpretation(valid_output, booking_reference="PF-27741")),
        DOUBLE_CHARGE,
        services=BusinessServices(recording, recording, recording),
    )

    assert calls == ["booking PF-27741", "payment bk_27741", "refund bk_27741"]


# Missing information


def test_no_booking_reference(valid_output) -> None:
    body = analyse(CountingProvider(interpretation(valid_output)), "I was charged twice.")
    facts = body["verified_facts"]

    assert facts["booking_reference_used"] is None
    assert facts["booking"] == {
        "source": "booking_service",
        "status": "not_looked_up",
        "reason": "no_booking_reference",
        "retrieved_at": None,
        "data": None,
    }
    assert facts["unknowns"] == ["booking", "payment", "refund"]
    assert body["policies"]["status"] == "retrieved"


def test_a_booking_that_does_not_exist(valid_output) -> None:
    body = analyse(
        CountingProvider(interpretation(valid_output)),
        "I was charged twice.",
        booking_reference="PF-99999",
    )
    facts = body["verified_facts"]

    assert facts["booking"]["status"] == "not_found"
    assert facts["booking"]["retrieved_at"] is not None  # the service answered
    assert facts["payment"]["reason"] == "booking_not_found"
    assert [w["code"] for w in body["warnings"]] == ["claim_differs_from_records"]


def test_a_booking_without_a_payment_record(valid_output) -> None:
    body = analyse(
        CountingProvider(interpretation(valid_output)),
        "Was my booking paid?",
        booking_reference="PF-70003",
        customer_email="nina.nopay@example.com",
    )

    assert body["verified_facts"]["payment"]["status"] == "not_found"
    assert body["verified_facts"]["unknowns"] == ["payment"]


def test_no_relevant_policy(valid_output) -> None:
    body = analyse(
        CountingProvider(interpretation(valid_output)),
        "Xyzzy plugh frobnicate?",
        booking_reference="PF-27741",
    )

    assert body["policies"] == {
        "source": "policy_retrieval",
        "status": "none_relevant",
        "passages": [],
    }
    assert body["meta"]["policy_version"] == POLICIES.version
    assert [w["code"] for w in body["warnings"]] == ["low_retrieval_relevance"]


# Partial failures stay 200 with the rest of the result


def test_payment_service_down(valid_output) -> None:
    body = analyse(
        CountingProvider(interpretation(valid_output)),
        "Was my booking paid?",
        booking_reference="PF-70006",
        customer_email="pim.payerror@example.com",
    )
    facts = body["verified_facts"]

    assert facts["booking"]["status"] == "verified"
    assert facts["payment"] == {
        "source": "payment_service",
        "status": "unavailable",
        "reason": "service_error",
        "retrieved_at": None,
        "data": None,
    }
    assert facts["unknowns"] == ["payment"]
    assert body["policies"]["status"] == "retrieved"
    assert [w["code"] for w in body["warnings"]] == ["business_service_unavailable"]


def test_policy_library_down(valid_output) -> None:
    body = analyse(
        CountingProvider(interpretation(valid_output)),
        DOUBLE_CHARGE,
        policies=BrokenLibrary(),
        booking_reference="PF-27741",
    )

    assert body["verified_facts"]["payment"]["status"] == "verified"
    assert body["policies"] == {
        "source": "policy_retrieval",
        "status": "unavailable",
        "passages": [],
    }
    assert body["meta"]["policy_version"] is None
    assert [w["code"] for w in body["warnings"]] == ["policy_retrieval_unavailable"]


def test_every_source_down_still_returns_the_interpretation(valid_output) -> None:
    class Down:
        def find(self, reference):
            raise BusinessServiceUnavailable("booking_service", "timeout")

    body = analyse(
        CountingProvider(interpretation(valid_output)),
        DOUBLE_CHARGE,
        services=BusinessServices(Down(), Down(), Down()),
        policies=BrokenLibrary(),
        booking_reference="PF-27741",
    )

    assert body["interpretation"]["category"] == "payment"
    assert body["verified_facts"]["unknowns"] == ["booking", "payment", "refund"]
    assert [w["code"] for w in body["warnings"]] == [
        "business_service_unavailable",
        "policy_retrieval_unavailable",
    ]


def test_an_unexpected_investigation_failure_is_a_plain_500(valid_output) -> None:
    class Broken:
        def find(self, reference):
            raise RuntimeError("secret internal detail")

    response = client(
        CountingProvider(interpretation(valid_output)),
        services=BusinessServices(Broken(), Broken(), Broken()),
    ).post("/api/v1/tickets/analyze", json=request_body("Hi", booking_reference="PF-27741"))

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text


# Trust boundaries


@pytest.mark.parametrize(
    "smuggled",
    [
        {"interpretation": {"category": "refund"}},
        {"verified_facts": {"booking": {"status": "verified"}}},
        {"claim_checks": []},
    ],
)
def test_a_client_cannot_supply_interpretation_or_facts(valid_output, smuggled) -> None:
    response = client(CountingProvider(interpretation(valid_output))).post(
        "/api/v1/tickets/analyze", json={**request_body("Hi"), **smuggled}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_claims_stay_claims(valid_output) -> None:
    body = analyse(
        CountingProvider(
            interpretation(
                valid_output,
                booking_reference="PF-27741",
                amounts=[{"value": "40.00", "currency": "EUR"}],
            )
        ),
        "I paid 40.00 EUR for PF-27741.",
    )

    amount = next(c for c in body["claim_checks"]["checks"] if c["field"] == "amount")
    assert amount["claimed"] == "40.00 EUR"
    assert amount["claimed_from"] == "extracted"
    assert amount["outcome"] == "differs"
    price = body["verified_facts"]["payment"]["data"]["booking_price"]
    assert price == {"value": "89.00", "currency": "EUR"}  # the record, not the claim


def test_passages_cite_their_policy(valid_output) -> None:
    body = analyse(CountingProvider(interpretation(valid_output)), DOUBLE_CHARGE)

    for passage in body["policies"]["passages"]:
        assert set(passage) == {"document_id", "title", "passage_id", "text", "score"}
        document = POLICIES.get(passage["document_id"])
        assert document is not None and passage["title"] == document.title
        section = passage["passage_id"].removeprefix(passage["document_id"] + "#")
        assert passage["text"] == document.section(section).text


def test_interpretation_warnings_come_before_investigation_warnings(valid_output) -> None:
    output = interpretation(valid_output, booking_reference="PF-4821")  # malformed: dropped
    body = analyse(CountingProvider(output), "Xyzzy plugh?")

    assert [w["code"] for w in body["warnings"]] == [
        "invalid_entity_dropped",
        "low_retrieval_relevance",
    ]


# Stored tickets keep the investigation with their analysis


def test_a_stored_analysis_keeps_its_investigation(valid_output) -> None:
    provider = CountingProvider(interpretation(valid_output, booking_reference="PF-27741"))
    api = client(provider)
    ticket_id = api.post("/api/v1/tickets", json=request_body(DOUBLE_CHARGE)).json()["ticket_id"]

    analysed = api.post(f"/api/v1/tickets/{ticket_id}/analysis").json()
    stored = api.get(f"/api/v1/tickets/{ticket_id}").json()["latest_analysis"]

    assert len(provider.calls) == 1
    assert analysed["verified_facts"]["booking"]["status"] == "verified"
    assert stored == analysed  # returned again exactly as analysed, without new lookups


def test_the_openapi_schema_describes_the_investigation_sections() -> None:
    schemas = client(CountingProvider({})).get("/openapi.json").json()["components"]["schemas"]
    response = schemas["AnalyzeTicketResponse"]["properties"]

    for section in ("verified_facts", "claim_checks", "policies"):
        assert section in response
        assert section not in schemas["AnalyzeTicketResponse"].get("required", [])
    assert "policy_version" in schemas["AnalysisMeta"]["properties"]
    assert set(schemas["PolicyPassageSection"]["properties"]) == {
        "document_id",
        "title",
        "passage_id",
        "text",
        "score",
    }
