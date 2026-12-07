"""Request and response models for API v1 (docs/api/tickets-analyze.md, tickets-inbox.md).

The analyze request is one flat JSON object with seven fields, unknown fields rejected.
The response carries only the sections delivered so far; later sections are absent.
"""

import re
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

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

from supportpilot.domain.models import AnalysisWarning, Interpretation
from supportpilot.domain.taxonomy import Category, Priority, Subcategory
from supportpilot.domain.tickets import TicketStatus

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


# Response (Milestone 2: interpretation, warnings and meta)


class InterpretationSection(Interpretation):
    """The `interpretation` section: AI-generated, never treated as fact."""

    source: Literal["llm"] = "llm"


class LatencyMs(BaseModel):
    total: int
    llm: int


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int


class AnalysisMeta(BaseModel):
    model: str = Field(
        description='Model that produced the interpretation; "replay:<model>" in replay mode.'
    )
    prompt_version: str
    taxonomy_version: str
    latency_ms: LatencyMs
    usage: Usage | None = Field(
        description="Tokens of every model call for this analysis, retries included; null in "
        "replay mode."
    )
    estimated_cost_usd: str | None = Field(
        description="Decimal string, from the configured price of the model; null in replay "
        "mode and when no price is configured."
    )


class AnalyzeTicketResponse(BaseModel):
    """Body of a successful `POST /api/v1/tickets/analyze` (Milestone 2 sections)."""

    analysis_id: str
    external_id: str | None
    advisory: Literal[True] = True
    interpretation: InterpretationSection
    warnings: list[AnalysisWarning]
    meta: AnalysisMeta


# Stored tickets (docs/api/tickets-inbox.md)


class TicketResponse(BaseModel):
    """A stored ticket: one customer message as submitted, plus its latest analysis."""

    ticket_id: str
    external_id: str | None
    channel: Channel
    subject: str | None
    body: str
    customer_email: str
    received_at: datetime
    booking_reference: str | None
    created_at: datetime
    status: TicketStatus
    latest_analysis: AnalyzeTicketResponse | None = Field(
        description="The latest analysis, exactly as the analyze endpoint returns it; null "
        "while the ticket is new."
    )


class InboxPriority(BaseModel):
    level: Priority
    source: Literal["llm", "rules"] = Field(
        description="llm: the AI suggestion (Milestone 2). rules: the final priority after the "
        "escalation rules (from Milestone 3)."
    )


class InboxTicket(BaseModel):
    """One inbox row. Labels and priority are null while the ticket is new."""

    ticket_id: str
    external_id: str | None
    channel: Channel
    subject: str | None
    preview: str = Field(
        description="First 160 characters of the body, whitespace collapsed; … when longer."
    )
    customer_email: str
    received_at: datetime
    status: TicketStatus
    category: Category | None
    subcategory: Subcategory | None
    priority: InboxPriority | None


class InboxResponse(BaseModel):
    tickets: list[InboxTicket] = Field(
        description="In working order: new tickets first, then by priority, oldest first."
    )


# Errors (docs/api/tickets-analyze.md#errors)


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "validation_error"
    NO_REPLAY_RECORDING = "no_replay_recording"
    LLM_UNAVAILABLE = "llm_unavailable"
    LLM_INVALID_OUTPUT = "llm_invalid_output"
    INTERNAL_ERROR = "internal_error"
    TICKET_NOT_FOUND = "ticket_not_found"
    TICKET_STORE_FULL = "ticket_store_full"


class FieldError(BaseModel):
    field: str
    message: str


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str
    request_id: str
    fields: list[FieldError] | None = Field(
        default=None, description="Validation errors only: one entry per invalid request field."
    )


class ErrorResponse(BaseModel):
    error: ErrorDetail
