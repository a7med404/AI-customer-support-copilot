"""Situation classification (docs/architecture/decision-engine.md, section 5; time-window cases
TW-01 … TW-11 from docs/product/ticket-taxonomy.md). Unknown is never negative."""

from datetime import datetime

import pytest

from bookings.models import BookingData
from decision.models import DecisionInput, DecisionThresholds
from decision.situation import (
    BookingSituation,
    ChargeConsistency,
    RefundComparison,
    Window,
    derive,
)
from interpretation.models import TicketText
from investigation.models import (
    Fact,
    FactReason,
    FactSource,
    FactStatus,
    Inconsistency,
    InconsistencyKind,
    Investigation,
    PolicyEvidence,
    PolicySearchScope,
    PolicyStatus,
    VerifiedFacts,
)
from payments.models import PaymentData, RefundData
from tests.support.investigation import NOW, business_services, interpretation, request
from tests.support.investigation import POLICIES as LIBRARY

THRESHOLDS = DecisionThresholds()
K = InconsistencyKind


def booking_data(
    status: str = "confirmed",
    starts_at: str = "2026-12-10T10:00:00Z",
    ends_at: str = "2026-12-12T10:00:00Z",
) -> BookingData:
    return BookingData.model_validate(
        {
            "reference": "PF-27741",
            "booking_id": "bk_1",
            "booking_status": status,
            "airport": "Amsterdam Schiphol",
            "car_park": {"id": "AMS-P3", "name": "ParkFly P3", "operator": "Polder"},
            "starts_at": starts_at,
            "ends_at": ends_at,
            "shuttle_included": True,
            "vehicle_registration": "XK123B",
            "customer_email_matches": True,
        }
    )


PAYMENT = PaymentData.model_validate(
    {
        "payment_status": "paid",
        "booking_price": {"value": "89.00", "currency": "EUR"},
        "successful_charges": 2,
        "charges": [
            {
                "transaction_reference": f"tx_{n}",
                "amount": {"value": "89.00", "currency": "EUR"},
                "status": "succeeded",
                "method": "card",
                "created_at": "2026-12-03T14:02:11Z",
            }
            for n in (1, 2)
        ],
    }
)
REFUNDS = RefundData.model_validate({"refunds": []})

VERIFIED, NOT_FOUND, NOT_LOOKED_UP, UNAVAILABLE = (
    FactStatus.VERIFIED,
    FactStatus.NOT_FOUND,
    FactStatus.NOT_LOOKED_UP,
    FactStatus.UNAVAILABLE,
)
REASONS = {NOT_LOOKED_UP: FactReason.NO_BOOKING_REFERENCE, UNAVAILABLE: FactReason.SERVICE_TIMEOUT}


def fact(source: FactSource, status: FactStatus, data=None) -> Fact:
    if status == VERIFIED:
        return Fact(source=source, status=status, retrieved_at=NOW, data=data)
    if status == NOT_FOUND:
        return Fact(source=source, status=status, retrieved_at=NOW)
    return Fact(source=source, status=status, reason=REASONS[status])


def situation(
    *,
    booking: FactStatus = VERIFIED,
    data: BookingData | None = None,
    payment: FactStatus = VERIFIED,
    refund: FactStatus = VERIFIED,
    found: tuple[InconsistencyKind, ...] = (),
    received_at: str | datetime = "2026-12-10T12:00:00Z",
    subcategory: str = "entry_refused",
    category: str = "arrival_access",
    body: str = "The gate won't open.",
    reference: dict | None = None,
):
    facts = VerifiedFacts(
        booking_reference_used=reference,
        booking=fact(FactSource.BOOKING_SERVICE, booking, data or booking_data()),
        payment=fact(FactSource.PAYMENT_SERVICE, payment, PAYMENT),
        refund=fact(FactSource.REFUND_SERVICE, refund, REFUNDS),
    )
    investigation = Investigation(
        verified_facts=facts,
        claim_checks=(),
        policies=PolicyEvidence(
            status=PolicyStatus.NONE_RELEVANT,
            passages=(),
            searched=PolicySearchScope.ALL_POLICIES,
            policy_version="v1",
        ),
        warnings=(),
        inconsistencies=tuple(Inconsistency(kind=kind, message=kind.value) for kind in found),
    )
    moment = datetime.fromisoformat(received_at) if isinstance(received_at, str) else received_at
    return derive(
        DecisionInput(
            ticket=TicketText(subject=None, body=body),
            received_at=moment,
            interpretation=interpretation(category, subcategory),
            investigation=investigation,
        ),
        THRESHOLDS,
    )


