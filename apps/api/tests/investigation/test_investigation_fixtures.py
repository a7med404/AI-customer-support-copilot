"""Investigation against the real mock services and committed fixtures (no LLM, no API)."""

import pytest

from bookings.fixtures import FixtureBookingLookup, load_business_fixtures
from interpretation.models import WarningCode
from investigation.investigate import BusinessServices, investigate
from investigation.models import ClaimOutcome, FactStatus, InconsistencyKind
from payments.fixtures import FixturePaymentLookup, FixtureRefundLookup
from tests.support.investigation import NOW, POLICIES, request


@pytest.fixture
def services() -> BusinessServices:
    fixtures = load_business_fixtures()
    return BusinessServices(
        FixtureBookingLookup(fixtures),
        FixturePaymentLookup(fixtures),
        FixtureRefundLookup(fixtures),
    )


def run(services: BusinessServices, reference: str, email: str = "x@example.com", **entities):
    return investigate(
        request(f"About {reference}.", reference=reference, email=email, **entities),
        services,
        POLICIES,
        now=lambda: NOW,
    )


def statuses(result) -> tuple[str, str, str]:
    f = result.verified_facts
    return (f.booking.status.value, f.payment.status.value, f.refund.status.value)


POLICY_CODES = {"low_retrieval_relevance", "policy_retrieval_unavailable"}


def codes(result) -> set[str]:
    """The booking and payment warnings. These tickets ("About PF-…") share no word with any
    policy, so the policy warning is left out here and tested on its own."""
    return {w.code.value for w in result.warnings} - POLICY_CODES


def test_double_charge_booking(services) -> None:
    result = run(
        services,
        "PF-27741",
        "lisa.bos@example.com",
        amounts=[{"value": "89.00", "currency": "EUR"}],
    )

    assert statuses(result) == ("verified", "verified", "verified")
    assert result.verified_facts.payment.data.successful_charges == 2
    assert result.claim_checks[-1].outcome == ClaimOutcome.MATCHES
    assert codes(result) == set()  # two charges of the price: a business problem, consistent data


def test_confirmed_booking_with_no_payment_record(services) -> None:
    result = run(services, "PF-70003", "nina.nopay@example.com")

    assert statuses(result) == ("verified", "not_found", "verified")
    assert result.verified_facts.booking.data.booking_status == "confirmed"
    assert result.verified_facts.unknowns == ["payment"]


def test_pending_and_failed_payments_are_not_paid(services) -> None:
    pending = run(services, "PF-70001").verified_facts.payment.data
    failed = run(services, "PF-70002").verified_facts.payment.data

    assert (pending.payment_status, failed.payment_status) == ("pending", "failed")
    assert len(failed.charges) == 2


def test_payment_service_outage_gives_a_partial_result(services) -> None:
    result = run(services, "PF-70006")

    assert statuses(result) == ("verified", "unavailable", "verified")
    assert WarningCode.BUSINESS_SERVICE_UNAVAILABLE in codes(result)


def test_booking_service_outage(services) -> None:
    result = run(services, "PF-70005")

    assert statuses(result) == ("unavailable", "not_looked_up", "not_looked_up")
    assert result.verified_facts.payment.reason == "booking_not_verified"


def test_unknown_reference(services) -> None:
    result = run(services, "PF-99999")

    assert statuses(result) == ("not_found", "not_looked_up", "not_looked_up")
    assert result.verified_facts.payment.reason == "booking_not_found"


def test_partial_refund_and_its_claims(services) -> None:
    result = run(
        services,
        "PF-19374",
        "ruben.kok@example.com",
        amounts=[{"value": "25.00", "currency": "EUR"}, {"value": "72.50", "currency": "EUR"}],
    )

    assert result.verified_facts.booking.data.booking_status == "cancelled"
    assert [r.amount.value for r in result.verified_facts.refund.data.refunds] == ["25.00"]
    assert [c.outcome for c in result.claim_checks[1:]] == [
        ClaimOutcome.MATCHES,
        ClaimOutcome.MATCHES,
    ]


def test_inconsistent_records_are_reported_not_reconciled(services) -> None:
    result = run(services, "PF-70009")

    assert WarningCode.BUSINESS_DATA_INCONSISTENT in codes(result)
    assert [f.kind for f in result.inconsistencies] == [InconsistencyKind.CHARGE_AMOUNT_MISMATCH]
    payment = result.verified_facts.payment.data
    assert (payment.booking_price.value, payment.charges[0].amount.value) == ("60.00", "50.00")


def test_a_booking_for_another_email(services) -> None:
    result = run(services, "PF-51230", "jordan.smit@example.com")

    assert result.verified_facts.booking.status == FactStatus.VERIFIED
    assert WarningCode.BOOKING_CUSTOMER_MISMATCH in codes(result)
    assert "j.smit@example.org" not in result.model_dump_json()  # the booking's email stays inside


def test_results_are_deterministic(services) -> None:
    assert run(services, "PF-27741") == run(services, "PF-27741")


def test_cancelled_booking_refunded_in_full(services) -> None:
    result = run(services, "PF-70004", "rafael.refund@example.com")
    facts = result.verified_facts

    assert facts.booking.data.booking_status == "cancelled"
    assert facts.payment.data.payment_status == "paid"  # the charge happened...
    assert [(r.amount.value, r.status) for r in facts.refund.data.refunds] == [("64.00", "paid")]
    assert codes(result) == set()  # ...and was refunded: consistent records


def test_retried_payment_keeps_both_transactions(services) -> None:
    payment = run(services, "PF-70007").verified_facts.payment.data

    assert payment.payment_status == "paid"
    assert [c.status for c in payment.charges] == ["failed", "succeeded"]
