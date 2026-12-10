"""Decision models (docs/architecture/decision-engine.md, section 3). No I/O.

Everything here is internal. The API's `decision` section is a separate schema that copies only
the contract's fields (docs/api/tickets-analyze.md#decision): priority (`final`,
`ai_suggestion`, `rules_fired` with `rule_id`, `raised_to`, `reason`), next action (`action`,
`rule_id`, `reason`) and `rules_version`. `ai_counted_as`, `r6_noted` and every `evidence`
stay internal: stored, tested and used by evaluation.

The validators check the decision's own consistency (ADR 0019, 0020), so an incoherent
decision can't be built: for example a final priority that isn't the highest of its inputs, or
an `urgent` that no urgent rule produced.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

from core.taxonomy import Priority
from interpretation.models import Interpretation, TicketText
from investigation.models import Investigation

RULES_VERSION = "1"
"""Version of the rules, the R6 matcher and the next-action table (`meta.rules_version`)."""

PRIORITY_RANK: dict[Priority, int] = {
    Priority.LOW: 0,
    Priority.NORMAL: 1,
    Priority.HIGH: 2,
    Priority.URGENT: 3,
}


def highest(*levels: Priority) -> Priority:
    return max(levels, key=PRIORITY_RANK.__getitem__)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Identifiers (docs/product/ticket-taxonomy.md)


class NextAction(StrEnum):
    """The contract's next-action enum (docs/api/tickets-analyze.md). No other values."""

    NO_ACTION_NEEDED = "no_action_needed"
    ESCALATE_TO_TEAM_LEAD = "escalate_to_team_lead"
    FORWARD_TO_CLAIMS = "forward_to_claims"
    REQUEST_BOOKING_REFERENCE = "request_booking_reference"
    CHECK_BOOKING_MANUALLY = "check_booking_manually"
    CONTACT_CAR_PARK_OPERATOR = "contact_car_park_operator"
    FORWARD_TO_FINANCE = "forward_to_finance"
    REQUEST_MORE_DETAILS = "request_more_details"
    REPLY_WITH_INFORMATION = "reply_with_information"


class RuleId(StrEnum):
    """The escalation rules, in evaluation-report order."""

    R1_ACTIVE_BOOKING_BLOCKED = "R1_active_booking_blocked"
    R2_REPORTED_VEHICLE_THEFT = "R2_reported_vehicle_theft"
    R3_IMMINENT_TRAVEL = "R3_imminent_travel"
    R4_DUPLICATE_CHARGE_CONFIRMED = "R4_duplicate_charge_confirmed"
    R5_VEHICLE_DAMAGE_OR_BREAK_IN = "R5_vehicle_damage_or_break_in"
    R6_LEGAL_OR_CHARGEBACK_THREAT = "R6_legal_or_chargeback_threat"
    R7_UNVERIFIED_BOOKING_BLOCKED = "R7_unverified_booking_blocked"


RULE_LEVELS: dict[RuleId, Priority] = {
    RuleId.R1_ACTIVE_BOOKING_BLOCKED: Priority.URGENT,
    RuleId.R2_REPORTED_VEHICLE_THEFT: Priority.URGENT,
    RuleId.R3_IMMINENT_TRAVEL: Priority.HIGH,
    RuleId.R4_DUPLICATE_CHARGE_CONFIRMED: Priority.HIGH,
    RuleId.R5_VEHICLE_DAMAGE_OR_BREAK_IN: Priority.HIGH,
    RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT: Priority.HIGH,
    RuleId.R7_UNVERIFIED_BOOKING_BLOCKED: Priority.HIGH,
}
"""What each rule raises to. Only R1 and R2 reach `urgent` (ADR 0019)."""


