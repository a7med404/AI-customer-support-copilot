"""The policy library: loading the Markdown documents, and searching the committed ParkFly
policies in data/policies."""

import shutil
from datetime import date
from pathlib import Path

import pytest

from supportpilot.domain.ports import PolicyLibrary
from supportpilot.domain.taxonomy import Category
from supportpilot.integrations.policy_library import (
    InMemoryPolicyLibrary,
    PolicyLibraryError,
    load_policy_library,
    parse_policy,
    section_slug,
)

REPO = Path(__file__).resolve().parents[4]
POLICIES = REPO / "data" / "policies"
CONTRACT = REPO / "docs" / "api" / "tickets-analyze.md"

VALID = """---
id: refunds
title: Refunds
categories: refund, cancellation
version: 4
effective_date: 2026-03-01
---

## Timelines

Approved refunds are paid within 10 working days.

## Refund status

Agents check the refund record first.
It may take a while.
"""


@pytest.fixture(scope="module")
def library() -> InMemoryPolicyLibrary:
    return load_policy_library(POLICIES)


# Parsing


def test_parse_reads_header_and_sections() -> None:
    document = parse_policy("refunds", VALID)
    assert document.policy_id == "refunds"
    assert document.title == "Refunds"
    assert document.categories == (Category.REFUND, Category.CANCELLATION)
    assert document.version == "4"
    assert document.effective_date == date(2026, 3, 1)
    assert [(s.section_id, s.title) for s in document.sections] == [
        ("timelines", "Timelines"),
        ("refund-status", "Refund status"),
    ]
    assert document.sections[1].text == (
        "Agents check the refund record first.\nIt may take a while."
    )


def test_parse_accepts_windows_line_endings() -> None:
    assert parse_policy("refunds", VALID.replace("\n", "\r\n")) == parse_policy("refunds", VALID)


@pytest.mark.parametrize(
    ("heading", "slug"),
    [
        ("Timelines", "timelines"),
        ("Refund status", "refund-status"),
        ("Car parks without a shuttle", "car-parks-without-a-shuttle"),
        ("Changing dates or times", "changing-dates-or-times"),
        ("  Keys & codes!  ", "keys-codes"),
    ],
)
def test_section_slug(heading: str, slug: str) -> None:
    assert section_slug(heading) == slug


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (VALID.replace("---\nid", "id", 1), "must start with a '---' header"),
        (VALID.replace("---\n\n## Timelines", "\n## Timelines"), "no closing '---'"),
        (VALID.replace("id: refunds", "id: refund"), "must match the file name"),
        (VALID.replace("title: Refunds\n", ""), "missing title"),
        (VALID.replace("version: 4", "version:"), "missing version"),
        (VALID.replace("version: 4", "version: 4\nowner: legal"), "unexpected header line"),
        (VALID.replace("version: 4", "version: 4\nversion: 5"), "appears twice"),
        (VALID.replace("refund, cancellation", "refund, parking"), "parking"),
        (VALID.replace("2026-03-01", "1 March 2026"), "effective_date"),
        (VALID.replace("## Timelines", "Intro text.\n\n## Timelines"), "before the first"),
        (VALID.replace("Approved refunds are paid within 10 working days.", ""), "text"),
        (VALID.replace("## Refund status", "## Timelines"), "duplicate section IDs"),
        (VALID.split("## Timelines")[0], "sections"),
    ],
)
def test_parse_rejects_malformed_documents(text: str, problem: str) -> None:
    with pytest.raises(PolicyLibraryError, match=problem) as error:
        parse_policy("refunds", text)
    assert str(error.value).startswith("refunds.md: ")


# Loading


def _copy(tmp_path: Path) -> Path:
    target = tmp_path / "policies"
    shutil.copytree(POLICIES, target)
    return target


def test_load_reads_every_document_in_id_order(library: InMemoryPolicyLibrary) -> None:
    ids = [d.policy_id for d in library.documents]
    assert ids == sorted(p.stem for p in POLICIES.glob("*.md"))


def test_load_needs_at_least_one_document(tmp_path: Path) -> None:
    with pytest.raises(PolicyLibraryError, match="No policy documents"):
        load_policy_library(tmp_path)


def test_load_names_the_broken_file(tmp_path: Path) -> None:
    folder = _copy(tmp_path)
    (folder / "zz-broken.md").write_text("no header here", encoding="utf-8")
    with pytest.raises(PolicyLibraryError, match=r"^zz-broken\.md: "):
        load_policy_library(folder)


def test_load_rejects_non_utf8(tmp_path: Path) -> None:
    (tmp_path / "refunds.md").write_bytes(VALID.encode("utf-16"))
    with pytest.raises(PolicyLibraryError, match="not UTF-8"):
        load_policy_library(tmp_path)


def test_version_is_a_stable_content_hash(tmp_path: Path, library: InMemoryPolicyLibrary) -> None:
    folder = _copy(tmp_path)
    assert load_policy_library(folder).version == library.version
    assert len(library.version) == 12

    refunds = folder / "refunds.md"
    refunds.write_text(refunds.read_text(encoding="utf-8") + "\nOne more line.\n", "utf-8")
    assert load_policy_library(folder).version != library.version


