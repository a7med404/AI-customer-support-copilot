"""The normalised `Interpretation` schema enforces its own rules.

Its shape matches the `interpretation` section of the analyze contract
(docs/api/tickets-analyze.md); entity formats follow
docs/product/ticket-taxonomy.md#entities-canonical-list.
"""

from copy import deepcopy
from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from supportpilot.domain.models import Entities, Interpretation
from supportpilot.domain.taxonomy import Sentiment

VALID: dict[str, Any] = {
    "summary": "Customer reports waiting 40 minutes for the shuttle at P3.",
    "category": "arrival_access",
    "subcategory": "shuttle_not_arrived",
    "intent": "report_problem",
    "sentiment": "negative",
    "priority_suggestion": {"level": "urgent", "reason": "Customer is waiting at the car park."},
    "entities": {
        "booking_reference": "PF-48213",
        "airport": "Amsterdam",
        "car_park": "P3",
        "flight_time": "10:15",
        "flight_number": "KL1234",
        "licence_plate": "AB12CD",
        "dates": [{"value": "2026-12-06", "role": "start"}],
        "amounts": [{"value": "64.50", "currency": "EUR"}],
    },
}


def with_(**changes: Any) -> dict[str, Any]:
    data = deepcopy(VALID)
    data.update(changes)
    return data


def with_entity(**changes: Any) -> dict[str, Any]:
    data = deepcopy(VALID)
    data["entities"].update(changes)
    return data


def error_fields(data: dict[str, Any]) -> set[tuple]:
    with pytest.raises(ValidationError) as exc_info:
        Interpretation.model_validate(data)
    return {error["loc"] for error in exc_info.value.errors()}


# Valid data


def test_full_interpretation_is_valid() -> None:
    interpretation = Interpretation.model_validate(VALID)
    assert interpretation.entities.dates[0].value == date(2026, 12, 6)


def test_serializes_to_the_contract_shape() -> None:
    dumped = Interpretation.model_validate(VALID).model_dump(mode="json")
    assert dumped == VALID


@pytest.mark.parametrize("sentiment", [s.value for s in Sentiment])
def test_every_sentiment_is_accepted(sentiment: str) -> None:
    assert Interpretation.model_validate(with_(sentiment=sentiment)).sentiment == sentiment


# Optional entities: not mentioned = None / []


def test_entities_default_to_not_mentioned() -> None:
    assert Entities().model_dump() == {
        "booking_reference": None,
        "airport": None,
        "car_park": None,
        "flight_time": None,
        "flight_number": None,
        "licence_plate": None,
        "dates": [],
        "amounts": [],
    }


def test_interpretation_with_no_entities_mentioned_is_valid() -> None:
    interpretation = Interpretation.model_validate(with_(entities={}))
    assert interpretation.entities == Entities()


@pytest.mark.parametrize(
    "field",
    ["booking_reference", "airport", "car_park", "flight_time", "flight_number", "licence_plate"],
)
def test_each_optional_entity_may_be_null(field: str) -> None:
    interpretation = Interpretation.model_validate(with_entity(**{field: None}))
    assert getattr(interpretation.entities, field) is None


# Invalid labels


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        pytest.param({"category": "parking"}, ("category",), id="unknown category"),
        pytest.param({"subcategory": "shuttle_late"}, ("subcategory",), id="unknown subcategory"),
        pytest.param({"sentiment": "furious"}, ("sentiment",), id="unknown sentiment"),
        pytest.param({"sentiment": "Negative"}, ("sentiment",), id="sentiment wrong case"),
        pytest.param({"intent": "escalate"}, ("intent",), id="unknown intent"),
        pytest.param(
            {"priority_suggestion": {"level": "critical", "reason": "x"}},
            ("priority_suggestion", "level"),
            id="unknown priority",
        ),
    ],
)
def test_invalid_labels_are_rejected(changes: dict, field: tuple) -> None:
    assert field in error_fields(with_(**changes))


def test_subcategory_from_another_category_is_rejected() -> None:
    with pytest.raises(ValidationError, match="does not belong to category"):
        Interpretation.model_validate(with_(subcategory="double_charge"))


# Missing fields