class NextActionRuleId(StrEnum):
    """The next-action table's stable row IDs, in table order (first match wins)."""

    SPAM = "spam"
    SAFETY_INCIDENT = "safety_incident"
    BLOCKED_NO_REFERENCE = "blocked_no_reference"
    BLOCKED_SERVICE_DOWN = "blocked_service_down"
    BLOCKED_ACTIVE_BOOKING = "blocked_active_booking"
    BLOCKED_BOOKING_NOT_USABLE = "blocked_booking_not_usable"
    BLOCKED_BOOKING_TIMES_UNKNOWN = "blocked_booking_times_unknown"
    LEGAL_THREAT = "legal_threat"
    FEEDBACK = "feedback"
    BLOCKED_OUTSIDE_WINDOW = "blocked_outside_window"
    LOST_PROPERTY = "lost_property"
    BOOKING_NO_REFERENCE = "booking_no_reference"
    BOOKING_SERVICE_DOWN = "booking_service_down"
    PAYMENT_OR_REFUND = "payment_or_refund"
    UNCLEAR = "unclear"
    DEFAULT = "default"


R = NextActionRuleId
A = NextAction
ROW_ACTIONS: dict[NextActionRuleId, NextAction] = {
    R.SPAM: A.NO_ACTION_NEEDED,
    R.SAFETY_INCIDENT: A.FORWARD_TO_CLAIMS,
    R.BLOCKED_NO_REFERENCE: A.REQUEST_BOOKING_REFERENCE,
    R.BLOCKED_SERVICE_DOWN: A.CHECK_BOOKING_MANUALLY,
    R.BLOCKED_ACTIVE_BOOKING: A.CONTACT_CAR_PARK_OPERATOR,
    R.BLOCKED_BOOKING_NOT_USABLE: A.CONTACT_CAR_PARK_OPERATOR,
    R.BLOCKED_BOOKING_TIMES_UNKNOWN: A.CONTACT_CAR_PARK_OPERATOR,
    R.LEGAL_THREAT: A.ESCALATE_TO_TEAM_LEAD,
    R.FEEDBACK: A.NO_ACTION_NEEDED,
    R.BLOCKED_OUTSIDE_WINDOW: A.REPLY_WITH_INFORMATION,
    R.LOST_PROPERTY: A.CONTACT_CAR_PARK_OPERATOR,
    R.BOOKING_NO_REFERENCE: A.REQUEST_BOOKING_REFERENCE,
    R.BOOKING_SERVICE_DOWN: A.CHECK_BOOKING_MANUALLY,
    R.PAYMENT_OR_REFUND: A.FORWARD_TO_FINANCE,
    R.UNCLEAR: A.REQUEST_MORE_DETAILS,
    R.DEFAULT: A.REPLY_WITH_INFORMATION,
}
"""The action each row returns (docs/product/ticket-taxonomy.md#rows)."""

ROWS_BEFORE_LEGAL_THREAT: frozenset[NextActionRuleId] = frozenset(
    list(NextActionRuleId)[1 : list(NextActionRuleId).index(R.LEGAL_THREAT)]
)
"""Rows 2–7: when one of them wins and R6 fired, its reason carries the R6 note. Spam (row 1)
never has R6."""
del R, A


# Thresholds and input


@dataclass(frozen=True)
class DecisionThresholds:
    """The approved D1 thresholds (D9: configuration; defaults until evaluation tunes them)."""

    r1_before_start: timedelta = timedelta(hours=3)
    r1_after_end: timedelta = timedelta(hours=3)
    r3_ahead: timedelta = timedelta(hours=48)


@dataclass(frozen=True)
class DecisionInput:
    """Everything the rules may read. Built by the application from validated data only."""

    ticket: TicketText  # subject and body: read only by the R6 matcher
    received_at: datetime  # offset-aware (validated by the request schema)
    interpretation: Interpretation  # category, subcategory, intent, priority_suggestion
    investigation: Investigation  # verified facts and structured inconsistencies


# The decision


