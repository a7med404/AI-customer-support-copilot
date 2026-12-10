"""The investigation orchestrator with fake services (mocked dependencies)."""

from dataclasses import dataclass, field

import pytest

from bookings.models import BookingRecord, CarPark
from core.errors import BusinessServiceUnavailable
from interpretation.models import WarningCode
from investigation.investigate import BusinessServices, investigate
from investigation.models import (
    ClaimOutcome,
    FactReason,
    FactSource,
    FactStatus,
    InconsistencyKind,
)
from payments.models import PaymentRecord, RefundRecord
from tests.support.investigation import NOW, POLICIES, request

PARK = CarPark(
    id="AMS-P3", name="ParkFly P3 Schiphol", airport="Schiphol", operator="Polder", shuttle=True
)
BOOKING = BookingRecord(
    booking_id="bk_1",
    reference="PF-27741",
    status="confirmed",
    car_park=PARK,
    starts_at="2026-12-12T06:00:00Z",
    ends_at="2026-12-19T20:00:00Z",
    vehicle_registration="XK123B",
    customer_email="lisa.bos@example.com",
)
PAYMENT = PaymentRecord.model_validate(
    {
        "booking_id": "bk_1",
        "booking_price": {"value": "89.00", "currency": "EUR"},
        "charges": [
            {
                "transaction_reference": "tx_1",
                "amount": {"value": "89.00", "currency": "EUR"},
                "status": "succeeded",
                "method": "card",
                "created_at": "2026-12-03T14:02:11Z",
            }
        ],
    }
)


@dataclass
class Fakes:
    """Fake services that answer as told and record every call."""

    booking: BookingRecord | None | Exception = BOOKING
    payment: PaymentRecord | None | Exception = PAYMENT
    refunds: tuple[RefundRecord, ...] | Exception = ()
    calls: list[tuple[str, str]] = field(default_factory=list)

    def find(self, reference: str):
        self.calls.append(("booking", reference))
        return self._answer(self.booking)

    def payment_for(self, booking_id: str):
        self.calls.append(("payment", booking_id))
        return self._answer(self.payment)

    def refunds_for(self, booking_id: str):
        self.calls.append(("refund", booking_id))
        return self._answer(self.refunds)

    @staticmethod
    def _answer(value):
        if isinstance(value, Exception):
            raise value
        return value

    @property
    def services(self) -> BusinessServices:
        return BusinessServices(bookings=self, payments=self, refunds=self)


def run(fakes: Fakes, **kwargs):
    return investigate(request(**kwargs), fakes.services, POLICIES, now=lambda: NOW)


def codes(result) -> list[str]:
    return [w.code for w in result.warnings]


def test_booking_and_payment_lookups_work_together() -> None:
    fakes = Fakes()
    result = run(fakes, reference="PF-27741")
    facts = result.verified_facts

    assert fakes.calls == [("booking", "PF-27741"), ("payment", "bk_1"), ("refund", "bk_1")]
    assert [facts.booking.status, facts.payment.status, facts.refund.status] == ["verified"] * 3
    assert facts.payment.data.payment_status == "paid"
    assert facts.refund.data.refunds == ()  # a verified "no refunds", not an unknown
    assert facts.unknowns == []
    assert codes(result) == []


def test_no_booking_reference_means_no_lookups() -> None:
    fakes = Fakes()
    facts = run(fakes, body="Where is my refund?").verified_facts

    assert fakes.calls == []
    assert facts.booking_reference_used is None
    assert (facts.booking.status, facts.booking.reason) == ("not_looked_up", "no_booking_reference")
    assert (facts.payment.status, facts.payment.reason) == ("not_looked_up", "booking_not_verified")
    assert facts.unknowns == ["booking", "payment", "refund"]


def test_an_invalid_reference_is_not_looked_up() -> None:
    fakes = Fakes()
    facts = run(fakes, body="Booking PF-4821 was charged twice.").verified_facts

    assert fakes.calls == []
    assert facts.booking.reason == FactReason.INVALID_BOOKING_REFERENCE


