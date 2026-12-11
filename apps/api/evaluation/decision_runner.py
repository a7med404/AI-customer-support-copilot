"""Level A decision evaluation (docs/decision-evaluation.md, section 5.1).

Each case runs the real pipeline the API runs after the model: `investigate()` over services
built from the case's own `world`, then `decide()`. The interpretation is the case's gold
labels, so no provider is called; that is what Level A means (the rules and the data, assuming
the AI read the ticket correctly). The outcome holds what the pipeline produced and why, never
the expected labels: those stay in the dataset and are only compared in `decision_metrics`.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from bookings.fixtures import FixtureBookingLookup
from decision.decide import decide
from decision.models import RULES_VERSION, DecisionInput, DecisionThresholds
from decision.situation import derive
from evaluation.dataset import Dataset
from evaluation.decision_dataset import DecisionCase
from interpretation.models import Interpretation, PrioritySuggestion
from investigation.investigate import BusinessServices, InvestigationInput, investigate
from payments.fixtures import FixturePaymentLookup, FixtureRefundLookup
from policies.library import PolicyLibrary

LEVEL_A = "A"
GOLD_SUMMARY = "Gold interpretation (Level A): the case's labels, no model."


@dataclass(frozen=True)
class CaseOutcome:
    """What the pipeline produced for one case. `error` is set, and everything else empty, when
    the pipeline raised: that is a failure to report, not a reason to stop the run."""

    case_id: str
    fact_status: dict[str, str]  # booking, payment, refund
    unknowns: tuple[str, ...]
    warnings: tuple[str, ...]  # warning codes
    inconsistencies: tuple[str, ...]  # investigation findings
    policy_version: str | None
    rules_fired: tuple[str, ...]  # in rule order
    rule_reasons: dict[str, str]
    rule_evidence: dict[str, list[dict[str, str]]]  # internal evidence, for triage
    ai_suggestion: str | None
    ai_counted_as: str | None
    final_priority: str | None
    next_action: str | None
    matched_row: str | None  # diagnostic only, never compared with a label
    next_action_reason: str | None
    situation: dict[str, Any]  # the derived situation, for triage
    error: str | None = None

    def as_json(self) -> dict[str, Any]:
        return dict(self.__dict__)


def gold_interpretation(case: DecisionCase) -> Interpretation:
    """The case's expected interpretation labels as a validated `Interpretation`."""
    labels = case.expected
    return Interpretation(
        summary=GOLD_SUMMARY,
        category=labels.category,
        subcategory=labels.subcategory,
        intent=labels.intent,
        sentiment=labels.sentiment,
        priority_suggestion=PrioritySuggestion(level=labels.priority, reason="Gold label."),
        entities=labels.entities,
    )


def case_services(case: DecisionCase) -> BusinessServices:
    """New mock services over this case's records only, with its simulated failures."""
    fixtures = case.fixtures()
    return BusinessServices(
        FixtureBookingLookup(fixtures),
        FixturePaymentLookup(fixtures),
        FixtureRefundLookup(fixtures),
    )


def run_case(
    case: DecisionCase, policies: PolicyLibrary, thresholds: DecisionThresholds
) -> CaseOutcome:
    received_at = case.request.received_at
    interpretation = gold_interpretation(case)
    try:
        found = investigate(
            InvestigationInput(
                ticket=case.ticket,
                request_reference=case.request.booking_reference,
                customer_email=case.request.customer_email,
                received_at=received_at,
                interpretation=interpretation,
            ),
            case_services(case),
            policies,
            now=lambda: received_at,  # provenance times from the case, not the clock
        )
        decision_input = DecisionInput(
            ticket=case.ticket,
            received_at=received_at,
            interpretation=interpretation,
            investigation=found,
        )
        decision = decide(decision_input, thresholds)
        # Diagnostics only: derive() is pure, so this is the situation decide() just used.
        situation = derive(decision_input, thresholds)
    except Exception as error:  # a crash is a finding about this case, not the end of the run
        return _crashed(case, error)

    facts = found.verified_facts
    priority = decision.priority
    return CaseOutcome(
        case_id=case.case_id,
        fact_status={
            "booking": facts.booking.status.value,
            "payment": facts.payment.status.value,
            "refund": facts.refund.status.value,
        },
        unknowns=tuple(facts.unknowns),
        warnings=tuple(w.code.value for w in found.warnings),
        inconsistencies=tuple(i.kind.value for i in found.inconsistencies),
        policy_version=found.policies.policy_version,
        rules_fired=tuple(r.rule_id.value for r in priority.rules_fired),
        rule_reasons={r.rule_id.value: r.reason for r in priority.rules_fired},
        rule_evidence={
            r.rule_id.value: [e.model_dump(mode="json") for e in r.evidence]
            for r in priority.rules_fired
        },
        ai_suggestion=priority.ai_suggestion.value,
        ai_counted_as=priority.ai_counted_as.value,
        final_priority=priority.final.value,
        next_action=decision.next_action.action.value,
        matched_row=decision.next_action.rule_id.value,
        next_action_reason=decision.next_action.reason,
        situation={
            "booking": situation.booking.value,
            "booking_status": situation.booking_status and situation.booking_status.value,
            "window": situation.window and situation.window.value,
            "reference_used": situation.reference_used
            and situation.reference_used.model_dump(mode="json"),
            "reference_unresolved": situation.reference_unresolved,
            "starts_within_r3_window": situation.starts_within_r3_window,
            "charges": situation.charges.value,
            "successful_charges": situation.successful_charges,
            "refund_comparison": situation.refund_comparison.value,
            "spam": situation.spam,
            "blocking": situation.blocking,
            "booking_related": situation.booking_related,
            "threat": situation.threat and situation.threat.sentence,
        },
    )


def _crashed(case: DecisionCase, error: Exception) -> CaseOutcome:
    return CaseOutcome(
        case_id=case.case_id,
        fact_status={},
        unknowns=(),
        warnings=(),
        inconsistencies=(),
        policy_version=None,
        rules_fired=(),
        rule_reasons={},
        rule_evidence={},
        ai_suggestion=None,
        ai_counted_as=None,
        final_priority=None,
        next_action=None,
        matched_row=None,
        next_action_reason=None,
        situation={},
        error=f"{type(error).__name__}: {error}",
    )


@dataclass(frozen=True)
class DecisionRun:
    dataset_name: str
    dataset_version: str
    level: str
    rules_version: str
    started_at: str
    outcomes: tuple[CaseOutcome, ...]


def evaluate_level_a(
    dataset: Dataset,
    policies: PolicyLibrary,
    thresholds: DecisionThresholds | None = None,
) -> DecisionRun:
    thresholds = thresholds or DecisionThresholds()
    cases = [case for case in dataset.cases if isinstance(case, DecisionCase)]
    if len(cases) != len(dataset.cases):
        raise ValueError("Level A needs a decision dataset (load_decision_dataset)")
    return DecisionRun(
        dataset_name=dataset.name,
        dataset_version=dataset.version,
        level=LEVEL_A,
        rules_version=RULES_VERSION,
        started_at=datetime.now(UTC).isoformat(timespec="seconds"),
        outcomes=tuple(run_case(case, policies, thresholds) for case in cases),
    )