class Evidence(_Model):
    """Where a reason comes from. Internal: never returned by the API. The kind keeps trust
    levels apart:

    - `verified_fact`: data from a verified business record;
    - `lookup`: how a lookup ended (a fact's status or reason, such as `not_found` or
      `unavailable`); it describes what's known, not a fact about the booking;
    - `request`: what came with the ticket (its arrival time, a reference typed by the agent);
    - `ai_label`: the AI's reading of the customer's text (labels, an extracted reference);
    - `ticket_text`: the customer's own words;
    - `policy`: a policy passage ID: ParkFly's wording, never proof of a booking or payment;
    - `threshold`: a configured rule threshold;
    - `finding`: what investigation found when comparing records.
    """

    kind: Literal[
        "verified_fact",
        "lookup",
        "request",
        "ai_label",
        "ticket_text",
        "policy",
        "threshold",
        "finding",
    ]
    path: str  # e.g. "verified_facts.booking.data.starts_at"
    value: str  # e.g. "2026-12-06T07:00:00Z"


class FiredRule(_Model):
    rule_id: RuleId
    raised_to: Priority
    reason: str
    evidence: tuple[Evidence, ...]  # internal

    @model_validator(mode="after")
    def _level_matches_the_rule(self) -> Self:
        if self.raised_to != RULE_LEVELS[self.rule_id]:
            raise ValueError(f"{self.rule_id} raises to {RULE_LEVELS[self.rule_id]}")
        return self


class PriorityDecision(_Model):
    final: Priority
    ai_suggestion: Priority  # as the AI gave it
    ai_counted_as: Priority  # internal: at most high; low for spam
    rules_fired: tuple[FiredRule, ...]  # in rule order, R1 … R7

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        capped = min(self.ai_suggestion, Priority.HIGH, key=PRIORITY_RANK.__getitem__)
        if self.ai_counted_as not in (capped, Priority.LOW):
            # As given but at most high (ADR 0019), or low for spam (ADR 0020); nothing between.
            raise ValueError(
                f"an AI suggestion of {self.ai_suggestion} counts as {capped} (or low for spam)"
            )
        ids = [rule.rule_id for rule in self.rules_fired]
        if ids != sorted(set(ids), key=list(RuleId).index):
            raise ValueError("rules_fired lists each rule once, in rule order")
        expected = highest(self.ai_counted_as, *(rule.raised_to for rule in self.rules_fired))
        if self.final != expected:
            raise ValueError("final must be the highest of ai_counted_as and every raised_to")
        return self

    def fired(self, rule_id: RuleId) -> bool:
        return any(rule.rule_id == rule_id for rule in self.rules_fired)


class NextActionDecision(_Model):
    action: NextAction
    rule_id: NextActionRuleId  # the row that matched; in the API as an optional field
    reason: str
    r6_noted: bool  # internal: the reason ends with the R6 note
    evidence: tuple[Evidence, ...]  # internal

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.action != ROW_ACTIONS[self.rule_id]:
            raise ValueError(f"row {self.rule_id} returns {ROW_ACTIONS[self.rule_id]}")
        if self.r6_noted and self.rule_id not in ROWS_BEFORE_LEGAL_THREAT:
            raise ValueError("only rows before legal_threat carry the R6 note")
        return self


class Decision(_Model):
    source: Literal["rules"] = "rules"
    priority: PriorityDecision
    next_action: NextActionDecision
    rules_version: str = RULES_VERSION

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        r6 = self.priority.fired(RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT)
        row = self.next_action.rule_id
        if r6 and row != NextActionRuleId.LEGAL_THREAT and not self.next_action.r6_noted:
            raise ValueError("a fired R6 must be the action or noted in its reason")
        if not r6 and (row == NextActionRuleId.LEGAL_THREAT or self.next_action.r6_noted):
            raise ValueError("legal_threat and the R6 note need R6 to have fired")
        if row == NextActionRuleId.SPAM and (
            self.priority.rules_fired or self.priority.final != Priority.LOW
        ):
            raise ValueError("spam fires no rule and is always low")
        if self.priority.final == Priority.URGENT and not (
            self.priority.fired(RuleId.R1_ACTIVE_BOOKING_BLOCKED)
            or self.priority.fired(RuleId.R2_REPORTED_VEHICLE_THEFT)
        ):
            raise ValueError("only R1 and R2 make a ticket urgent")
        return self
