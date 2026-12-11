"""Decision evaluation datasets (docs/decision-evaluation.md, section 3.1).

A decision case is an interpretation case plus what the decision engine needs and what it
should produce: the case's own business records (`world`, in the mock services' own schemas),
the expected fact statuses, rules fired, final priority and next action, and who labelled it
and why. Labels are written by a person before the engine runs on the case; nothing here reads
the engine. The table row the engine matches is deliberately not labelled.
"""

from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from bookings.fixtures import (
    BusinessData,
    BusinessFixtureError,
    BusinessFixtures,
    build_business_fixtures,
)
from core.taxonomy import Priority
from decision.models import NextAction, RuleId
from evaluation.dataset import Dataset, EvaluationCase, ExpectedLabels, load_dataset
from interpretation.models import Entities
from investigation.models import FactStatus

# Tags are `group` or `group:value`, so results can be broken down by slice (section 3.2).
TAG_GROUPS = frozenset(
    {
        "rule",  # rule:R4, a rule the case expects to fire
        "near_miss",  # near_miss:R4, one condition short of the rule
        "no_rule",
        "combo",  # more than one rule expected
        "fact",  # fact:booking_not_found, fact:payment_unavailable, fact:inconsistent_times
        "window",  # window:active, window:boundary_start, window:unknown
        "spam",
        "claim",  # claim:differs, a customer claim the records contradict
        "ai_priority",  # ai_priority:input, the AI priority is set to exercise a rule (see note)
        "hard",  # hard:sarcasm, hard:multi_issue
    }
)
RULE_TAGS = {rule.value.split("_", 1)[0] for rule in RuleId}  # R1 … R7

OneLine = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\n]+$")
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExpectedFactStatus(_Model):
    booking: FactStatus
    payment: FactStatus
    refund: FactStatus


class ExpectedDecisionLabels(ExpectedLabels):
    """`priority` is the AI-suggested priority (as in the interpretation datasets);
    `final_priority` is the decision's."""

    entities: Entities = Entities()  # every entity the interpretation can carry
    fact_status: ExpectedFactStatus
    rules_fired: tuple[RuleId, ...]
    final_priority: Priority
    next_action: NextAction

    @model_validator(mode="after")
    def _rules_listed_once(self) -> Self:
        if len(set(self.rules_fired)) != len(self.rules_fired):
            raise ValueError("rules_fired lists a rule twice")
        return self


class DecisionCase(EvaluationCase):
    labeller: Annotated[str, Field(pattern=r"^labeller-[a-z]$")]  # a pseudonym, never a name
    world: BusinessData
    expected: ExpectedDecisionLabels
    rationale: OneLine  # the labeller's reason, written with the label
    judgement_differs: OneLine | None = None  # a policy disagreement (section 4.1)

    @model_validator(mode="after")
    def _valid_case(self) -> Self:
        for tag in self.tags:
            group, _, value = tag.partition(":")
            if group not in TAG_GROUPS:
                raise ValueError(f"tag '{tag}': unknown group '{group}'")
            if group in {"rule", "near_miss"} and value not in RULE_TAGS:
                raise ValueError(f"tag '{tag}': not a rule (R1 … R7)")
        try:
            build_business_fixtures(self.world)
        except BusinessFixtureError as error:
            raise ValueError(f"world: {error}") from error
        return self

    def fixtures(self) -> BusinessFixtures:
        """The case's records, indexed for the mock services."""
        return build_business_fixtures(self.world)

    def duplicate_key(self) -> object:
        # The same text can be a different case in a different world or at a different time.
        return (*super().duplicate_key(), self.request.received_at, self.world.model_dump_json())


def load_decision_dataset(path: Path) -> Dataset:
    return load_dataset(path, DecisionCase)