def test_library_meets_the_port(library: InMemoryPolicyLibrary) -> None:
    port: PolicyLibrary = library
    assert port.get("refunds") is not None
    assert port.get("unknown") is None


# The committed ParkFly policies


def test_every_category_with_policies_is_covered(library: InMemoryPolicyLibrary) -> None:
    tagged = {category for d in library.documents for category in d.categories}
    expected = set(Category) - {Category.GENERAL, Category.OTHER}
    assert expected <= tagged


def test_documents_have_provenance(library: InMemoryPolicyLibrary) -> None:
    for document in library.documents:
        assert document.version
        assert document.effective_date <= date(2026, 12, 31)
        assert document.sections


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        # Cancellation and refunds
        ("Can I cancel my booking for free?", "cancellation#free-cancellation"),
        ("I cancelled the day before, why was there a fee?", "cancellation#late-cancellation"),
        ("How many working days until my refund is paid?", "refunds#timelines"),
        ("I disagree with the partial refund amount", "refunds#partial-refunds"),
        # Booking changes
        ("I need to change the dates of my booking", "booking-changes#changing-dates-or-times"),
        ("I never received my confirmation email", "booking-changes#missing-confirmation"),
        # Late arrival and overstay
        (
            "My flight lands late, is my booking still valid if I arrive late?",
            "arrival-and-access#late-arrival",
        ),
        ("I came back late and had to pay for overstay", "vehicle-return#overstay"),
        # Flight delays
        (
            "My return flight was delayed, do I pay the extra parking?",
            "flight-delays#delayed-return-flight",
        ),
        ("The airline cancelled my outbound flight", "flight-delays#cancelled-outbound-flight"),
        # Shuttle
        ("The shuttle has not arrived, can I take a taxi?", "shuttle-service#delays"),
        ("What time does the shuttle run?", "shuttle-service#schedule"),
        # Payments
        ("I was charged twice for the same booking", "payments#double-charges"),
        ("My payment failed but the bank shows a pending amount", "payments#failed-payments"),
        # Arrival and damage
        ("The gate won't open", "arrival-and-access#gate-problems"),
        ("My car was damaged in the car park", "damage-and-claims#reporting-damage"),
    ],
)
def test_finds_the_right_policy(library: InMemoryPolicyLibrary, query: str, expected: str) -> None:
    """The right passage is among the three an agent sees. Not always first: word matching
    has no notion of the question (see "Limitations" in docs/architecture/policy-retrieval.md),
    so these queries test recall at 3, which is what the workspace shows."""
    assert expected in [p.passage_id for p in library.search(query, limit=3)]


def test_most_queries_rank_the_right_policy_first(library: InMemoryPolicyLibrary) -> None:
    queries = {
        "I was charged twice for the same booking": "payments#double-charges",
        "The gate won't open": "arrival-and-access#gate-problems",
        "I came back late and had to pay for overstay": "vehicle-return#overstay",
        "The airline cancelled my outbound flight": "flight-delays#cancelled-outbound-flight",
    }
    for query, expected in queries.items():
        assert library.search(query)[0].passage_id == expected, query


def test_search_defaults_to_three_results(library: InMemoryPolicyLibrary) -> None:
    assert len(library.search("booking")) == 3
    assert len(library.search("booking", limit=1)) == 1


def test_category_filter_on_the_real_library(library: InMemoryPolicyLibrary) -> None:
    passages = library.search("refund", limit=10, categories=[Category.PAYMENT])
    assert passages
    assert {p.policy_id for p in passages} <= {"payments", "refunds"}


def test_nothing_relevant(library: InMemoryPolicyLibrary) -> None:
    assert library.search("volcano helicopter") == ()
    assert library.search("") == ()


def test_passages_quote_their_section(library: InMemoryPolicyLibrary) -> None:
    for passage in library.search("refund charge booking shuttle", limit=50):
        document = library.get(passage.policy_id)
        assert document is not None
        section = document.section(passage.section_id)
        assert section is not None
        assert passage.text == section.text
        assert passage.policy_version == document.version


@pytest.mark.parametrize(
    ("passage_id", "quote"),
    [
        ("shuttle-service#delays", "offer to reimburse a taxi up to €30 on receipt"),
        ("refunds#timelines", "within 10 working days"),
        ("arrival-and-access#gate-problems", "agents confirm the booking and contact the operator"),
    ],
)
def test_passages_cited_by_the_contract_exist(
    library: InMemoryPolicyLibrary, passage_id: str, quote: str
) -> None:
    """The analyze contract's examples cite these passages; the documents must hold them."""
    assert passage_id in CONTRACT.read_text(encoding="utf-8")
    policy_id, section_id = passage_id.split("#")
    document = library.get(policy_id)
    assert document is not None
    section = document.section(section_id)
    assert section is not None
    assert quote in section.text
