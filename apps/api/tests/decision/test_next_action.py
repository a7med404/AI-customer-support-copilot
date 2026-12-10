"""The next-action table (docs/product/ticket-taxonomy.md#rows): NA-01 … NA-46, unresolved-
reference reasons RR-01 … RR-04, the R6 note, row evidence."""

import pytest

from core.taxonomy import Priority
from decision.decide import decide_situation
from decision.escalation import evaluate_rules
from decision.models import (
    ROW_ACTIONS,
    ROWS_BEFORE_LEGAL_THREAT,
    DecisionThresholds,
    NextAction,
    NextActionRuleId,
    RuleId,
)
from decision.next_action import ROWS, choose_next_action
from tests.support.decision import make_situation

T = DecisionThresholds()
R1, R2, R3, R4, R5, R6, R7 = list(RuleId)
ID = NextActionRuleId
THREAT = "I will sue you."


def choose(s):
    return choose_next_action(s, evaluate_rules(s, T))


# (id, subcategory, kwargs, expected row, expected rules fired)
CASES = [
    ("NA-01", "entry_refused", {"booking": "not_found_extracted"}, ID.BLOCKED_NO_REFERENCE, [R7]),
    ("NA-02", "shuttle_not_arrived", {"booking": "no_reference"}, ID.BLOCKED_NO_REFERENCE, [R7]),
    (
        "NA-03",
        "vehicle_not_ready",
        {"booking": "not_found_extracted"},
        ID.BLOCKED_NO_REFERENCE,
        [R7],
    ),
    ("NA-04", "entry_refused", {"booking": "service_down"}, ID.BLOCKED_SERVICE_DOWN, [R7]),
    ("NA-05", "entry_refused", {"booking": "confirmed_active"}, ID.BLOCKED_ACTIVE_BOOKING, [R1]),
    ("NA-06", "keys_issue", {"booking": "confirmed_active"}, ID.BLOCKED_ACTIVE_BOOKING, [R1]),
    (
        "NA-07",
        "cannot_find_car_park",
        {"booking": "confirmed_outside"},
        ID.BLOCKED_OUTSIDE_WINDOW,
        [],
    ),
    ("NA-08", "lost_property", {}, ID.LOST_PROPERTY, []),
    ("NA-09", "vehicle_theft", {}, ID.SAFETY_INCIDENT, [R2]),
    ("NA-10", "double_charge", {"payment": "double"}, ID.PAYMENT_OR_REFUND, [R4]),
    ("NA-11", "double_charge", {"booking": "no_reference"}, ID.BOOKING_NO_REFERENCE, []),
    ("NA-12", "change_dates", {"booking": "not_found_extracted"}, ID.BOOKING_NO_REFERENCE, []),
    ("NA-13", "refund_status", {"booking": "service_down"}, ID.BOOKING_SERVICE_DOWN, []),
    ("NA-14", "extra_charge_on_return", {}, ID.PAYMENT_OR_REFUND, []),
    ("NA-15", "refund_request", {"text": THREAT}, ID.LEGAL_THREAT, [R6]),
    ("NA-16", "general_question", {"booking": "no_reference"}, ID.DEFAULT, []),
    ("NA-17", "vehicle_not_ready", {"booking": "service_down"}, ID.BLOCKED_SERVICE_DOWN, [R7]),
    ("NA-18", "double_charge", {"booking": "service_down"}, ID.BOOKING_SERVICE_DOWN, []),
    ("NA-19", "cancel_request", {"booking": "service_down"}, ID.BOOKING_SERVICE_DOWN, []),
    ("NA-20", "lost_property", {"booking": "service_down"}, ID.LOST_PROPERTY, []),
    (
        "NA-21",
        "cannot_find_car_park",
        {"intent": "get_information", "booking": "no_reference"},
        ID.BLOCKED_NO_REFERENCE,
        [],
    ),
    (
        "NA-22",
        "shuttle_not_arrived",
        {"intent": "get_status", "booking": "no_reference"},
        ID.BLOCKED_NO_REFERENCE,
        [R7],
    ),
    ("NA-23", "double_charge", {"payment": "double_mismatch"}, ID.PAYMENT_OR_REFUND, []),
    ("NA-24", "double_charge", {"payment": "unavailable"}, ID.PAYMENT_OR_REFUND, []),
    ("NA-25", "invoice_request", {}, ID.DEFAULT, []),
    (
        "NA-26",
        "entry_refused",
        {"booking": "confirmed_active", "text": THREAT},
        ID.BLOCKED_ACTIVE_BOOKING,
        [R1, R6],
    ),
    (
        "NA-27",
        "entry_refused",
        {"booking": "not_found_extracted", "text": THREAT},
        ID.BLOCKED_NO_REFERENCE,
        [R6, R7],
    ),
    (
        "NA-28",
        "vehicle_not_ready",
        {"booking": "service_down", "text": THREAT},
        ID.BLOCKED_SERVICE_DOWN,
        [R6, R7],
    ),
    ("NA-29", "vehicle_theft", {"text": THREAT}, ID.SAFETY_INCIDENT, [R2, R6]),
    ("NA-30", "vehicle_damage", {"text": THREAT}, ID.SAFETY_INCIDENT, [R5, R6]),
    ("NA-31", "spam", {"text": "We will take legal action."}, ID.SPAM, []),
    ("NA-32", "feedback", {"text": "I have contacted my solicitor."}, ID.LEGAL_THREAT, [R6]),
    ("NA-33", "feedback", {}, ID.FEEDBACK, []),
    ("NA-34", "entry_refused", {"booking": "cancelled"}, ID.BLOCKED_BOOKING_NOT_USABLE, []),
    ("NA-35", "shuttle_not_arrived", {"booking": "pending"}, ID.BLOCKED_BOOKING_NOT_USABLE, []),
    ("NA-36", "vehicle_not_ready", {"booking": "completed"}, ID.BLOCKED_BOOKING_NOT_USABLE, []),
    (
        "NA-37",
        "entry_refused",
        {"booking": "cancelled", "text": THREAT},
        ID.BLOCKED_BOOKING_NOT_USABLE,
        [R6],
    ),
    (
        "NA-38",
        "cannot_find_car_park",
        {"booking": "confirmed_outside", "text": THREAT},
        ID.LEGAL_THREAT,
        [R6],
    ),
    ("NA-39", "lost_property", {"text": THREAT}, ID.LEGAL_THREAT, [R6]),
    ("NA-40", "double_charge", {"payment": "unavailable", "text": THREAT}, ID.LEGAL_THREAT, [R6]),
    ("NA-41", "vehicle_theft", {"intent": "get_information"}, ID.SAFETY_INCIDENT, []),
    (
        "NA-42",
        "entry_refused",
        {"booking": "confirmed_unknown"},
        ID.BLOCKED_BOOKING_TIMES_UNKNOWN,
        [R7],
    ),
    (
        "NA-43",
        "vehicle_not_ready",
        {"booking": "confirmed_unknown", "text": THREAT},
        ID.BLOCKED_BOOKING_TIMES_UNKNOWN,
        [R6, R7],
    ),
    (
        "NA-46",
        "feedback",
        {"text": "If you don't apologise, I will take legal action."},
        ID.LEGAL_THREAT,
        [R6],
    ),
]
# NA-44 and NA-45 (the exact 3 h boundary) run end to end in test_decide.py.


