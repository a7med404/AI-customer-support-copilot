"""Pure investigation rules: facts, reference selection, claim checks, consistency."""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from bookings.models import BookingData
from interpretation.models import TicketText
from investigation.models import (
    ClaimOutcome,
    Fact,
    FactReason,
    FactSource,
    FactStatus,
    InvestigationWarningCode,
    ReferenceOrigin,
    VerifiedFacts,
)
from investigation.rules import check_claims, find_inconsistencies, select_reference
from payments.models import PaymentData, RefundData
from tests.support.investigation import NOW, interpretation

CONTRACT = Path(__file__).resolve().parents[4] / "docs" / "api" / "tickets-analyze.md"

BOOKING = BookingData.model_validate(
    {
        "reference": "PF-27741",
        "booking_id": "bk_27741",
        "booking_status": "confirmed",
        "airport": "Amsterdam Schiphol",
        "car_park": {"id": "AMS-P3", "name": "ParkFly P3 Schiphol", "operator": "Polder"},
        "starts_at": "2026-12-12T06:00:00Z",
        "ends_at": "2026-12-19T20:00:00Z",
        "shuttle_included": True,
        "vehicle_registration": "XK123B",
        "customer_email_matches": True,
    }
)


def charge(tx: str, value: str, status: str = "succeeded") -> dict:
    return {
        "transaction_reference": tx,
        "amount": {"value": value, "currency": "EUR"},
        "status": status,
        "method": "card",
        "created_at": "2026-12-03T14:02:11Z",
    }


def payment(price: str = "89.00", *charges: dict) -> PaymentData:
    return PaymentData.model_validate(
        {
            "payment_status": "paid",
            "booking_price": {"value": price, "currency": "EUR"},
            "successful_charges": len(charges),
            "charges": list(charges) or [charge("tx_1", price)],
        }
    )


def refunds(*items: tuple[str, str]) -> RefundData:
    return RefundData.model_validate(
        {
            "refunds": [
                {
                    "booking_id": "bk_27741",
                    "refund_reference": f"rf_{n}",
                    "amount": {"value": value, "currency": "EUR"},
                    "status": status,
                    "requested_at": "2026-12-04T09:00:00Z",
                    "paid_at": None,
                }
                for n, (value, status) in enumerate(items)
            ]
        }
    )


def verified(source: FactSource, data) -> Fact:
    return Fact(source=source, status=FactStatus.VERIFIED, retrieved_at=NOW, data=data)


def facts(booking=BOOKING, pay=None, refund=None, reference="PF-27741") -> VerifiedFacts:
    def fact(source, data):
        if data is None:
            return Fact(
                source=source, status=FactStatus.UNAVAILABLE, reason=FactReason.SERVICE_TIMEOUT
            )
        return verified(source, data)

    return VerifiedFacts(
        booking_reference_used={"value": reference, "origin": "request_field"},
        booking=fact(FactSource.BOOKING_SERVICE, booking),
        payment=fact(FactSource.PAYMENT_SERVICE, pay),
        refund=fact(FactSource.REFUND_SERVICE, refund),
    )


# Fact invariants


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "verified", "retrieved_at": NOW},  # verified without data
        {"status": "not_found"},  # answered, but no time
        {"status": "not_found", "retrieved_at": NOW, "reason": "booking_not_found"},  # needless
        {"status": "unavailable", "retrieved_at": NOW, "reason": "service_timeout"},  # no answer
        {"status": "not_looked_up"},  # no reason
    ],
)
def test_facts_cannot_be_half_true(fields: dict) -> None:
    with pytest.raises(ValidationError):
        Fact[BookingData](source="booking_service", **fields)


def test_facts_are_immutable() -> None:
    fact = verified(FactSource.BOOKING_SERVICE, BOOKING)
    with pytest.raises(ValidationError):
        fact.status = FactStatus.UNAVAILABLE  # type: ignore[misc]


# Reference selection


def text(body: str, subject: str | None = None) -> TicketText:
    return TicketText(subject=subject, body=body)


def test_the_request_field_comes_first() -> None:
    choice = select_reference("PF-27741", "PF-27741", text("Booking PF-27741."))
    assert choice.used.model_dump() == {"value": "PF-27741", "origin": "request_field"}
    assert choice.warnings == ()


def test_then_the_extracted_reference() -> None:
    choice = select_reference(None, "PF-48213", text("Booking PF-48213."))
    assert (choice.used.value, choice.used.origin) == ("PF-48213", ReferenceOrigin.EXTRACTED)


def test_a_conflict_uses_the_request_field_and_warns() -> None:
    choice = select_reference("PF-27741", "PF-48213", text("It's PF-48213."))

    assert choice.used.value == "PF-27741"
    assert [w.code for w in choice.warnings] == [
        InvestigationWarningCode.BOOKING_REFERENCE_CONFLICT
    ]


