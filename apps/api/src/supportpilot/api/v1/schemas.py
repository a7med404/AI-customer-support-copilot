"""Request and response models for API v1.

The analyze request follows `docs/api/tickets-analyze.md`: one flat JSON object with seven
fields, unknown fields rejected.
"""

import re
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)
from pydantic_core import PydanticCustomError

# [0-9] rather than \d: \d also matches non-ASCII digits such as "３".
_BOOKING_REFERENCE = re.compile(r"PF-[0-9]{5}")
_EXTERNAL_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class Channel(StrEnum):
    """Where the ticket came from."""

    EMAIL = "email"
    WEB_FORM = "web_form"
    CHAT = "chat"


def _check_booking_reference(value: str) -> str:
    if not _BOOKING_REFERENCE.fullmatch(value):
        raise PydanticCustomError("booking_reference_format", "Must be PF- followed by 5 digits.")
    return value


def _check_external_id(value: str) -> str:
    if not _EXTERNAL_ID.fullmatch(value):
        raise PydanticCustomError(
            "external_id_format",
            "Must be 1-64 characters: letters, digits, underscores or hyphens.",
        )
    return value


def _require_date_time_text(value: Any) -> Any:
    # Without this, Pydantic would accept a number and read it as a Unix timestamp.
    # The contract requires ISO 8601 text. datetime objects are allowed for in-process callers.
    if not isinstance(value, str | datetime):
        raise PydanticCustomError(
            "date_time_text_required",
            "Must be an ISO 8601 date-time string with a time zone offset.",
        )
    return value


def _require_time_zone(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise PydanticCustomError("time_zone_required", "Must include a time zone offset.")
    return value


class AnalyzeTicketRequest(BaseModel):
    """Body of `POST /api/v1/tickets/analyze`."""

    model_config = ConfigDict(extra="forbid")

    external_id: Annotated[str, AfterValidator(_check_external_id)] | None = Field(
        default=None,
        description="Caller's own ticket ID, echoed back for correlation.",
    )
    channel: Channel = Field(description="Where the ticket came from.")
    subject: Annotated[str, Field(max_length=200)] | None = Field(
        default=None,
        description="Ticket subject line.",
    )
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
    ] = Field(description="The customer's message, 1-5,000 characters after trimming.")
    customer_email: EmailStr = Field(
        description="Sender's email. Compared with the booking's email; never trusted as identity.",
    )
    received_at: Annotated[
        datetime,
        BeforeValidator(_require_date_time_text),
        AfterValidator(_require_time_zone),
    ] = Field(description="When the ticket arrived: ISO 8601 with a time zone offset.")
    booking_reference: Annotated[str, AfterValidator(_check_booking_reference)] | None = Field(
        default=None,
        description="Booking reference from a form field (PF- followed by 5 digits).",
    )