def test_booking_not_found() -> None:
    fakes = Fakes(booking=None)
    result = run(fakes, body="Booking PF-99999.", booking_reference="PF-99999")
    facts = result.verified_facts

    assert fakes.calls == [("booking", "PF-99999")]  # nothing to ask payments about
    assert facts.booking.status == FactStatus.NOT_FOUND
    assert facts.booking.retrieved_at == NOW and facts.booking.reason is None
    assert (facts.payment.status, facts.payment.reason) == ("not_looked_up", "booking_not_found")
    assert result.claim_checks[0].outcome == ClaimOutcome.DIFFERS
    assert WarningCode.CLAIM_DIFFERS_FROM_RECORDS in codes(result)


def test_a_booking_without_a_payment_record() -> None:
    result = run(Fakes(payment=None), reference="PF-27741")
    facts = result.verified_facts

    assert facts.booking.status == FactStatus.VERIFIED
    assert facts.payment.status == FactStatus.NOT_FOUND  # answered: no record; never "paid"
    assert facts.payment.data is None and facts.payment.retrieved_at == NOW
    assert facts.unknowns == ["payment"]


@pytest.mark.parametrize(
    ("kind", "reason"), [("timeout", "service_timeout"), ("error", "service_error")]
)
def test_a_payment_failure_keeps_the_booking(kind: str, reason: str) -> None:
    fakes = Fakes(payment=BusinessServiceUnavailable("payment_service", kind))
    result = run(fakes, reference="PF-27741")
    facts = result.verified_facts

    assert facts.booking.status == FactStatus.VERIFIED  # partial result: the booking stays
    assert facts.booking.data.reference == "PF-27741"
    assert (facts.payment.status, facts.payment.reason) == ("unavailable", reason)
    assert facts.payment.data is None and facts.payment.retrieved_at is None  # not an empty success
    assert facts.refund.status == FactStatus.VERIFIED  # the refund service still answered
    assert facts.unknowns == ["payment"]
    assert codes(result) == [WarningCode.BUSINESS_SERVICE_UNAVAILABLE]


def test_a_booking_failure_stops_the_dependent_lookups() -> None:
    fakes = Fakes(booking=BusinessServiceUnavailable("booking_service", "timeout"))
    result = run(fakes, reference="PF-27741", amounts=[{"value": "89.00", "currency": "EUR"}])
    facts = result.verified_facts

    assert fakes.calls == [("booking", "PF-27741")]
    assert (facts.booking.status, facts.booking.reason) == ("unavailable", "service_timeout")
    assert (facts.payment.status, facts.payment.reason) == ("not_looked_up", "booking_not_verified")
    assert {c.outcome for c in result.claim_checks} == {ClaimOutcome.NOT_CHECKABLE}
    assert codes(result) == [WarningCode.BUSINESS_SERVICE_UNAVAILABLE]


def test_a_refund_failure_keeps_booking_and_payment() -> None:
    result = run(
        Fakes(refunds=BusinessServiceUnavailable("refund_service", "error")), reference="PF-27741"
    )
    facts = result.verified_facts

    assert (facts.booking.status, facts.payment.status, facts.refund.status) == (
        "verified",
        "verified",
        "unavailable",
    )


def test_every_fact_names_its_source_and_time() -> None:
    facts = run(Fakes(), reference="PF-27741").verified_facts

    assert facts.source == "business_api"
    assert (facts.booking.source, facts.payment.source, facts.refund.source) == (
        FactSource.BOOKING_SERVICE,
        FactSource.PAYMENT_SERVICE,
        FactSource.REFUND_SERVICE,
    )
    assert {facts.booking.retrieved_at, facts.payment.retrieved_at, facts.refund.retrieved_at} == {
        NOW
    }


def test_claims_are_never_turned_into_facts() -> None:
    # The customer claims 40.00 EUR, a date and a plate; the records say otherwise.
    result = run(
        Fakes(),
        body="I paid 40.00 EUR for PF-27741, car AB999C.",
        booking_reference="PF-27741",
        amounts=[{"value": "40.00", "currency": "EUR"}],
        licence_plate="AB999C",
    )
    facts = result.verified_facts

    assert facts.payment.data.booking_price.value == "89.00"  # the record, unchanged
    assert facts.booking.data.vehicle_registration == "XK123B"
    assert "40.00" not in facts.model_dump_json()
    assert "AB999C" not in facts.model_dump_json()
    assert [c.outcome for c in result.claim_checks if c.field != "booking_reference"] == [
        ClaimOutcome.DIFFERS,
        ClaimOutcome.DIFFERS,
    ]


