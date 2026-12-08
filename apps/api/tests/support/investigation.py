"""Shared builders for investigation tests."""

from datetime import UTC, datetime
from typing import Any

from bookings.fixtures import FixtureBookingLookup, load_business_fixtures
from interpretation.models import Interpretation, TicketText
from investigation.investigate import BusinessServices, InvestigationInput, investigate
from investigation.models import Investigation
from payments.fixtures import FixturePaymentLookup, FixtureRefundLookup
from policies.library import load_policy_library

NOW = datetime(2026, 12, 7, 9, 30, 1, tzinfo=UTC)
POLICIES = load_policy_library()  # the committed ParkFly policies; immutable, safe to share


def interpretation(
    category: str = "payment", subcategory: str = "double_charge", **entities: Any
) -> Interpretation:
    """A valid interpretation with the given (normalised) entities; everything else empty."""
    return Interpretation.model_validate(
        {
            "summary": "Customer asks about a booking.",
            "category": category,
            "subcategory": subcategory,
            "intent": "get_refund",
            "sentiment": "negative",
            "priority_suggestion": {"level": "high", "reason": "Money is wrong."},
            "entities": {
                "booking_reference": None,
                "airport": None,
                "car_park": None,
                "flight_time": None,
                "flight_number": None,
                "licence_plate": None,
                "dates": [],
                "amounts": [],
                **entities,
            },
        }
    )


def request(
    body: str = "Please check my booking.",
    *,
    subject: str | None = None,
    reference: str | None = None,
    email: str = "lisa.bos@example.com",
    category: str = "payment",
    subcategory: str = "double_charge",
    **entities: Any,
) -> InvestigationInput:
    return InvestigationInput(
        ticket=TicketText(subject=subject, body=body),
        request_reference=reference,
        customer_email=email,
        received_at=NOW,
        interpretation=interpretation(category, subcategory, **entities),
    )


def business_services() -> BusinessServices:
    """The mock services over the committed synthetic fixtures."""
    fixtures = load_business_fixtures()
    return BusinessServices(
        FixtureBookingLookup(fixtures),
        FixturePaymentLookup(fixtures),
        FixtureRefundLookup(fixtures),
    )


def an_investigation() -> Investigation:
    """A complete, valid investigation, for tests that only need one to exist."""
    return investigate(request(), business_services(), POLICIES, now=lambda: NOW)
