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

from core.taxonomy import Category, Priority, Subcategory
from decision.models import NextAction, NextActionRuleId, RuleId
from interpretation.models import AnalysisWarning, Interpretation
from investigation.models import ClaimCheck, PolicyStatus, VerifiedFacts
from tickets.models import TicketStatus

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
    policy_version: str | None = Field(
        default=None,
        description="Content hash of the policy documents searched; null when the policy "
        "library was unavailable.",
    )
    rules_version: str | None = Field(
        default=None,
        description="Version of the decision rules, the R6 matcher and the next-action table. "
        "Present on every analysis with a decision.",
    )


# Investigation sections (docs/api/tickets-analyze.md, docs/architecture/investigation.md)


class ClaimChecksSection(BaseModel):
    """What the ticket claims, compared with the verified records. Deterministic rules, not AI;
    context for the agent. Claims never become facts."""

    source: Literal["rules"] = "rules"
    checks: list[ClaimCheck]


class PolicyPassageSection(BaseModel):
    """One cited policy passage: ParkFly's wording, verbatim. Evidence, not a fact."""

    document_id: str = Field(description='The policy, e.g. "refunds".')
    title: str = Field(description="The policy's title.")
    passage_id: str = Field(description='The citation, e.g. "refunds#timelines".')
    text: str = Field(description="The passage, verbatim.")
    score: float = Field(description="Lexical relevance; only comparable within one response.")


class PoliciesSection(BaseModel):
    """Policy passages relevant to the ticket, best first."""

    source: Literal["policy_retrieval"] = "policy_retrieval"
    status: PolicyStatus = Field(
        description="retrieved (passages below), none_relevant (no passage above the relevance "
        "threshold) or unavailable (the policy library failed): only retrieved has passages."
    )
    passages: list[PolicyPassageSection] = Field(description="Up to 3, best first.")


# Decision section (docs/api/tickets-analyze.md#decision): only the contract's fields. The
# engine's evidence and other internals stay on the stored decision, never in the API.


class RuleFiredSection(BaseModel):
    rule_id: RuleId
    raised_to: Priority
    reason: str = Field(description="Why the rule fired: verified facts, reports and unknowns.")


class DecisionPrioritySection(BaseModel):
    final: Priority = Field(
        description="The highest of the AI suggestion (counted as at most high; low for spam) "
        "and every fired rule. Only R1 and R2 make a ticket urgent."
    )
    ai_suggestion: Priority = Field(description="The AI's suggested priority, as it gave it.")
    rules_fired: list[RuleFiredSection] = Field(description="Every rule that fired, R1 to R7.")


class NextActionSection(BaseModel):
    action: NextAction
    rule_id: NextActionRuleId | None = Field(
        default=None,
        description="The stable ID of the decision-table row that chose the action.",
    )
    reason: str


class DecisionSection(BaseModel):
    """Final priority and next action, from deterministic rules (no LLM)."""

    source: Literal["rules"] = "rules"
    priority: DecisionPrioritySection
    next_action: NextActionSection


class AnalyzeTicketResponse(BaseModel):
    """Body of a successful analysis: the AI's interpretation and the investigation of it.

    Each section states its source and trust level (docs/api/tickets-analyze.md#response-200-ok).
    The investigation sections are optional in the schema because the contract delivers them by
    milestone; every analysis now returns them."""

    analysis_id: str
    external_id: str | None
    advisory: Literal[True] = True
    interpretation: InterpretationSection
    verified_facts: VerifiedFacts | None = None
    claim_checks: ClaimChecksSection | None = None
    policies: PoliciesSection | None = None
    decision: DecisionSection | None = None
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
        description="rules: the final priority after the escalation rules (every analysed "
        "ticket from Milestone 3). llm: the AI suggestion (Milestone 2 analyses only)."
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