@pytest.mark.parametrize(
    "field",
    [
        "summary",
        "category",
        "subcategory",
        "intent",
        "sentiment",
        "priority_suggestion",
        "entities",
    ],
)
def test_required_fields_are_required(field: str) -> None:
    data = deepcopy(VALID)
    del data[field]
    assert (field,) in error_fields(data)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        pytest.param({"summary": ""}, ("summary",), id="summary empty"),
        pytest.param({"summary": "  "}, ("summary",), id="summary blank"),
        pytest.param(
            {"priority_suggestion": {"level": "high"}},
            ("priority_suggestion", "reason"),
            id="priority reason missing",
        ),
    ],
)
def test_empty_or_incomplete_fields_are_rejected(changes: dict, field: tuple) -> None:
    assert field in error_fields(with_(**changes))


# Malformed entity values


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        pytest.param({"booking_reference": "PF-4821"}, "booking_reference", id="ref 4 digits"),
        pytest.param({"booking_reference": "pf-48213"}, "booking_reference", id="ref lowercase"),
        pytest.param({"booking_reference": "PF48213"}, "booking_reference", id="ref no hyphen"),
        pytest.param({"booking_reference": "PF-4821３"}, "booking_reference", id="ref non-ASCII"),
        pytest.param({"flight_time": "9:05"}, "flight_time", id="time not zero-padded"),
        pytest.param({"flight_time": "24:00"}, "flight_time", id="time out of range"),
        pytest.param({"flight_time": "10.15"}, "flight_time", id="time wrong separator"),
        pytest.param({"flight_number": "kl1234"}, "flight_number", id="flight lowercase"),
        pytest.param({"flight_number": "KL 1234"}, "flight_number", id="flight with space"),
        pytest.param({"licence_plate": "ab12cd"}, "licence_plate", id="plate lowercase"),
        pytest.param({"licence_plate": "AB-12-CD"}, "licence_plate", id="plate with hyphens"),
        pytest.param({"licence_plate": ""}, "licence_plate", id="plate empty"),
        pytest.param({"airport": " Amsterdam"}, "airport", id="airport untrimmed"),
        pytest.param({"car_park": ""}, "car_park", id="car park empty"),
    ],
)
def test_malformed_entity_values_are_rejected(changes: dict, field: str) -> None:
    assert ("entities", field) in error_fields(with_entity(**changes))


@pytest.mark.parametrize(
    ("item", "field"),
    [
        pytest.param({"value": "2026-13-01", "role": "start"}, "value", id="impossible date"),
        pytest.param({"value": "tomorrow", "role": "start"}, "value", id="date not ISO"),
        pytest.param({"value": "2026-12-06", "role": "arrival"}, "role", id="unknown date role"),
        pytest.param({"value": "2026-12-06"}, "role", id="date role missing"),
    ],
)
def test_malformed_dates_are_rejected(item: dict, field: str) -> None:
    assert ("entities", "dates", 0, field) in error_fields(with_entity(dates=[item]))


@pytest.mark.parametrize(
    ("item", "field"),
    [
        pytest.param({"value": "sixty", "currency": "EUR"}, "value", id="amount not a number"),
        pytest.param({"value": "1E+3", "currency": "EUR"}, "value", id="amount exponent"),
        pytest.param({"value": "64,50", "currency": "EUR"}, "value", id="amount decimal comma"),
        pytest.param({"value": "64.50", "currency": "eur"}, "currency", id="currency lowercase"),
        pytest.param({"value": "64.50", "currency": "€"}, "currency", id="currency symbol"),
        pytest.param({"value": "64.50", "currency": "EURO"}, "currency", id="currency 4 letters"),
    ],
)
def test_malformed_amounts_are_rejected(item: dict, field: str) -> None:
    assert ("entities", "amounts", 0, field) in error_fields(with_entity(amounts=[item]))


# Claims vs verified facts


def test_fields_are_exactly_the_contract_interpretation_fields() -> None:
    assert set(Interpretation.model_fields) == {
        "summary",
        "category",
        "subcategory",
        "intent",
        "sentiment",
        "priority_suggestion",
        "entities",
    }
    assert set(Entities.model_fields) == {
        "booking_reference",
        "airport",
        "car_park",
        "flight_time",
        "flight_number",
        "licence_plate",
        "dates",
        "amounts",
    }


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"verified_facts": {"booking": {"status": "verified"}}}, id="verified facts"),
        pytest.param({"booking_status": "confirmed"}, id="booking status"),
        pytest.param({"confidence": 0.9}, id="confidence score"),
    ],
)
def test_fact_and_unknown_fields_are_rejected(changes: dict) -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Interpretation.model_validate(with_(**changes))


def test_entities_cannot_carry_facts() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Interpretation.model_validate(with_entity(refund_status="paid"))