@pytest.mark.parametrize(
    ("case_id", "subcategory", "kwargs", "row", "rules"), CASES, ids=[c[0] for c in CASES]
)
def test_next_action_cases(case_id, subcategory, kwargs, row, rules) -> None:
    s = make_situation(subcategory, **kwargs)
    fired = evaluate_rules(s, T)
    chosen = choose_next_action(s, fired)

    assert [r.rule_id for r in fired] == rules, case_id
    assert (chosen.rule_id, chosen.action) == (row, ROW_ACTIONS[row]), case_id
    assert chosen.r6_noted is (R6 in rules and row in ROWS_BEFORE_LEGAL_THREAT), case_id


# The table


def test_rows_follow_the_taxonomy_order_and_every_action_is_reachable() -> None:
    assert [row.rule_id for row in ROWS] == list(NextActionRuleId)
    situations = [make_situation(sub, **kw) for _, sub, kw, _, _ in CASES]
    situations.append(make_situation("unclassifiable"))  # the only row with no NA case
    reached = {choose(s).action for s in situations}
    assert reached == set(NextAction)
    assert choose(make_situation("unclassifiable")).rule_id == ID.UNCLEAR


def test_the_default_row_always_matches() -> None:
    assert choose(make_situation("general_question")).rule_id == ID.DEFAULT


# Reasons for an unresolved reference (RR-01 … RR-04), on both rows

