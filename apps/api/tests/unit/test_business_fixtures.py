"""Mock booking, payment and refund services over the committed synthetic fixtures."""

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from bookings import DATA_DIR as BOOKINGS_DATA_DIR
from bookings.directory import BookingDirectory
from bookings.fixtures import BusinessFixtureError, FixtureBookingDirectory, load_business_fixtures
from bookings.models import BookingData, BookingStatus, booking_data
from core.config import Settings
from core.errors import BusinessServiceUnavailable, InvalidLookupKey
from payments import DATA_DIR as PAYMENTS_DATA_DIR
from payments.fixtures import FixturePaymentLedger, FixtureRefundLedger
from payments.ledgers import PaymentLedger, RefundLedger
from payments.models import PaymentData, PaymentStatus, RefundStatus, payment_data, refund_data

REPO = Path(__file__).resolve().parents[4]


@pytest.fixture
def services() -> tuple[FixtureBookingDirectory, FixturePaymentLedger, FixtureRefundLedger]:
    """Fresh services per test, from the committed files: no shared state between tests."""
    fixtures = load_business_fixtures()
    return (
        FixtureBookingDirectory(fixtures),
        FixturePaymentLedger(fixtures),
        FixtureRefundLedger(fixtures),
    )


def test_they_implement_the_ports(services) -> None:
    bookings, payments, refunds = services
    _: BookingDirectory = bookings
    _p: PaymentLedger = payments
    _r: RefundLedger = refunds


# Bookings


def test_a_booking_is_found_by_reference(services) -> None:
    record = services[0].find("PF-48213")

    assert record is not None
    assert record.booking_id == "bk_48213"
    assert record.status == BookingStatus.CONFIRMED
    assert record.car_park.operator == "Polder Parking BV"


@pytest.mark.parametrize("reference", ["PF-99999", "PF-11111"])
def test_an_unknown_reference_is_not_found(services, reference: str) -> None:
    assert services[0].find(reference) is None


@pytest.mark.parametrize("key", ["PF-4821", "pf-48213", "48213", "", "sam.devries@example.com"])
def test_invalid_input_is_not_the_same_as_not_found(services, key: str) -> None:
    # Lookups are by booking reference only: an email or a malformed reference is refused.
    with pytest.raises(InvalidLookupKey):
        services[0].find(key)


def test_a_cancelled_booking_is_found_as_cancelled(services) -> None:
    record = services[0].find("PF-70004")
    assert record is not None and record.status == BookingStatus.CANCELLED


# Payments


@pytest.mark.parametrize(
    ("reference", "status", "successful", "charges"),
    [
        ("PF-48213", PaymentStatus.PAID, 1, 1),  # confirmed, paid
        ("PF-27741", PaymentStatus.PAID, 2, 2),  # charged twice
        ("PF-70001", PaymentStatus.PENDING, 0, 1),  # confirmed, payment still pending
        ("PF-70002", PaymentStatus.FAILED, 0, 2),  # two failed attempts
        ("PF-70007", PaymentStatus.PAID, 1, 2),  # failed, then paid on retry
    ],
)
def test_payment_statuses(services, reference: str, status, successful: int, charges: int) -> None:
    bookings, payments, _ = services
    record = payments.payment_for(bookings.find(reference).booking_id)

    assert record is not None
    assert (record.payment_status, record.successful_charges) == (status, successful)
    assert len(record.charges) == charges


def test_a_booking_without_a_payment_record(services) -> None:
    bookings, payments, _ = services
    booking = bookings.find("PF-70003")

    assert booking is not None and booking.status == BookingStatus.CONFIRMED
    assert payments.payment_for(booking.booking_id) is None  # confirmed, yet never paid


def test_confirmed_does_not_mean_paid(services) -> None:
    bookings, payments, _ = services
    for booking in (bookings.find("PF-70001"), bookings.find("PF-70003")):
        assert booking.status == BookingStatus.CONFIRMED
        record = payments.payment_for(booking.booking_id)
        assert record is None or record.payment_status != PaymentStatus.PAID


# Refunds


def test_refunds(services) -> None:
    bookings, _, refunds = services

    full = refunds.refunds_for(bookings.find("PF-70004").booking_id)
    partial = refunds.refunds_for(bookings.find("PF-19374").booking_id)
    requested = refunds.refunds_for(bookings.find("PF-70008").booking_id)

    assert [(r.amount.value, r.status) for r in full] == [("64.00", RefundStatus.PAID)]
    assert [(r.amount.value, r.status) for r in partial] == [("25.00", RefundStatus.PAID)]
    assert [r.status for r in requested] == [RefundStatus.REQUESTED]
    assert refunds.refunds_for(bookings.find("PF-48213").booking_id) == ()  # none: a fact


# Simulated failures (simulations.json)


def test_simulated_failures_raise_service_unavailable(services) -> None:
    bookings, payments, _ = services

    with pytest.raises(BusinessServiceUnavailable) as booking_error:
        bookings.find("PF-70005")
    with pytest.raises(BusinessServiceUnavailable) as payment_error:
        payments.payment_for("bk_70006")

    assert (booking_error.value.service, booking_error.value.kind) == ("booking_service", "timeout")
    assert (payment_error.value.service, payment_error.value.kind) == ("payment_service", "error")
    assert bookings.find("PF-70006") is not None  # only the payment service fails for it