# Labels


def test_labels_and_flags() -> None:
    s = situation()
    assert (s.category, s.subcategory, s.spam, s.blocking, s.booking_related) == (
        "arrival_access",
        "entry_refused",
        False,
        True,
        True,
    )
    spam = situation(category="other", subcategory="spam")
    assert (spam.spam, spam.blocking, spam.booking_related) == (True, False, False)
    assert situation(category="general", subcategory="feedback").booking_related is False


# The booking: missing, down and verified are never confused


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (VERIFIED, BookingSituation.VERIFIED),
        (UNAVAILABLE, BookingSituation.SERVICE_DOWN),
        (NOT_FOUND, BookingSituation.NOT_FOUND),
        (NOT_LOOKED_UP, BookingSituation.MISSING_REFERENCE),
    ],
)
def test_booking_situations(status, expected) -> None:
    s = situation(booking=status, payment=NOT_LOOKED_UP, refund=NOT_LOOKED_UP)
    assert s.booking == expected
    assert s.booking_fact.status == status  # provenance kept
    if status != VERIFIED:
        assert (s.booking_status, s.window, s.starts_within_r3_window) == (None, None, False)


def test_no_lookup_and_a_lookup_that_found_nothing_stay_distinct() -> None:
    missing = situation(booking=NOT_LOOKED_UP, payment=NOT_LOOKED_UP, refund=NOT_LOOKED_UP)
    not_found = situation(booking=NOT_FOUND, payment=NOT_LOOKED_UP, refund=NOT_LOOKED_UP)

    assert (missing.booking, not_found.booking) == (
        BookingSituation.MISSING_REFERENCE,
        BookingSituation.NOT_FOUND,
    )
    # Provenance: no lookup has a reason and no answer time; not found has an answer time.
    assert (missing.booking_fact.reason, missing.booking_fact.retrieved_at) == (
        FactReason.NO_BOOKING_REFERENCE,
        None,
    )
    assert (not_found.booking_fact.reason, not_found.booking_fact.retrieved_at) == (None, NOW)


@pytest.mark.parametrize("origin", ["request_field", "extracted"])
def test_the_reference_used_and_its_origin_are_kept(origin: str) -> None:
    s = situation(
        booking=NOT_FOUND,
        payment=NOT_LOOKED_UP,
        refund=NOT_LOOKED_UP,
        reference={"value": "PF-11111", "origin": origin},
    )
    assert s.reference_used is not None
    assert (s.reference_used.value, s.reference_used.origin) == ("PF-11111", origin)


def test_no_valid_reference_means_no_reference_used() -> None:
    s = situation(booking=NOT_LOOKED_UP, payment=NOT_LOOKED_UP, refund=NOT_LOOKED_UP)
    assert s.reference_used is None


@pytest.mark.parametrize(
    ("status", "unresolved"),
    [(NOT_LOOKED_UP, True), (NOT_FOUND, True), (UNAVAILABLE, False), (VERIFIED, False)],
)
def test_the_missing_reference_group_covers_both(status, unresolved) -> None:
    # D1's group: the reference is the problem. An outage isn't (the reference may be fine).
    assert situation(booking=status).reference_unresolved is unresolved


@pytest.mark.parametrize("status", ["pending", "cancelled", "completed"])
def test_a_verified_booking_that_isnt_confirmed_has_no_window(status: str) -> None:
    s = situation(data=booking_data(status))
    assert (s.booking, s.booking_status, s.window) == (BookingSituation.VERIFIED, status, None)
    assert s.starts_within_r3_window is False


# Time windows (TW-01 … TW-06): instants, inclusive ends

START, END = "2026-12-10T10:00:00Z", "2026-12-12T10:00:00Z"


@pytest.mark.parametrize(
    ("case_id", "starts_at", "ends_at", "received_at", "expected"),
    [
        ("TW-01", START, END, "2026-12-10T07:00:00Z", Window.ACTIVE),
        ("TW-02", START, END, "2026-12-10T06:59:59Z", Window.OUTSIDE),
        ("TW-03", START, END, "2026-12-12T13:00:00Z", Window.ACTIVE),
        ("TW-04", START, END, "2026-12-12T13:00:01Z", Window.OUTSIDE),
        (
            "TW-05",
            "2026-12-10T11:00:00+01:00",
            "2026-12-12T11:00:00+01:00",
            "2026-12-10T07:00:00Z",
            Window.ACTIVE,
        ),
    ],
)
def test_active_window(case_id, starts_at, ends_at, received_at, expected) -> None:
    s = situation(data=booking_data(starts_at=starts_at, ends_at=ends_at), received_at=received_at)
    assert s.window == expected, case_id