RR = [
    (
        "RR-01",
        "no_reference",
        "No booking reference was given. Ask the customer for their booking reference.",
    ),
    (
        "RR-02",
        "malformed",
        "The booking reference given isn't valid: booking references are PF- followed by 5 digits. "
        "Ask the customer for the correct one.",
    ),
    (
        "RR-03",
        "not_found_extracted",
        "Booking reference PF-11111, from the customer's message, doesn't match any booking. "
        "Ask the customer to check it and send the correct one.",
    ),
    (
        "RR-04",
        "not_found_request",
        "Booking reference PF-11111, entered with the ticket, doesn't match any booking. "
        "Check the entry against the customer's message before contacting the customer.",
    ),
]


@pytest.mark.parametrize(("case_id", "booking", "reason"), RR, ids=[c[0] for c in RR])
def test_unresolved_reference_reasons(case_id: str, booking: str, reason: str) -> None:
    blocked = choose(make_situation("entry_refused", booking=booking))
    generic = choose(make_situation("refund_status", booking=booking))

    assert blocked.rule_id == ID.BLOCKED_NO_REFERENCE
    assert blocked.reason == reason + " Once the booking is verified, contact the operator."
    assert (generic.rule_id, generic.reason) == (ID.BOOKING_NO_REFERENCE, reason)
    assert "typo" not in reason  # reasons don't guess at a cause


# The R6 note


def test_the_r6_note_is_added_to_rows_before_legal_threat_only() -> None:
    noted = choose(make_situation("entry_refused", booking="confirmed_active", text=THREAT))
    assert noted.r6_noted
    assert noted.reason.endswith(
        ' Potential legal or chargeback threat also detected ("I will sue you."): '
        "inform the team lead."
    )

    escalated = choose(make_situation("lost_property", text=THREAT))
    assert escalated.rule_id == ID.LEGAL_THREAT and not escalated.r6_noted
    assert escalated.reason == 'Potential legal or chargeback threat: "I will sue you."'


def test_row_6_names_the_booking_status() -> None:
    chosen = choose(make_situation("entry_refused", booking="cancelled"))
    assert chosen.reason.startswith("The booking is cancelled, not confirmed")


# Row evidence: the facts that made the row match; policy passages only on answer rows


def test_unresolved_reference_rows_cite_the_lookup_and_the_reference() -> None:
    chosen = choose(make_situation("entry_refused", booking="not_found_request"))
    evidence = {(e.kind, e.path): e.value for e in chosen.evidence}
    assert evidence[("lookup", "verified_facts.booking.status")] == "not_found"
    assert (
        evidence[("request", "verified_facts.booking_reference_used")] == "PF-11111 (request_field)"
    )


def test_operator_rows_cite_the_booking_and_its_operator() -> None:
    chosen = choose(make_situation("entry_refused", booking="confirmed_active"))
    evidence = {e.path: e.value for e in chosen.evidence}
    assert evidence["verified_facts.booking.data.car_park.operator"] == "Polder Parking BV"


@pytest.mark.parametrize(
    ("subcategory", "kwargs", "row"),
    [
        ("cannot_find_car_park", {"booking": "confirmed_outside"}, ID.BLOCKED_OUTSIDE_WINDOW),
        ("general_question", {}, ID.DEFAULT),
    ],
)
def test_answer_rows_cite_retrieved_policy_passages(subcategory, kwargs, row) -> None:
    passages = ("arrival#directions", "shuttle-service#delays")
    chosen = choose(make_situation(subcategory, policies=passages, **kwargs))
    assert chosen.rule_id == row
    policy = [e for e in chosen.evidence if e.kind == "policy"]
    assert [e.value for e in policy] == list(passages)
    assert all(e.path.startswith("policies.") for e in policy)  # never under verified_facts

    without = choose(make_situation(subcategory, **kwargs))
    assert [e for e in without.evidence if e.kind == "policy"] == []


def test_only_answer_rows_cite_policies() -> None:
    passages = ("payments#double-charges",)
    for subcategory, kwargs in [
        ("double_charge", {"payment": "double"}),
        ("entry_refused", {"booking": "confirmed_active"}),
        ("lost_property", {}),
    ]:
        chosen = choose(make_situation(subcategory, policies=passages, **kwargs))
        assert [e for e in chosen.evidence if e.kind == "policy"] == [], subcategory


def test_spam_is_low_and_no_action() -> None:
    decision = decide_situation(make_situation("spam", text=THREAT), Priority.URGENT, T)
    assert (decision.next_action.action, decision.priority.final) == (
        NextAction.NO_ACTION_NEEDED,
        Priority.LOW,
    )
