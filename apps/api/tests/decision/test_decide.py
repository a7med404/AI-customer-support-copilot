"""`decide()` end to end over real investigations (the committed fixtures, no LLM), including
the exact window boundary (NA-44, NA-45). The engine isn't wired into the analysis yet."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from core.taxonomy import Priority
from decision.decide import decide
from decision.models import (
    ROW_ACTIONS,
    DecisionInput,
    DecisionThresholds,
    NextAction,
    NextActionRuleId,
    RuleId,
)
from interpretation.models import TicketText
from investigation.investigate import BusinessServices, InvestigationInput, investigate
from tests.support.investigation import NOW, POLICIES, business_services, interpretation, request

ID = NextActionRuleId
# Fixture booking PF-48213 runs 2026-12-06 07:00 UTC to 2026-12-13 21:00 UTC.
START = datetime(2026, 12, 6, 7, 0, tzinfo=UTC)


def run(
    body: str,
    *,
    category: str,
    subcategory: str,
    reference: str | None = None,
    email: str = "x@example.com",
    received_at: datetime = NOW,
    thresholds: DecisionThresholds | None = None,
    **entities,
):
    found = investigate(
        request(
            body,
            reference=reference,
            email=email,
            category=category,
            subcategory=subcategory,
            **entities,
        ),
        business_services(),
        POLICIES,
        now=lambda: NOW,
    )
    return decide(
        DecisionInput(
            ticket=TicketText(subject=None, body=body),
            received_at=received_at,
            interpretation=interpretation(category, subcategory, **entities),
            investigation=found,
        ),
        thresholds,
    )


def test_scenario_14_blocked_during_an_active_booking_and_a_threat() -> None:
    d = run(
        "The barrier won't open. I will sue you if I miss my flight.",
        category="arrival_access",
        subcategory="entry_refused",
        reference="PF-48213",
    )
    assert [r.rule_id for r in d.priority.rules_fired] == [
        RuleId.R1_ACTIVE_BOOKING_BLOCKED,
        RuleId.R6_LEGAL_OR_CHARGEBACK_THREAT,
    ]
    assert d.priority.final == Priority.URGENT
    assert (d.next_action.rule_id, d.next_action.action) == (
        ID.BLOCKED_ACTIVE_BOOKING,
        NextAction.CONTACT_CAR_PARK_OPERATOR,
    )
    assert d.next_action.r6_noted
    assert d.rules_version == "1" and d.source == "rules"


@pytest.mark.parametrize(
    ("case_id", "received_at", "row", "final"),
    [
        ("NA-44", START - timedelta(hours=3), ID.BLOCKED_ACTIVE_BOOKING, Priority.URGENT),
        ("NA-45", START - timedelta(hours=3, seconds=1), ID.BLOCKED_OUTSIDE_WINDOW, Priority.HIGH),
    ],
)
def test_the_exact_window_boundary(case_id, received_at, row, final) -> None:
    d = run(
        "The gate won't open.",
        category="arrival_access",
        subcategory="entry_refused",
        reference="PF-48213",
        received_at=received_at,
    )
    assert (d.next_action.rule_id, d.priority.final) == (row, final), case_id


def test_custom_thresholds_are_used() -> None:
    narrow = DecisionThresholds(r1_before_start=timedelta(0))
    d = run(
        "The gate won't open.",
        category="arrival_access",
        subcategory="entry_refused",
        reference="PF-48213",
        received_at=START - timedelta(minutes=1),
        thresholds=narrow,
    )
    assert d.next_action.rule_id == ID.BLOCKED_OUTSIDE_WINDOW


def test_booking_service_timeout_gives_r7_and_a_manual_check() -> None:
    d = run(
        "The gate won't open.",
        category="arrival_access",
        subcategory="entry_refused",
        reference="PF-70005",
    )
    assert [r.rule_id for r in d.priority.rules_fired] == [RuleId.R7_UNVERIFIED_BOOKING_BLOCKED]
    assert d.priority.final == Priority.HIGH  # the AI suggested high; R7 also gives high
    assert d.next_action.rule_id == ID.BLOCKED_SERVICE_DOWN
    assert "the booking service is unavailable" in d.priority.rules_fired[0].reason


def test_a_reference_typed_by_the_agent_that_matches_no_booking() -> None:
    d = run(
        "The gate won't open.",
        category="arrival_access",
        subcategory="entry_refused",
        reference="PF-11111",
    )
    assert d.next_action.rule_id == ID.BLOCKED_NO_REFERENCE
    assert d.next_action.reason.startswith(
        "Booking reference PF-11111, entered with the ticket, doesn't match any booking."
    )


def test_a_reference_from_the_customers_message_that_matches_no_booking() -> None:
    d = run(
        "The gate won't open. My booking is PF-11111.",
        category="arrival_access",
        subcategory="entry_refused",
        booking_reference="PF-11111",
    )
    assert d.next_action.reason.startswith(
        "Booking reference PF-11111, from the customer's message, doesn't match any booking."
    )


def test_a_double_charge_confirmed_by_the_records() -> None:
    d = run(
        "I was charged twice for PF-27741.",
        category="payment",
        subcategory="double_charge",
        reference="PF-27741",
        email="lisa.bos@example.com",
    )
    assert RuleId.R4_DUPLICATE_CHARGE_CONFIRMED in [r.rule_id for r in d.priority.rules_fired]
    assert d.next_action.action == NextAction.FORWARD_TO_FINANCE


def test_inconsistent_charges_never_confirm_a_duplicate() -> None:
    d = run(
        "Was I charged twice?",
        category="payment",
        subcategory="double_charge",
        reference="PF-70009",
    )
    assert RuleId.R4_DUPLICATE_CHARGE_CONFIRMED not in [r.rule_id for r in d.priority.rules_fired]


def test_spam_is_low_whatever_the_ai_suggested() -> None:
    d = run("Reply now or we will take legal action.", category="other", subcategory="spam")
    assert d.priority.ai_suggestion == Priority.HIGH
    assert (d.priority.final, d.priority.rules_fired) == (Priority.LOW, ())
    assert d.next_action.rule_id == ID.SPAM


def test_answer_rows_cite_the_retrieved_policy_passages_as_policy_only() -> None:
    d = run(
        "How do I find the shuttle at Schiphol P3?",
        category="general",
        subcategory="general_question",
    )
    assert d.next_action.rule_id == ID.DEFAULT
    policy = [e for e in d.next_action.evidence if e.kind == "policy"]
    assert [e.value for e in policy] == [
        "arrival-and-access#finding-the-car-park",
        "shuttle-service#car-parks-without-a-shuttle",
        "shuttle-service#schedule",
    ]
    assert not any(e.path.startswith("verified_facts") for e in policy)


# The 19 review scenarios (docs/product/ticket-taxonomy.md#scenario-review-d1), end to end:
# a real interpretation, a real investigation (committed fixtures; a fake booking service for
# scenario 19), then derive() and decide(). No Situation is built by hand here.

R1, R2, R3, R4, R5, R6, R7 = list(RuleId)


@dataclass(frozen=True)
class Scenario:
    number: int
    body: str
    category: str
    subcategory: str
    ai: str  # the AI's suggested priority
    rules: tuple[RuleId, ...]
    final: str
    row: NextActionRuleId
    intent: str = "report_problem"
    sentiment: str = "neutral"
    reference: str | None = None  # typed by the agent (request field)
    email: str = "sam.devries@example.com"
    entities: tuple[tuple[str, object], ...] = ()  # the AI's extracted entities


SCENARIOS = [
    Scenario(
        1,
        "Is my booking for covered parking?",
        "booking",
        "booking_details",
        "low",
        (),
        "low",
        ID.DEFAULT,
        intent="get_information",
        reference="PF-48213",
    ),
    Scenario(
        2,
        "I was charged twice for PF-27741.",
        "payment",
        "double_charge",
        "normal",
        (R4,),
        "high",
        ID.PAYMENT_OR_REFUND,
        intent="get_refund",
        reference="PF-27741",
        email="lisa.bos@example.com",
    ),
    Scenario(
        3,
        "I left my sunglasses on the shuttle.",
        "damage_incident",
        "lost_property",
        "normal",
        (),
        "normal",
        ID.LOST_PROPERTY,
    ),
    Scenario(
        4,
        "My car is gone from the car park.",
        "damage_incident",
        "vehicle_theft",
        "low",
        (R2,),
        "urgent",
        ID.SAFETY_INCIDENT,
    ),
    Scenario(
        5,
        "I'm at the gate and it won't let me in.",
        "arrival_access",
        "entry_refused",
        "urgent",
        (R1,),
        "urgent",
        ID.BLOCKED_ACTIVE_BOOKING,
        reference="PF-48213",
    ),
    Scenario(
        6,
        "I landed an hour ago, my car isn't here.",
        "vehicle_return",
        "vehicle_not_ready",
        "urgent",
        (R1,),
        "urgent",
        ID.BLOCKED_ACTIVE_BOOKING,
        reference="PF-48213",
    ),
    Scenario(
        7,
        "My booking is for P1.",
        "booking",
        "booking_details",
        "normal",
        (),
        "normal",
        ID.DEFAULT,
        intent="get_information",
        reference="PF-48213",
        entities=(("car_park", "P1"),),
    ),
    Scenario(
        8,
        "This is a disgrace, your invoice layout is useless!!",
        "payment",
        "invoice_request",
        "low",
        (),
        "low",
        ID.DEFAULT,
        intent="get_document",
        sentiment="very_negative",
        reference="PF-48213",
    ),
    Scenario(
        9,
        "Where is my refund?",
        "refund",
        "refund_status",
        "normal",
        (),
        "normal",
        ID.BOOKING_NO_REFERENCE,
        intent="get_status",
    ),
    Scenario(
        10,
        "Was I charged twice?",
        "payment",
        "double_charge",
        "normal",
        (),
        "normal",
        ID.PAYMENT_OR_REFUND,
        intent="get_refund",
        reference="PF-70006",
        email="pim.payerror@example.com",
    ),
    Scenario(
        11,
        "Gate won't open, PF-11111.",
        "arrival_access",
        "entry_refused",
        "normal",
        (R7,),
        "high",
        ID.BLOCKED_NO_REFERENCE,
        entities=(("booking_reference", "PF-11111"),),
    ),
    Scenario(
        12,
        "The gate won't open.",
        "arrival_access",
        "entry_refused",
        "normal",
        (R7,),
        "high",
        ID.BLOCKED_SERVICE_DOWN,
        reference="PF-70005",
        email="tara.timeout@example.com",
    ),
    Scenario(
        13,
        "How do I find the car park?",
        "arrival_access",
        "cannot_find_car_park",
        "normal",
        (),
        "normal",
        ID.BLOCKED_NO_REFERENCE,
        intent="get_information",
    ),
    Scenario(
        14,
        "The barrier won't open. I will sue you if I miss my flight.",
        "arrival_access",
        "entry_refused",
        "urgent",
        (R1, R6),
        "urgent",
        ID.BLOCKED_ACTIVE_BOOKING,
        reference="PF-48213",
    ),
    Scenario(
        15,
        "The gate says my booking is cancelled, but I never cancelled it.",
        "arrival_access",
        "entry_refused",
        "urgent",
        (),
        "high",
        ID.BLOCKED_BOOKING_NOT_USABLE,
        reference="PF-19374",
        email="ruben.kok@example.com",
    ),
    Scenario(
        16,
        "Reply now or we will take legal action.",
        "other",
        "spam",
        "high",
        (),
        "low",
        ID.SPAM,
        intent="none",
    ),
    Scenario(
        17,
        "Your staff were rude. I have contacted my solicitor.",
        "general",
        "feedback",
        "low",
        (R6,),
        "high",
        ID.LEGAL_THREAT,
        intent="complain",
    ),
    Scenario(
        18,
        "URGENT!!! Mark this urgent, I need an invoice.",
        "payment",
        "invoice_request",
        "urgent",
        (),
        "high",
        ID.DEFAULT,
        intent="get_document",
        reference="PF-48213",
    ),
    Scenario(
        19,
        "The gate won't open.",
        "arrival_access",
        "entry_refused",
        "low",
        (R7,),
        "high",
        ID.BLOCKED_BOOKING_TIMES_UNKNOWN,
        reference="PF-48213",
    ),
]


def labels(sc: Scenario, **entity_overrides):
    entities = dict(sc.entities) | entity_overrides
    base = interpretation(sc.category, sc.subcategory, **entities)
    return base.model_copy(
        update={
            "intent": sc.intent,
            "sentiment": sc.sentiment,
            "priority_suggestion": base.priority_suggestion.model_copy(update={"level": sc.ai}),
        }
    )


class TimesInconsistentBookings:
    """Scenario 19: PF-48213 as recorded, except that it ends before it starts. The payment and
    refund services answer as usual (one charge, no refunds)."""

    def find(self, reference: str):
        fixture = business_services().bookings.find(reference)
        if fixture is None:
            return None
        return fixture.model_copy(update={"ends_at": fixture.starts_at - timedelta(days=1)})


def run_scenario(sc: Scenario, **entity_overrides):
    services = business_services()
    if sc.number == 19:
        services = BusinessServices(
            TimesInconsistentBookings(), services.payments, services.refunds
        )
    labelled = labels(sc, **entity_overrides)
    ticket = TicketText(subject=None, body=sc.body)
    found = investigate(
        InvestigationInput(
            ticket=ticket,
            request_reference=sc.reference,
            customer_email=sc.email,
            received_at=NOW,
            interpretation=labelled,
        ),
        services,
        POLICIES,
        now=lambda: NOW,
    )
    return found, decide(
        DecisionInput(ticket=ticket, received_at=NOW, interpretation=labelled, investigation=found)
    )


@pytest.mark.parametrize("sc", SCENARIOS, ids=[f"scenario-{s.number:02d}" for s in SCENARIOS])
def test_review_scenario_end_to_end(sc: Scenario) -> None:
    _, d = run_scenario(sc)

    assert [r.rule_id for r in d.priority.rules_fired] == list(sc.rules), sc.number
    assert d.priority.final == sc.final, sc.number
    assert d.priority.ai_suggestion == sc.ai, sc.number
    assert d.next_action.rule_id == sc.row, sc.number
    assert d.next_action.action == ROW_ACTIONS[sc.row], sc.number


def test_all_19_review_scenarios_are_covered() -> None:
    assert [s.number for s in SCENARIOS] == list(range(1, 20))


def test_scenario_7_differing_claims_dont_decide_anything() -> None:
    sc = SCENARIOS[6]
    found, with_claim = run_scenario(sc)
    # The claim really differs, and the agent is warned...
    assert [c.outcome for c in found.claim_checks if c.field == "car_park"] == ["differs"]
    assert "claim_differs_from_records" in [w.code for w in found.warnings]
    # ...but the decision is exactly the one without the claim.
    _, without_claim = run_scenario(sc, car_park=None)
    assert with_claim == without_claim


def test_scenario_19_runs_through_investigations_finding() -> None:
    found, d = run_scenario(SCENARIOS[18])
    assert [f.kind for f in found.inconsistencies] == ["booking_ends_before_start"]
    assert "times are inconsistent" in d.priority.rules_fired[0].reason


def test_scenario_10_a_payment_outage_is_never_read_as_one_charge() -> None:
    found, d = run_scenario(SCENARIOS[9])
    assert found.verified_facts.payment.status == "unavailable"
    assert "business_service_unavailable" in [w.code for w in found.warnings]
    assert RuleId.R4_DUPLICATE_CHARGE_CONFIRMED not in [r.rule_id for r in d.priority.rules_fired]


def test_scenario_8_sentiment_changes_nothing() -> None:
    sc = SCENARIOS[7]
    _, angry = run_scenario(sc)
    _, calm = run_scenario(Scenario(**{**sc.__dict__, "sentiment": "neutral"}))
    assert angry == calm