def test_tw_06_inconsistent_times_make_the_window_unknown_never_outside() -> None:
    times = booking_data(starts_at="2026-12-10T10:00:00Z", ends_at="2026-12-09T10:00:00Z")
    s = situation(
        data=times, found=(K.BOOKING_ENDS_BEFORE_START,), received_at="2026-12-01T00:00:00Z"
    )
    assert s.window == Window.UNKNOWN
    assert s.starts_within_r3_window is False


def test_the_window_comes_from_the_finding_not_a_second_check() -> None:
    # The finding is investigation's single source of truth for untrustworthy times.
    assert situation(found=(K.BOOKING_ENDS_BEFORE_START,)).window == Window.UNKNOWN


# The R3 window (TW-07 … TW-11): received_at ≤ starts_at ≤ received_at + 48 h


@pytest.mark.parametrize(
    ("case_id", "starts_at", "received_at", "expected"),
    [
        ("TW-07", "2026-12-10T10:00:00Z", "2026-12-10T10:00:00Z", True),
        ("TW-08", "2026-12-12T10:00:00Z", "2026-12-10T10:00:00Z", True),
        ("TW-09", "2026-12-12T10:00:01Z", "2026-12-10T10:00:00Z", False),
        ("TW-10", "2026-12-10T09:59:59Z", "2026-12-10T10:00:00Z", False),
        ("TW-11", "2026-12-12T11:00:00+01:00", "2026-12-10T10:00:00Z", True),
    ],
)
def test_r3_window(case_id, starts_at, received_at, expected) -> None:
    data = booking_data(starts_at=starts_at, ends_at="2026-12-20T10:00:00Z")
    result = situation(data=data, received_at=received_at)
    assert result.starts_within_r3_window is expected, case_id


def test_r3_window_needs_a_confirmed_booking() -> None:
    data = booking_data("pending", starts_at="2026-12-11T10:00:00Z", ends_at="2026-12-20T10:00:00Z")
    assert situation(data=data, received_at="2026-12-10T10:00:00Z").starts_within_r3_window is False


def test_times_without_an_offset_are_refused_not_guessed() -> None:
    with pytest.raises(ValueError, match="offset"):
        situation(received_at=datetime(2026, 12, 10, 12, 0))


# Charges and refunds: two separate states, unavailable never "consistent"


@pytest.mark.parametrize(
    ("status", "found", "expected"),
    [
        (VERIFIED, (), ChargeConsistency.VERIFIED_CONSISTENT),
        (VERIFIED, (K.CHARGE_AMOUNT_MISMATCH,), ChargeConsistency.VERIFIED_INCONSISTENT),
        (VERIFIED, (K.REFUNDS_EXCEED_CHARGES,), ChargeConsistency.VERIFIED_CONSISTENT),
        (VERIFIED, (K.REFUND_PAID_ON_UNFINISHED_BOOKING,), ChargeConsistency.VERIFIED_CONSISTENT),
        (NOT_FOUND, (), ChargeConsistency.NOT_FOUND),
        (NOT_LOOKED_UP, (), ChargeConsistency.NOT_LOOKED_UP),
        (UNAVAILABLE, (), ChargeConsistency.UNAVAILABLE),
    ],
)
def test_charge_consistency(status, found, expected) -> None:
    s = situation(payment=status, found=found)
    assert s.charges == expected
    assert s.successful_charges == (2 if status == VERIFIED else None)


@pytest.mark.parametrize(
    ("payment", "refund", "found", "expected"),
    [
        (VERIFIED, VERIFIED, (), RefundComparison.CONSISTENT),
        (VERIFIED, VERIFIED, (K.REFUNDS_EXCEED_CHARGES,), RefundComparison.INCONSISTENT),
        (VERIFIED, UNAVAILABLE, (), RefundComparison.NOT_EVALUATED),
        (VERIFIED, NOT_LOOKED_UP, (), RefundComparison.NOT_EVALUATED),
        (UNAVAILABLE, VERIFIED, (), RefundComparison.NOT_EVALUATED),
        (NOT_FOUND, VERIFIED, (), RefundComparison.NOT_EVALUATED),
    ],
)
def test_refund_comparison(payment, refund, found, expected) -> None:
    assert situation(payment=payment, refund=refund, found=found).refund_comparison == expected