def test_several_references_in_the_text_are_named() -> None:
    choice = select_reference(None, "PF-48213", text("PF-48213, or maybe pf 27741?"))

    assert choice.used.value == "PF-48213"
    (warning,) = choice.warnings
    assert warning.code == InvestigationWarningCode.MULTIPLE_BOOKING_REFERENCES
    assert "PF-27741" in warning.message


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("Where is my refund?", FactReason.NO_BOOKING_REFERENCE),
        ("Booking PF-4821 was charged twice.", FactReason.INVALID_BOOKING_REFERENCE),
    ],
)
def test_without_a_usable_reference_there_is_a_reason(body: str, reason: FactReason) -> None:
    # The AI's extraction of "PF-4821" was already dropped by normalisation (None here).
    choice = select_reference(None, None, text(body))
    assert choice.used is None
    assert choice.reason_if_none == reason


# Claim checks


def test_claims_are_only_checked_when_they_exist() -> None:
    assert (
        check_claims(interpretation(), facts(reference="PF-27741"))[0].field == "booking_reference"
    )
    assert len(check_claims(interpretation(), facts())) == 1


@pytest.mark.parametrize(
    ("entities", "outcome"),
    [
        ({"amounts": [{"value": "89.00", "currency": "EUR"}]}, ClaimOutcome.MATCHES),
        ({"amounts": [{"value": "40.00", "currency": "EUR"}]}, ClaimOutcome.DIFFERS),
        ({"amounts": [{"value": "89.00", "currency": "USD"}]}, ClaimOutcome.DIFFERS),
        ({"dates": [{"value": "2026-12-12", "role": "start"}]}, ClaimOutcome.MATCHES),
        ({"dates": [{"value": "2026-12-13", "role": "start"}]}, ClaimOutcome.DIFFERS),
        ({"dates": [{"value": "2026-12-15", "role": "travel"}]}, ClaimOutcome.MATCHES),
        ({"dates": [{"value": "2026-12-25", "role": "other"}]}, ClaimOutcome.DIFFERS),
        ({"car_park": "P3"}, ClaimOutcome.MATCHES),
        ({"car_park": "P3 car park"}, ClaimOutcome.MATCHES),  # as the AI extracts it
        ({"car_park": "the P3 parking"}, ClaimOutcome.MATCHES),
        ({"car_park": "P1"}, ClaimOutcome.DIFFERS),
        ({"car_park": "P1 car park"}, ClaimOutcome.DIFFERS),
        ({"car_park": "the car park"}, ClaimOutcome.NOT_CHECKABLE),  # names no car park
        ({"licence_plate": "XK123B"}, ClaimOutcome.MATCHES),
        ({"licence_plate": "AB999C"}, ClaimOutcome.DIFFERS),
    ],
)
def test_claims_against_verified_records(entities: dict, outcome: ClaimOutcome) -> None:
    checks = check_claims(interpretation(**entities), facts(pay=payment(), refund=refunds()))
    assert checks[-1].outcome == outcome
    assert checks[-1].claimed_from == ReferenceOrigin.EXTRACTED


def test_an_amount_can_match_a_refund() -> None:
    checks = check_claims(
        interpretation(amounts=[{"value": "25.00", "currency": "EUR"}]),
        facts(pay=payment("72.50"), refund=refunds(("25.00", "paid"))),
    )
    assert checks[-1].outcome == ClaimOutcome.MATCHES


def test_unknown_records_make_claims_not_checkable_never_different() -> None:
    entities = {
        "amounts": [{"value": "40.00", "currency": "EUR"}],
        "dates": [{"value": "2026-12-25", "role": "start"}],
        "car_park": "P1",
        "licence_plate": "AB999C",
    }
    checks = check_claims(interpretation(**entities), facts(booking=None, pay=None, refund=None))

    assert {c.outcome for c in checks} == {ClaimOutcome.NOT_CHECKABLE}
    assert all(c.verified is None for c in checks)


# Consistency


def test_a_double_charge_is_not_inconsistent_data() -> None:
    pay = payment("89.00", charge("tx_1", "89.00"), charge("tx_2", "89.00"))
    assert find_inconsistencies(facts(pay=pay, refund=refunds())) == []


@pytest.mark.parametrize(
    ("pay", "refund", "booking_status", "text"),
    [
        (payment("60.00", charge("tx_1", "50.00")), refunds(), "confirmed", "booking price"),
        (
            payment("50.00", charge("tx_1", "50.00")),
            refunds(("60.00", "paid")),
            "cancelled",
            "exceed",
        ),
        (
            payment("50.00", charge("tx_1", "50.00")),
            refunds(("10.00", "paid")),
            "confirmed",
            "confirmed",
        ),
    ],
)
def test_records_that_disagree(pay, refund, booking_status: str, text: str) -> None:
    booking = BookingData.model_validate({**BOOKING.model_dump(), "booking_status": booking_status})
    problems = find_inconsistencies(facts(booking=booking, pay=pay, refund=refund))
    assert problems and text in " ".join(problems)


def test_a_failed_charge_of_another_amount_is_not_inconsistent() -> None:
    pay = payment("41.00", charge("tx_1", "39.00", "failed"), charge("tx_2", "41.00"))
    assert find_inconsistencies(facts(pay=pay, refund=refunds())) == []


# Warnings follow the approved contract


def test_every_investigation_warning_is_in_the_contract() -> None:
    table = CONTRACT.read_text().split("### Warnings", 1)[1].split("## Enumerations", 1)[0]
    documented = set(re.findall(r"^\| `([a-z_]+)` \|", table, re.M))
    assert {code.value for code in InvestigationWarningCode} <= documented
