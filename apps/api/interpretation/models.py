"""Domain models for ticket interpretation.

Two shapes, matching the documented validation split (docs/architecture/grounding.md):

- `RawInterpretation` is what a provider must return. Its shape and labels are strict: a wrong
  label, a subcategory outside its category, a missing or extra field fails the whole output.
- `Interpretation` is the normalised result. Entities are cleaned to the canonical formats in
  docs/product/ticket-taxonomy.md; an entity that can't be normalised is dropped with a warning
  instead of failing the whole interpretation (see `interpretation.output_validation`).

How the schema handles extracted information:

- **Not mentioned.** A provider must include every entity key, using `null` (or `[]` for
  lists) when the ticket doesn't mention it. In `Interpretation`, `None`/`[]` means "not
  mentioned, or not usable". Nothing is guessed or filled in.
- **Malformed.** A value that can't be normalised to its canonical format is dropped (set to
  `None`, or removed from its list) with an `invalid_entity_dropped` warning.
- **Uncertain.** The contract has no confidence fields, so the schema can't express "probably".
  A provider must return `null` rather than guess.

Customer claims vs verified facts: everything here is what the customer wrote, as read by the
AI. Entities are claims (a booking reference is the one the customer typed, not one that
exists). The schema has no field for verified booking, payment or refund information, and
unknown fields are rejected, so a fact can't be smuggled in. Verified facts come only from
business lookups, in a separate model (Milestone 3).
"""

from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)

from core.taxonomy import (
    SUBCATEGORIES,
    Category,
    DateRole,
    Intent,
    Priority,
    Sentiment,
    Subcategory,
)
from core.value_types import BookingReference, CurrencyCode, DecimalString

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


# Canonical entity formats (docs/product/ticket-taxonomy.md#entities-canonical-list).
# This is their only definition: normalisation validates its output against these types.
# [0-9] rather than \d, which also matches non-ASCII digits.


def _check_trimmed(value: str) -> str:
    if not value or value != value.strip():
        raise ValueError("must be non-empty with no surrounding whitespace")
    return value


def _check_licence_plate(value: str) -> str:
    if not value or value != value.upper() or any(c.isspace() or c == "-" for c in value):
        raise ValueError("must be upper-case with no spaces or hyphens")
    return value


FlightTime = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
FlightNumber = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{2}[0-9]{1,4}$")]
LicencePlate = Annotated[str, AfterValidator(_check_licence_plate)]
TrimmedText = Annotated[str, AfterValidator(_check_trimmed)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TicketText(_Model):
    """The only ticket data an interpretation provider sees: no email, no business data."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    subject: str | None = None
    body: NonEmptyText


class PrioritySuggestion(_Model):
    level: Priority
    reason: NonEmptyText


# Provider output (strict shape, entity values as free text)


class RawDateEntity(_Model):
    value: str
    role: str


class RawAmountEntity(_Model):
    value: str
    currency: str


class RawEntities(_Model):
    booking_reference: str | None
    airport: str | None
    car_park: str | None
    flight_time: str | None
    flight_number: str | None
    licence_plate: str | None
    dates: list[RawDateEntity]
    amounts: list[RawAmountEntity]


class _Labels(_Model):
    summary: NonEmptyText
    category: Category
    subcategory: Subcategory
    intent: Intent
    sentiment: Sentiment
    priority_suggestion: PrioritySuggestion

    @model_validator(mode="after")
    def _subcategory_belongs_to_category(self) -> Self:
        if self.subcategory not in SUBCATEGORIES[self.category]:
            raise ValueError(
                f"subcategory '{self.subcategory}' does not belong to category '{self.category}'"
            )
        return self


class RawInterpretation(_Labels):
    """The output contract every interpretation provider must meet."""

    entities: RawEntities


# Normalised interpretation


class DateEntity(_Model):
    value: date
    role: DateRole


class AmountEntity(_Model):
    value: DecimalString  # e.g. "64.50"
    currency: CurrencyCode  # ISO 4217 format, e.g. "EUR"


class Entities(_Model):
    """Normalised entities. `None` / `[]` = not mentioned or not usable."""

    booking_reference: BookingReference | None = None
    airport: TrimmedText | None = None
    car_park: TrimmedText | None = None
    flight_time: FlightTime | None = None
    flight_number: FlightNumber | None = None
    licence_plate: LicencePlate | None = None
    dates: list[DateEntity] = []
    amounts: list[AmountEntity] = []


class Interpretation(_Labels):
    """A validated, normalised interpretation, ready for the analysis response."""

    entities: Entities


class WarningCode(StrEnum):
    """Warning codes from the analyze contract (docs/api/tickets-analyze.md#warnings)."""

    BOOKING_CUSTOMER_MISMATCH = "booking_customer_mismatch"
    BOOKING_REFERENCE_CONFLICT = "booking_reference_conflict"
    INVALID_ENTITY_DROPPED = "invalid_entity_dropped"
    POSSIBLE_PROMPT_INJECTION = "possible_prompt_injection"
    BUSINESS_SERVICE_UNAVAILABLE = "business_service_unavailable"
    LOW_RETRIEVAL_RELEVANCE = "low_retrieval_relevance"
    MULTIPLE_BOOKING_REFERENCES = "multiple_booking_references"
    CLAIM_DIFFERS_FROM_RECORDS = "claim_differs_from_records"
    BUSINESS_DATA_INCONSISTENT = "business_data_inconsistent"
    POLICY_RETRIEVAL_UNAVAILABLE = "policy_retrieval_unavailable"


class AnalysisWarning(_Model):
    code: WarningCode
    message: str