def test_findings_are_kept_as_kinds() -> None:
    s = situation(found=(K.CHARGE_AMOUNT_MISMATCH, K.REFUND_PAID_ON_UNFINISHED_BOOKING))
    assert s.inconsistencies == {K.CHARGE_AMOUNT_MISMATCH, K.REFUND_PAID_ON_UNFINISHED_BOOKING}


# The threat


def test_the_threat_is_read_from_the_ticket() -> None:
    assert situation().threat is None
    threat = situation(body="The gate won't open. I will sue you.").threat
    assert threat is not None and threat.sentence == "I will sue you."


# Against real investigations (the committed fixtures, no LLM)


def from_fixture(reference: str, email: str = "x@example.com"):
    from investigation.investigate import investigate

    found = investigate(
        request(f"About {reference}.", reference=reference, email=email),
        business_services(),
        LIBRARY,
        now=lambda: NOW,
    )
    return derive(
        DecisionInput(
            ticket=TicketText(subject=None, body=f"About {reference}."),
            received_at=NOW,
            interpretation=interpretation(),
            investigation=found,
        ),
        THRESHOLDS,
    )


def test_fixture_states() -> None:
    inconsistent = from_fixture("PF-70009")
    assert (inconsistent.booking, inconsistent.charges) == (
        BookingSituation.VERIFIED,
        ChargeConsistency.VERIFIED_INCONSISTENT,
    )
    no_payment = from_fixture("PF-70003", "nina.nopay@example.com")
    assert (no_payment.charges, no_payment.refund_comparison) == (
        ChargeConsistency.NOT_FOUND,
        RefundComparison.NOT_EVALUATED,
    )
    payment_down = from_fixture("PF-70006")
    assert payment_down.charges == ChargeConsistency.UNAVAILABLE
    booking_down = from_fixture("PF-70005")
    assert (booking_down.booking, booking_down.charges) == (
        BookingSituation.SERVICE_DOWN,
        ChargeConsistency.NOT_LOOKED_UP,
    )
    unknown = from_fixture("PF-11111")  # a valid reference the service doesn't know
    assert (unknown.booking, unknown.booking_fact.status) == (
        BookingSituation.NOT_FOUND,
        FactStatus.NOT_FOUND,
    )
    # The reference reached the situation with its origin: entered in the request field here.
    assert unknown.reference_used is not None
    assert (unknown.reference_used.value, unknown.reference_used.origin) == (
        "PF-11111",
        "request_field",
    )


def test_fixture_reference_extracted_from_the_customers_text() -> None:
    from investigation.investigate import investigate

    body = "The gate won't open. My booking is PF-11111."
    found = investigate(
        request(body, booking_reference="PF-11111"), business_services(), LIBRARY, now=lambda: NOW
    )
    s = derive(
        DecisionInput(
            ticket=TicketText(subject=None, body=body),
            received_at=NOW,
            interpretation=interpretation(booking_reference="PF-11111"),
            investigation=found,
        ),
        THRESHOLDS,
    )
    assert s.booking == BookingSituation.NOT_FOUND
    assert s.reference_used is not None
    assert (s.reference_used.value, s.reference_used.origin) == ("PF-11111", "extracted")


@pytest.mark.parametrize(
    ("reference", "body", "reason"),
    [
        (None, "Where is my refund?", FactReason.NO_BOOKING_REFERENCE),
        (None, "My booking PF-4821 has a problem.", FactReason.INVALID_BOOKING_REFERENCE),
    ],
)
def test_fixture_no_valid_reference_is_missing_not_not_found(reference, body, reason) -> None:
    from investigation.investigate import investigate

    found = investigate(
        request(body, reference=reference), business_services(), LIBRARY, now=lambda: NOW
    )
    s = derive(
        DecisionInput(
            ticket=TicketText(subject=None, body=body),
            received_at=NOW,
            interpretation=interpretation(),
            investigation=found,
        ),
        THRESHOLDS,
    )
    assert (s.booking, s.booking_fact.reason, s.reference_unresolved) == (
        BookingSituation.MISSING_REFERENCE,
        reason,
        True,
    )