def test_an_extracted_reference_is_a_key_not_a_fact() -> None:
    facts = run(Fakes(booking=None), body="PF-99999", booking_reference="PF-99999").verified_facts

    assert facts.booking_reference_used.origin == "extracted"
    assert facts.booking.data is None  # used for the lookup, never verified


def test_a_different_booking_email_is_flagged_not_hidden() -> None:
    result = run(Fakes(), reference="PF-27741", email="someone.else@example.org")

    assert result.verified_facts.booking.data.customer_email_matches is False
    assert WarningCode.BOOKING_CUSTOMER_MISMATCH in codes(result)


def test_the_same_input_gives_the_same_investigation() -> None:
    assert run(Fakes(), reference="PF-27741") == run(Fakes(), reference="PF-27741")


# Payment statuses come from the payment record, whatever the booking says


def payment_with(*statuses: str) -> PaymentRecord:
    return PaymentRecord.model_validate(
        {
            "booking_id": "bk_1",
            "booking_price": {"value": "89.00", "currency": "EUR"},
            "charges": [
                {
                    "transaction_reference": f"tx_{n}",
                    "amount": {"value": "89.00", "currency": "EUR"},
                    "status": status,
                    "method": "card",
                    "created_at": "2026-12-03T14:02:11Z",
                }
                for n, status in enumerate(statuses)
            ],
        }
    )


@pytest.mark.parametrize(
    ("charges", "expected"),
    [
        (["succeeded"], "paid"),
        (["pending"], "pending"),
        (["failed", "failed"], "failed"),
        (["failed", "succeeded"], "paid"),
    ],
)
def test_payment_status_is_the_payment_services_answer(charges: list[str], expected: str) -> None:
    facts = run(Fakes(payment=payment_with(*charges)), reference="PF-27741").verified_facts

    assert facts.booking.data.booking_status == "confirmed"  # the same confirmed booking...
    assert facts.payment.data.payment_status == expected  # ...with whatever payment says


def test_a_refunded_payment_shows_the_charge_and_the_refund() -> None:
    refund = RefundRecord.model_validate(
        {
            "booking_id": "bk_1",
            "refund_reference": "rf_1",
            "amount": {"value": "89.00", "currency": "EUR"},
            "status": "paid",
            "requested_at": "2026-12-04T09:00:00Z",
            "paid_at": "2026-12-05T09:00:00Z",
        }
    )
    booking = BOOKING.model_copy(update={"status": "cancelled"})
    facts = run(Fakes(booking=booking, refunds=(refund,)), reference="PF-27741").verified_facts

    # The charge stays succeeded and the refund is its own record: nothing is overwritten.
    assert facts.payment.data.payment_status == "paid"
    assert [(r.amount.value, r.status) for r in facts.refund.data.refunds] == [("89.00", "paid")]


def test_several_references_look_up_one_and_name_the_others() -> None:
    fakes = Fakes()
    result = run(fakes, body="PF-27741 or was it PF-48213?", booking_reference="PF-27741")

    assert fakes.calls[0] == ("booking", "PF-27741")  # one booking looked up, never both
    (warning,) = [w for w in result.warnings if w.code == "multiple_booking_references"]
    assert "PF-48213" in warning.message


@pytest.mark.parametrize(
    ("kwargs", "fakes", "booking"),
    [
        ({"body": "Hello"}, Fakes(), ("not_looked_up", "no_booking_reference")),  # not applicable
        ({"body": "PF-4821"}, Fakes(), ("not_looked_up", "invalid_booking_reference")),  # invalid
        ({"reference": "PF-27741"}, Fakes(booking=None), ("not_found", None)),  # not found
        (
            {"reference": "PF-27741"},
            Fakes(booking=BusinessServiceUnavailable("booking_service", "timeout")),
            ("unavailable", "service_timeout"),  # source unavailable
        ),
        (
            {"reference": "PF-27741"},
            Fakes(booking=BusinessServiceUnavailable("booking_service", "error")),
            ("unavailable", "service_error"),  # lookup failure
        ),
    ],
)
def test_each_kind_of_missing_booking_is_told_apart(kwargs, fakes, booking) -> None:
    fact = run(fakes, **kwargs).verified_facts.booking
    assert (fact.status, fact.reason) == booking


