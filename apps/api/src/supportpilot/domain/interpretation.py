"""Validation and normalisation of provider output. Pure functions; no I/O.

- `parse_provider_output` enforces the provider output contract: any shape or label problem
  rejects the whole output (contract error `llm_invalid_output`).
- `normalize_interpretation` cleans entities to the canonical formats defined in
  `supportpilot.domain.models`. An entity that can't be normalised is dropped with an
  `invalid_entity_dropped` warning; the rest of the interpretation is kept.
"""

import re
from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import TypeAdapter, ValidationError

from supportpilot.domain.errors import InvalidProviderOutputError
from supportpilot.domain.models import (
    AmountEntity,
    AnalysisWarning,
    BookingReference,
    DateEntity,
    Entities,
    FlightNumber,
    FlightTime,
    Interpretation,
    RawEntities,
    RawInterpretation,
    WarningCode,
)
from supportpilot.domain.taxonomy import DateRole

# Input rule, not a canonical format: dates must be written YYYY-MM-DD. (date.fromisoformat
# also accepts forms such as week dates, which an extracted date shouldn't be.)
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

_BOOKING_REFERENCE: TypeAdapter[str] = TypeAdapter(BookingReference)
_FLIGHT_TIME: TypeAdapter[str] = TypeAdapter(FlightTime)
_FLIGHT_NUMBER: TypeAdapter[str] = TypeAdapter(FlightNumber)

Dropped = Callable[[str, object], None]
"""Records that an extracted entity was dropped: (field name, original value)."""


def parse_provider_output(data: Mapping[str, Any]) -> RawInterpretation:
    """Validates raw provider output against the output contract."""
    try:
        return RawInterpretation.model_validate(data)
    except ValidationError as error:
        raise InvalidProviderOutputError(
            f"Provider output broke the output contract: {error.error_count()} error(s): {error}"
        ) from error


def normalize_interpretation(
    raw: RawInterpretation,
) -> tuple[Interpretation, list[AnalysisWarning]]:
    """Normalises entities; labels are already validated by the output contract."""
    warnings: list[AnalysisWarning] = []
    entities = _normalize_entities(raw.entities, warnings)
    interpretation = Interpretation(
        summary=raw.summary,
        category=raw.category,
        subcategory=raw.subcategory,
        intent=raw.intent,
        sentiment=raw.sentiment,
        priority_suggestion=raw.priority_suggestion,
        entities=entities,
    )
    return interpretation, warnings


def _normalize_entities(raw: RawEntities, warnings: list[AnalysisWarning]) -> Entities:
    def dropped(field: str, value: object) -> None:  # matches Dropped
        warnings.append(
            AnalysisWarning(
                code=WarningCode.INVALID_ENTITY_DROPPED,
                message=f"Extracted {field} {value!r} is not in a valid format and was dropped.",
            )
        )

    return Entities(
        booking_reference=_canonical(
            "booking_reference",
            raw.booking_reference,
            _prepare_booking_reference,
            _BOOKING_REFERENCE,
            dropped,
        ),
        airport=_trimmed(raw.airport),
        car_park=_trimmed(raw.car_park),
        flight_time=_canonical(
            "flight_time", raw.flight_time, _prepare_flight_time, _FLIGHT_TIME, dropped
        ),
        flight_number=_canonical(
            "flight_number", raw.flight_number, _compact_upper, _FLIGHT_NUMBER, dropped
        ),
        licence_plate=_licence_plate(raw.licence_plate),
        dates=_dates(raw, dropped),
        amounts=_amounts(raw, dropped),
    )


def _canonical(
    field: str,
    value: str | None,
    prepare: Callable[[str], str],
    canonical: TypeAdapter[str],
    dropped: Dropped,
) -> str | None:
    """Cleans a value, then accepts it only if it meets the canonical format."""
    text = _trimmed(value)
    if text is None:
        return None
    try:
        return canonical.validate_python(prepare(text))
    except ValidationError:
        dropped(field, value)
        return None


def _trimmed(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return value.strip()


def _compact_upper(text: str) -> str:
    return re.sub(r"\s+", "", text).upper()


def canonical_booking_reference(text: str) -> str | None:
    """`text` as a canonical booking reference ("pf48213" -> "PF-48213"), or None if it isn't
    one. The same rule entity normalisation applies to extracted references."""
    try:
        return _BOOKING_REFERENCE.validate_python(_prepare_booking_reference(text.strip()))
    except ValidationError:
        return None


def _prepare_booking_reference(text: str) -> str:
    # "pf48213" / "PF 48213" -> "PF-48213"
    return re.sub(r"^PF(?=[0-9])", "PF-", _compact_upper(text))


def _prepare_flight_time(text: str) -> str:
    # "9:05" -> "09:05"
    return re.sub(r"^([0-9]):", r"0\1:", text)


def _licence_plate(value: str | None) -> str | None:
    if value is None:
        return None
    plate = re.sub(r"[\s-]+", "", value).upper()
    return plate or None


def _dates(raw: RawEntities, dropped: Dropped) -> list[DateEntity]:
    result: list[DateEntity] = []
    for item in raw.dates:
        value = item.value.strip()
        try:
            if not _ISO_DATE.fullmatch(value):
                raise ValueError(value)
            result.append(DateEntity(value=date.fromisoformat(value), role=DateRole(item.role)))
        except ValueError:
            dropped("date", item.model_dump())
    return result


def _amounts(raw: RawEntities, dropped: Dropped) -> list[AmountEntity]:
    result: list[AmountEntity] = []
    for item in raw.amounts:
        try:
            value = Decimal(item.value.strip())
            if not value.is_finite():
                raise InvalidOperation
            result.append(
                AmountEntity(value=format(value, "f"), currency=item.currency.strip().upper())
            )
        except (InvalidOperation, ValidationError):
            dropped("amount", item.model_dump())
    return result
