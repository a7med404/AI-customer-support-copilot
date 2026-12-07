"""Entity normalisation (docs/product/ticket-taxonomy.md#entities-canonical-list).

An entity that can't be normalised is dropped with an `invalid_entity_dropped` warning;
the rest of the interpretation is kept.
"""

from datetime import date
from typing import Any

import pytest

from supportpilot.domain.interpretation import normalize_interpretation, parse_provider_output
from supportpilot.domain.models import Interpretation, WarningCode


def normalize(output: dict[str, Any], **entities: Any):
    output["entities"].update(entities)
    return normalize_interpretation(parse_provider_output(output))


def test_clean_output_needs_no_changes(valid_output: dict[str, Any]) -> None:
    interpretation, warnings = normalize(valid_output)
    assert isinstance(interpretation, Interpretation)
    assert warnings == []
    assert interpretation.summary == valid_output["summary"]
    assert interpretation.entities.booking_reference == "PF-48213"


@pytest.mark.parametrize(
    ("field", "raw", "normalized"),
    [
        ("booking_reference", "pf48213", "PF-48213"),
        ("booking_reference", "PF 48213", "PF-48213"),
        ("booking_reference", " pf-48213 ", "PF-48213"),
        ("flight_time", "9:05", "09:05"),
        ("flight_time", "23:59", "23:59"),
        ("flight_number", "kl 1234", "KL1234"),
        ("flight_number", "U2 89", "U289"),
        ("licence_plate", "ab-12 cd", "AB12CD"),
        ("airport", "  Amsterdam  ", "Amsterdam"),
        ("car_park", "", None),
        ("booking_reference", "   ", None),
    ],
)
def test_entities_are_normalized(
    valid_output: dict[str, Any], field: str, raw: str, normalized: str | None
) -> None:
    interpretation, warnings = normalize(valid_output, **{field: raw})
    assert getattr(interpretation.entities, field) == normalized
    assert warnings == []


@pytest.mark.parametrize(
    ("field", "raw"),
    [
        ("booking_reference", "PF-4821"),
        ("booking_reference", "PF-482130"),
        ("booking_reference", "AB-48213"),
        ("booking_reference", "PF-4821３"),
        ("flight_time", "24:00"),
        ("flight_time", "10.15"),
        ("flight_time", "quarter past ten"),
        ("flight_number", "K1"),
        ("flight_number", "KLM12345"),
    ],
)
def test_invalid_entities_are_dropped_with_a_warning(
    valid_output: dict[str, Any], field: str, raw: str
) -> None:
    interpretation, warnings = normalize(valid_output, **{field: raw})
    assert getattr(interpretation.entities, field) is None
    assert [w.code for w in warnings] == [WarningCode.INVALID_ENTITY_DROPPED]
    assert field in warnings[0].message
    # The rest of the interpretation is kept.
    assert interpretation.category == valid_output["category"]


def test_valid_dates_and_amounts_are_kept(valid_output: dict[str, Any]) -> None:
    interpretation, warnings = normalize(
        valid_output,
        dates=[{"value": "2026-12-06", "role": "start"}],
        amounts=[{"value": " 64.50 ", "currency": "eur"}],
    )
    assert warnings == []
    assert interpretation.entities.dates[0].value == date(2026, 12, 6)
    assert interpretation.entities.dates[0].role == "start"
    assert interpretation.entities.amounts[0].model_dump() == {"value": "64.50", "currency": "EUR"}


@pytest.mark.parametrize(
    "item",
    [
        {"value": "06/12/2026", "role": "start"},
        {"value": "2026-13-01", "role": "start"},
        {"value": "2026-W49-1", "role": "start"},
        {"value": "2026-12-06", "role": "arrival"},
    ],
)
def test_invalid_date_items_are_dropped(valid_output: dict[str, Any], item: dict) -> None:
    keep = {"value": "2026-12-07", "role": "end"}
    interpretation, warnings = normalize(valid_output, dates=[item, keep])
    assert [d.value for d in interpretation.entities.dates] == [date(2026, 12, 7)]
    assert [w.code for w in warnings] == [WarningCode.INVALID_ENTITY_DROPPED]


@pytest.mark.parametrize(
    "item",
    [
        {"value": "sixty", "currency": "EUR"},
        {"value": "NaN", "currency": "EUR"},
        {"value": "64.50", "currency": "€"},
        {"value": "64.50", "currency": "EURO"},
    ],
)
def test_invalid_amount_items_are_dropped(valid_output: dict[str, Any], item: dict) -> None:
    interpretation, warnings = normalize(valid_output, amounts=[item])
    assert interpretation.entities.amounts == []
    assert [w.code for w in warnings] == [WarningCode.INVALID_ENTITY_DROPPED]


def test_each_dropped_entity_gets_its_own_warning(valid_output: dict[str, Any]) -> None:
    _, warnings = normalize(
        valid_output,
        booking_reference="PF-1",
        flight_time="99:99",
        amounts=[{"value": "x", "currency": "EUR"}],
    )
    assert len(warnings) == 3
