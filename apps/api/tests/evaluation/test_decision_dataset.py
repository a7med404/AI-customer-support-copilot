"""The decision evaluation case format and the development dataset (docs/decision-evaluation.md)."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from decision.models import ROW_ACTIONS
from evaluation import DATASETS_DIR
from evaluation.dataset import DatasetError
from evaluation.decision_dataset import DecisionCase, load_decision_dataset
from tests.decision.test_decide import SCENARIOS

DATASET = DATASETS_DIR / "decision-dev-v1.jsonl"
LINES = DATASET.read_text(encoding="utf-8").splitlines()


@pytest.fixture(scope="module")
def dataset():
    return load_decision_dataset(DATASET)


def case(number: int = 2) -> dict[str, Any]:
    """A valid case from the dataset (scenario 2 has a booking, a payment and a rule), to break."""
    return copy.deepcopy(json.loads(LINES[number - 1]))


def load(tmp_path: Path, *cases: dict[str, Any]):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    return load_decision_dataset(path)


# The development dataset


def test_all_19_cases_load_with_unique_ids(dataset) -> None:
    ids = [c.case_id for c in dataset.cases]
    assert ids == [f"dec-dev-{n:02d}" for n in range(1, 20)]
    assert all(isinstance(c, DecisionCase) for c in dataset.cases)


def test_it_is_the_19_review_scenarios_and_agrees_with_their_test(dataset) -> None:
    # The duplication with test_decide.py is intentional (section 3.4); this keeps the two
    # copies of the labels in step. It compares labels with labels, never with the engine.
    for sc, c in zip(SCENARIOS, dataset.cases, strict=True):
        assert c.note.startswith(f"Review scenario {sc.number}."), c.case_id
        assert c.request.body == sc.body
        assert (c.expected.category, c.expected.subcategory) == (sc.category, sc.subcategory)
        assert c.expected.priority == sc.ai  # the AI-suggested priority
        assert list(c.expected.rules_fired) == list(sc.rules)
        assert c.expected.final_priority == sc.final
        assert c.expected.next_action == ROW_ACTIONS[sc.row]


def test_every_case_carries_its_own_world(dataset) -> None:
    for c in dataset.cases:
        fixtures = c.fixtures()
        if c.request.booking_reference:
            assert c.request.booking_reference in fixtures.bookings, c.case_id
    blocked = {c.case_id: c.world.simulations for c in dataset.cases if c.world.simulations}
    assert blocked["dec-dev-10"].payment_service == {"bk_70006": "error"}
    assert blocked["dec-dev-12"].booking_service == {"PF-70005": "timeout"}


def test_metadata_and_tags_are_preserved(dataset) -> None:
    c = dataset.cases[18]
    assert c.origin == "hand_written"
    assert c.labeller == "labeller-a"
    assert c.tags == (
        "rule:R7",
        "near_miss:R1",
        "fact:inconsistent_times",
        "window:unknown",
        "ai_priority:input",
    )
    assert c.rationale.startswith("Inconsistent times are never proof")
    assert "scenario's input" in c.note
    assert c.judgement_differs is None


def test_the_same_text_in_another_world_is_a_different_case(dataset) -> None:
    gate = [c.case_id for c in dataset.cases if c.request.body == "The gate won't open."]
    assert gate == ["dec-dev-12", "dec-dev-19"]


def test_dataset_version_is_a_content_hash(dataset) -> None:
    assert len(dataset.version) == 12


# Validation


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda c: c["expected"].update(rules_fired=["R9_made_up"]), "rules_fired"),
        (
            lambda c: c["expected"].update(rules_fired=["R4_duplicate_charge_confirmed"] * 2),
            "twice",
        ),
        (lambda c: c["expected"].update(final_priority="critical"), "final_priority"),
        (lambda c: c["expected"].update(next_action="refund_customer"), "next_action"),
        (lambda c: c["expected"]["fact_status"].update(payment="maybe"), "payment"),
        (lambda c: c["expected"].pop("final_priority"), "final_priority"),
        (lambda c: c["expected"].pop("fact_status"), "fact_status"),
        (lambda c: c["expected"].update(subcategory="vehicle_theft"), "not in 'payment'"),
        (lambda c: c["expected"].update(row="payment_or_refund"), "row"),
        (lambda c: c["request"].pop("received_at"), "received_at"),
        (lambda c: c.update(labeller="Sam de Vries"), "labeller"),
        (lambda c: c.update(rationale="Two\nlines"), "rationale"),
        (lambda c: c.update(rationale=" "), "rationale"),
        (lambda c: c.update(tags=["mood:angry"]), "unknown group"),
        (lambda c: c.update(tags=["rule:R9"]), "not a rule"),
        (lambda c: c.pop("world"), "world"),
    ],
)
def test_rejects_an_invalid_case_naming_it(tmp_path, change, message) -> None:
    broken = case()
    change(broken)
    with pytest.raises(DatasetError, match=message) as error:
        load(tmp_path, broken)
    assert "dec-dev-02" in str(error.value)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda w: w["bookings"][0].update(status="lost"), "status"),
        (lambda w: w["bookings"][0].update(starts_at="2026-12-12T06:00:00"), "time zone"),
        (lambda w: w["bookings"][0].pop("customer_email"), "customer_email"),
        (lambda w: w.update(car_parks=[]), "unknown car park"),
        (lambda w: w["payments"][0].update(booking_id="bk_00000"), "unknown booking"),
        (
            lambda w: w["payments"][0]["charges"][1].update(transaction_reference="tx_27741a"),
            "Duplicate",
        ),
        (
            lambda w: w.update(simulations={"booking_service": {"PF-99999": "timeout"}}),
            "unknown booking",
        ),
        (
            lambda w: w.update(simulations={"payment_service": {"bk_27741": "slow"}}),
            "payment_service",
        ),
        (lambda w: w.update(customers=[]), "customers"),
    ],
)
def test_rejects_an_invalid_world(tmp_path, change, message) -> None:
    broken = case()
    change(broken["world"])
    with pytest.raises(DatasetError, match=message):
        load(tmp_path, broken)


def test_rejects_duplicate_ids_and_repeated_cases(tmp_path) -> None:
    other = case(5)
    other["case_id"] = "dec-dev-02"
    with pytest.raises(DatasetError, match="duplicate case_id"):
        load(tmp_path, case(), other)
    again = case()
    again["case_id"] = "dec-dev-99"
    with pytest.raises(DatasetError, match="repeats"):
        load(tmp_path, case(), again)


def test_accepts_a_policy_disagreement(tmp_path) -> None:
    flagged = case()
    flagged["judgement_differs"] = "I would also call the customer back."
    (loaded,) = load(tmp_path, flagged).cases
    assert loaded.judgement_differs == "I would also call the customer back."