# Structured findings (ADR 0020): kept on the investigation, the warning built from them


def paid_refund(value: str) -> RefundRecord:
    return RefundRecord.model_validate(
        {
            "booking_id": "bk_1",
            "refund_reference": "rf_1",
            "amount": {"value": value, "currency": "EUR"},
            "status": "paid",
            "requested_at": "2026-12-04T09:00:00Z",
            "paid_at": "2026-12-05T09:00:00Z",
        }
    )


def inconsistency_warnings(result) -> list[str]:
    return [w.message for w in result.warnings if w.code == WarningCode.BUSINESS_DATA_INCONSISTENT]


def test_consistent_records_give_no_findings_and_no_warning() -> None:
    result = run(Fakes(), reference="PF-27741")

    assert result.inconsistencies == ()
    assert inconsistency_warnings(result) == []


def test_findings_are_kept_and_the_warning_is_built_from_them() -> None:
    mismatched = PaymentRecord.model_validate(
        {**PAYMENT.model_dump(mode="json"), "booking_price": {"value": "95.00", "currency": "EUR"}}
    )
    ended_early = BookingRecord.model_validate(
        {**BOOKING.model_dump(mode="json"), "ends_at": "2026-12-01T00:00:00Z"}
    )
    result = run(Fakes(booking=ended_early, payment=mismatched), reference="PF-27741")

    assert [f.kind for f in result.inconsistencies] == [
        InconsistencyKind.BOOKING_ENDS_BEFORE_START,
        InconsistencyKind.CHARGE_AMOUNT_MISMATCH,
    ]
    # One warning, its text exactly the findings' messages: the two can't disagree.
    assert inconsistency_warnings(result) == [" ".join(f.message for f in result.inconsistencies)]
    # Reported, not reconciled: the booking keeps its recorded times.
    assert result.verified_facts.booking.data.ends_at == ended_early.ends_at


def test_refund_findings_end_to_end() -> None:
    result = run(Fakes(refunds=(paid_refund("100.00"),)), reference="PF-27741")

    assert [f.kind for f in result.inconsistencies] == [
        InconsistencyKind.REFUNDS_EXCEED_CHARGES,
        InconsistencyKind.REFUND_PAID_ON_UNFINISHED_BOOKING,  # the booking is confirmed
    ]


@pytest.mark.parametrize("kind", ["timeout", "error"])
def test_an_unavailable_payment_is_no_evidence_of_inconsistency(kind: str) -> None:
    # 100.00 paid out would exceed the 89.00 charge, but the payment is unknown.
    fakes = Fakes(
        payment=BusinessServiceUnavailable("payment_service", kind),
        refunds=(paid_refund("100.00"),),
    )
    result = run(fakes, reference="PF-27741")

    assert result.verified_facts.payment.status == FactStatus.UNAVAILABLE
    assert InconsistencyKind.REFUNDS_EXCEED_CHARGES not in [f.kind for f in result.inconsistencies]
    assert WarningCode.BUSINESS_SERVICE_UNAVAILABLE in codes(result)


def test_an_unavailable_refund_service_gives_no_refund_findings() -> None:
    fakes = Fakes(refunds=BusinessServiceUnavailable("refund_service", "timeout"))
    result = run(fakes, reference="PF-27741")

    assert result.verified_facts.refund.status == FactStatus.UNAVAILABLE
    assert result.inconsistencies == ()


def test_an_unavailable_booking_gives_no_findings_at_all() -> None:
    fakes = Fakes(booking=BusinessServiceUnavailable("booking_service", "timeout"))
    result = run(fakes, reference="PF-27741")

    # Payment and refund aren't looked up without a verified booking: nothing to compare.
    assert result.inconsistencies == ()
    assert inconsistency_warnings(result) == []
