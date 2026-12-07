"""Keyword baseline: deterministic, contract-valid, explainable, and honestly limited."""

from pathlib import Path

import pytest

from supportpilot.domain.interpretation import parse_provider_output
from supportpilot.domain.models import TicketText
from supportpilot.domain.ports import InterpretationProvider
from supportpilot.evaluation.baseline import (
    BASELINE_MODEL,
    BASELINE_RULES_VERSION,
    KeywordBaselineProvider,
)
from supportpilot.evaluation.dataset import load_dataset

DATASET = Path(__file__).resolve().parents[4] / "data" / "evaluation" / "development-v1.jsonl"
provider = KeywordBaselineProvider()


def classify(body: str, subject: str | None = None):
    return provider.interpret(TicketText(subject=subject, body=body)).interpretation


def test_implements_the_provider_interface() -> None:
    implementation: InterpretationProvider = provider
    result = implementation.interpret(TicketText(body="hello?"))
    assert result.model == BASELINE_MODEL
    assert result.prompt_version == BASELINE_RULES_VERSION


def test_is_deterministic_across_the_dataset() -> None:
    for case in load_dataset(DATASET).cases:
        first = provider.interpret(case.ticket)
        second = KeywordBaselineProvider().interpret(case.ticket)
        assert first == second, case.case_id


def test_every_output_meets_the_provider_contract() -> None:
    for case in load_dataset(DATASET).cases:
        output = provider.interpret(case.ticket).interpretation.model_dump(mode="json")
        parse_provider_output(output)  # raises if the output breaks the contract


def test_summary_explains_the_rule_that_fired() -> None:
    interpretation = classify("I was charged twice for my booking.")
    assert interpretation.subcategory == "double_charge"
    assert "charged twice" in interpretation.summary


@pytest.mark.parametrize(
    ("body", "subcategory", "priority"),
    [
        ("My car is gone from the car park.", "vehicle_theft", "urgent"),
        ("The gate won't open and I'm at the entrance now.", "entry_refused", "urgent"),
        ("The gate code in my confirmation, does it work at night?", "entry_refused", "normal"),
        ("There is a new dent in my door.", "vehicle_damage", "high"),
        ("Please cancel my booking for tomorrow.", "cancel_request", "high"),
        ("Do you offer parking at Rotterdam?", "general_question", "low"),
        ("Click here for a free audit", "spam", "low"),
        ("hello?", "unclassifiable", "low"),
    ],
)
def test_rules_follow_the_taxonomy(body: str, subcategory: str, priority: str) -> None:
    interpretation = classify(body)
    assert interpretation.subcategory == subcategory
    assert interpretation.priority_suggestion.level == priority


def test_sentiment_never_raises_priority() -> None:
    interpretation = classify("I am FURIOUS!!! Where is my invoice?")
    assert interpretation.sentiment == "very_negative"
    assert interpretation.priority_suggestion.level == "low"


@pytest.mark.parametrize(
    ("body", "reference", "amounts"),
    [
        ("Booking PF-48213 please", "PF-48213", []),
        ("booking pf48213", "PF-48213", []),
        ("paid 64.50 EUR and €20", None, [("64.50", "EUR"), ("20", "EUR")]),
        ("PF-4821 is my booking", None, []),
    ],
)
def test_extracts_booking_references_and_euro_amounts(
    body: str, reference: str | None, amounts: list[tuple[str, str]]
) -> None:
    entities = classify(body).entities
    assert entities.booking_reference == reference
    assert [(a.value, a.currency) for a in entities.amounts] == amounts


# Known limitations (documented in the evaluation report). These tests pin the current,
# wrong behaviour on purpose: if one starts failing, the limitation note must be updated.


def test_limitation_paraphrase_is_missed() -> None:
    interpretation = classify("Nobody came to pick us up at the airport car park.")
    assert interpretation.subcategory != "shuttle_not_arrived"


def test_limitation_negation_is_ignored() -> None:
    interpretation = classify("I don't want to cancel, I want to move my dates.")
    assert interpretation.subcategory == "cancel_request"


def test_limitation_first_match_wins_over_meaning() -> None:
    interpretation = classify("The payment said failed but the money left my account.")
    assert interpretation.subcategory == "lost_property"


def test_limitation_other_languages_are_unclassifiable() -> None:
    assert classify("Mijn auto is gestolen!").subcategory == "unclassifiable"
