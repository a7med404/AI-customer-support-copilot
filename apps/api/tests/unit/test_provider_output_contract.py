"""The provider output contract: any shape or label problem rejects the whole output."""

from copy import deepcopy
from typing import Any

import pytest

from supportpilot.domain.errors import InvalidProviderOutputError
from supportpilot.domain.interpretation import parse_provider_output
from supportpilot.domain.taxonomy import Category, Subcategory


def test_valid_output_is_accepted(valid_output: dict[str, Any]) -> None:
    raw = parse_provider_output(valid_output)
    assert raw.category is Category.ARRIVAL_ACCESS
    assert raw.subcategory is Subcategory.SHUTTLE_NOT_ARRIVED


def _set(data: dict[str, Any], path: str, value: Any) -> dict[str, Any]:
    """Copy of data with the dotted path set to value, or removed if value is _REMOVE."""
    result = deepcopy(data)
    *parents, key = path.split(".")
    target = result
    for parent in parents:
        target = target[parent]
    if value is _REMOVE:
        del target[key]
    else:
        target[key] = value
    return result


_REMOVE = object()


@pytest.mark.parametrize(
    ("path", "value"),
    [
        # Labels outside the taxonomy
        pytest.param("category", "parking", id="unknown category"),
        pytest.param("category", "Arrival_Access", id="category wrong case"),
        pytest.param("subcategory", "shuttle_late", id="unknown subcategory"),
        pytest.param("subcategory", "double_charge", id="subcategory from another category"),
        pytest.param("intent", "escalate", id="unknown intent"),
        pytest.param("sentiment", "furious", id="unknown sentiment"),
        pytest.param("priority_suggestion.level", "critical", id="unknown priority"),
        # Missing fields
        pytest.param("summary", _REMOVE, id="summary missing"),
        pytest.param("category", _REMOVE, id="category missing"),
        pytest.param("priority_suggestion.reason", _REMOVE, id="priority reason missing"),
        pytest.param("entities", _REMOVE, id="entities missing"),
        pytest.param("entities.dates", _REMOVE, id="entity list missing"),
        pytest.param("entities.booking_reference", _REMOVE, id="entity key missing"),
        # Malformed fields
        pytest.param("summary", "   ", id="summary blank"),
        pytest.param("summary", 42, id="summary not text"),
        pytest.param("priority_suggestion.reason", "", id="priority reason empty"),
        pytest.param("entities.dates", "2026-12-01", id="dates not a list"),
        pytest.param("entities.amounts", [{"value": "10"}], id="amount item missing currency"),
        pytest.param("entities.airport", ["Amsterdam"], id="entity wrong type"),
        # Extra fields
        pytest.param("verified_booking", {"status": "confirmed"}, id="extra top-level field"),
        pytest.param("entities.customer_email", "x@example.com", id="extra entity"),
    ],
)
def test_invalid_output_is_rejected(valid_output: dict[str, Any], path: str, value: Any) -> None:
    with pytest.raises(InvalidProviderOutputError):
        parse_provider_output(_set(valid_output, path, value))


def test_subcategory_mismatch_error_names_both_labels(valid_output: dict[str, Any]) -> None:
    with pytest.raises(InvalidProviderOutputError, match="double_charge.*arrival_access"):
        parse_provider_output(_set(valid_output, "subcategory", "double_charge"))


@pytest.mark.parametrize(
    ("category", "subcategory"),
    [
        ("booking", "change_dates"),
        ("payment", "double_charge"),
        ("damage_incident", "lost_property"),
        ("other", "spam"),
    ],
)
def test_matching_category_and_subcategory_are_accepted(
    valid_output: dict[str, Any], category: str, subcategory: str
) -> None:
    data = {**valid_output, "category": category, "subcategory": subcategory}
    assert parse_provider_output(data).subcategory == subcategory