# Determinism and isolation


def test_the_same_key_always_gives_the_same_answer(services) -> None:
    bookings, payments, _ = services
    fresh = load_business_fixtures()

    assert bookings.find("PF-27741") == bookings.find("PF-27741")
    assert bookings.find("PF-27741") == FixtureBookingDirectory(fresh).find("PF-27741")
    assert payments.payment_for("bk_27741") == FixturePaymentLedger(fresh).payment_for("bk_27741")


def test_callers_cannot_change_the_data(services) -> None:
    record = services[0].find("PF-48213")
    with pytest.raises(Exception):  # noqa: B017 - frozen model
        record.status = BookingStatus.CANCELLED  # type: ignore[misc]
    assert services[0].find("PF-48213").status == BookingStatus.CONFIRMED


def test_fixture_details_stay_inside_the_service(services) -> None:
    dumped = services[0].find("PF-48213").model_dump()
    assert "note" not in dumped
    assert "car_park_id" not in dumped


# Contract compatibility (docs/api/tickets-analyze.md, Example 1)


def contract_example() -> dict[str, Any]:
    text = (REPO / "docs" / "api" / "tickets-analyze.md").read_text()
    section = text[text.index("### Example 1") :]
    block = re.search(r"```json\n(.*?)\n```", section, re.S)
    assert block is not None
    return json.loads(block.group(1))["verified_facts"]


def test_contract_data_has_exactly_the_documented_fields(services) -> None:
    facts = contract_example()

    assert set(BookingData.model_fields) == set(facts["booking"]["data"])
    assert set(PaymentData.model_fields) == set(facts["payment"]["data"])
    BookingData.model_validate(facts["booking"]["data"])  # the example is valid contract data
    PaymentData.model_validate(facts["payment"]["data"])


def test_every_fixture_converts_to_contract_data(services) -> None:
    bookings, payments, refunds = services
    for reference in [r for r in load_business_fixtures().bookings if r != "PF-70005"]:
        record = bookings.find(reference)
        booking_data(record, sender_email="agent-check@example.com")
        if reference == "PF-70006":
            continue  # payment service simulated down
        if (payment := payments.payment_for(record.booking_id)) is not None:
            payment_data(payment)
        refund_data(refunds.refunds_for(record.booking_id))


def test_the_inbox_seed_references_have_bookings(services) -> None:
    seeds = json.loads(Settings().seed_tickets.read_text())["tickets"]
    referenced = {
        ref
        for t in seeds
        for ref in re.findall(r"PF-[0-9]{5}\b", f"{t['subject'] or ''} {t['body']}")
        + ([t["booking_reference"]] if t["booking_reference"] else [])
    }
    assert referenced  # the malformed PF-4821 isn't matched; it never reaches a lookup
    assert all(services[0].find(ref) is not None for ref in referenced)


# Loading checks


def copy_fixtures(tmp_path: Path) -> tuple[Path, Path]:
    """Copies of the bookings and payments fixture folders, safe to break."""
    bookings, payments = tmp_path / "bookings", tmp_path / "payments"
    shutil.copytree(BOOKINGS_DATA_DIR, bookings)
    shutil.copytree(PAYMENTS_DATA_DIR, payments)
    return bookings, payments


def fixture_file(folders: tuple[Path, Path], name: str) -> Path:
    return next(folder / name for folder in folders if (folder / name).exists())


def edit(path: Path, change) -> None:
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


@pytest.mark.parametrize(
    ("file", "change", "match"),
    [
        (
            "bookings.json",
            lambda d: d["bookings"].append({**d["bookings"][0], "booking_id": "bk_x"}),
            "Duplicate booking reference",
        ),
        (
            "bookings.json",
            lambda d: d["bookings"][0].update(car_park_id="NOPE"),
            "unknown car park",
        ),
        (
            "payments.json",
            lambda d: d["payments"][0].update(booking_id="bk_missing"),
            "unknown booking",
        ),
        (
            "payments.json",
            lambda d: d["payments"][1]["charges"][0].update(transaction_reference="tx_48213a"),
            "Duplicate transaction_reference",
        ),
        (
            "simulations.json",
            lambda d: d["booking_service"].update({"PF-99999": "timeout"}),
            "unknown booking reference",
        ),
        (
            "bookings.json",
            lambda d: d["bookings"][0].update(reference="PF-1"),
            "bookings.json",
        ),
    ],
)
def test_broken_fixtures_stop_loading(tmp_path: Path, file: str, change, match: str) -> None:
    folders = copy_fixtures(tmp_path)
    edit(fixture_file(folders, file), change)

    with pytest.raises(BusinessFixtureError, match=match):
        load_business_fixtures(*folders)


def test_a_missing_file_stops_loading(tmp_path: Path) -> None:
    folders = copy_fixtures(tmp_path)
    fixture_file(folders, "refunds.json").unlink()

    with pytest.raises(BusinessFixtureError, match="refunds.json"):
        load_business_fixtures(*folders)
