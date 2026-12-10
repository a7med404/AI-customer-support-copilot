"""The R6 threat matcher (docs/product/ticket-taxonomy.md#r6-matcher-test-cases). The cases are
read from the taxonomy's own table, so the document and the tests can't drift apart."""

import re
from pathlib import Path

import pytest

from decision.threats import SENTENCE_CAP, find_threat

TAXONOMY_FILE = Path(__file__).resolve().parents[4] / "docs" / "product" / "ticket-taxonomy.md"
TAXONOMY = TAXONOMY_FILE.read_text(encoding="utf-8")
CASES = [
    (case_id, re.search(r'"(.+)"', cell).group(1), expected == "Yes")
    for case_id, cell, expected in re.findall(
        r"^\| (R6-[PN]\d+) \| (.+?) \| (Yes|No) \|", TAXONOMY, re.M
    )
]
POSITIVE = [(i, text) for i, text, fires in CASES if fires]
NEGATIVE = [(i, text) for i, text, fires in CASES if not fires and i != "R6-N12"]


def test_the_taxonomy_table_was_read() -> None:
    assert (len(POSITIVE), len(NEGATIVE)) == (21, 15)  # R6-P01 … P21; R6-N01 … N16 minus N12


@pytest.mark.parametrize(("case_id", "text"), POSITIVE, ids=[i for i, _ in POSITIVE])
def test_threats_match(case_id: str, text: str) -> None:
    assert find_threat(None, text) is not None, case_id


@pytest.mark.parametrize(("case_id", "text"), NEGATIVE, ids=[i for i, _ in NEGATIVE])
def test_non_threats_do_not_match(case_id: str, text: str) -> None:
    assert find_threat(None, text) is None, case_id


def test_r6_n12_spam_text_matches_here_and_r6_itself_excludes_spam() -> None:
    # The matcher reads text only; "never for spam" is the rule's condition (the next task).
    assert find_threat(None, "Reply now or we will take legal action.") is not None


# Every phrase of the original D1 list is covered by a positive case

ORIGINAL_D1_PHRASES = {
    "chargeback": ["chargeback", "charge this back", "charge back"],
    "charge back": ["charge back", "charge this back"],
    "dispute the charge with my bank": ["disputed the charge", "dispute this payment"],
    "legal action": ["legal action"],
    "take legal steps": ["legal steps"],
    "lawyer": ["lawyer"],
    "solicitor": ["solicitor"],
    "attorney": ["attorney"],
    "sue": ["sue"],
    "small claims": ["small claims"],
    "court": ["court"],
    "consumer protection": ["consumer protection"],
    "trading standards": ["trading standards"],
}


@pytest.mark.parametrize("phrase", list(ORIGINAL_D1_PHRASES))
def test_every_original_phrase_has_a_positive_case(phrase: str) -> None:
    texts = [text.lower() for _, text in POSITIVE]
    assert any(form in text for text in texts for form in ORIGINAL_D1_PHRASES[phrase]), phrase


# What a match reports


def test_the_match_names_its_sentence_pattern_and_words() -> None:
    match = find_threat(None, "The barrier won't open. I will sue you if I miss my flight.")

    assert match is not None
    assert match.field == "body"
    assert match.sentence == "I will sue you if I miss my flight."  # original casing
    assert (match.pattern, match.phrase) == ("stated_intent", "i will sue")


@pytest.mark.parametrize(
    ("text", "pattern"),
    [
        ("I've already disputed the charge with my bank.", "past_action"),
        ("See you in court.", "set_phrase"),
        ("If you don't refund me, I will sue.", "stated_intent"),
    ],
)
def test_patterns_are_reported(text: str, pattern: str) -> None:
    match = find_threat(None, text)
    assert match is not None and match.pattern == pattern


def test_the_subject_is_searched_first() -> None:
    match = find_threat("I will file a chargeback", "Please look at my booking.")
    assert match is not None and match.field == "subject"


def test_a_long_sentence_is_capped() -> None:
    sentence = "I will take legal action " + "and tell everyone " * 20 + "about it."
    match = find_threat(None, sentence)
    assert match is not None
    assert len(match.sentence) == SENTENCE_CAP and match.sentence.endswith("…")


# Normalisation and sentence handling


@pytest.mark.parametrize(
    "text",
    [
        "I’ll sue you.",  # curly apostrophe
        "We’re going to take legal action.",
        "WE ARE GOING TO TAKE LEGAL ACTION.",  # case-insensitive
        "I will file a charge-back.",  # hyphenated spelling
        "The gate is broken\nI will sue you",  # a line break ends a sentence
        "Can you help? I will file a chargeback.",  # a question, then a threat
        "I   will    sue   you.",  # spacing
    ],
)
def test_normalisation(text: str) -> None:
    assert find_threat(None, text) is not None


@pytest.mark.parametrize(
    "text",
    [
        "Will you sue me?",  # question
        "I may sue you.",  # a modal isn't an intent
        "I'd sue you if I could.",  # 'd is a past auxiliary; "sue" isn't a past action
        "Suppose I filed a chargeback, would the booking be cancelled.",  # inside a condition
        "In case I take legal action, keep the receipts.",  # inside "in case"
        "We will not sue.",
        "I'm not going to take legal action.",
        "My solicitor says you're wrong.",  # counsel mentioned, no set phrase
        "Your website mentions small claims and trading standards.",
        "Sue will contact you about the court booking.",  # a name and a noun
        "",
    ],
)
def test_more_non_threats(text: str) -> None:
    assert find_threat(None, text) is None


@pytest.mark.parametrize(
    "text",
    [
        'Do I really need to say "I will sue you?"',  # closing straight quote after "?"
        "Do I really need to say \u201cI will sue you?\u201d",  # closing curly quote
        "Would you be happier if I said (I will sue you?)",  # closing bracket
        "Is the answer 'I will file a chargeback?'",
    ],
)
def test_a_question_ending_in_closing_quotes_or_brackets_is_still_a_question(text: str) -> None:
    assert find_threat(None, text) is None


def test_a_quoted_threat_that_isnt_a_question_still_counts() -> None:
    match = find_threat(None, 'I told your colleague: "I will sue you."')
    assert match is not None and match.pattern == "stated_intent"


def test_a_threat_before_a_condition_still_counts() -> None:
    # The condition starts after the threat: "if I miss my flight".
    assert find_threat(None, "I will take you to court if this happens again.") is not None


def test_a_missing_subject_is_fine() -> None:
    assert find_threat(None, "We have contacted our bank.") is None
    assert find_threat(None, "I've contacted my solicitor.") is not None
