"""Shared builders for investigation tests."""

from datetime import UTC, datetime
from typing import Any

from supportpilot.application.investigate import InvestigationInput
from supportpilot.domain.models import Interpretation, TicketText

NOW = datetime(2026, 12, 7, 9, 30, 1, tzinfo=UTC)


def interpretation(**entities: Any) -> Interpretation:
    """A valid interpretation with the given (normalised) entities; everything else empty."""
    return Interpretation.model_validate(
        {
            "summary": "Customer asks about a booking.",
            "category": "payment",
            "subcategory": "double_charge",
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
    **entities: Any,
) -> InvestigationInput:
    return InvestigationInput(
        ticket=TicketText(subject=subject, body=body),
        request_reference=reference,
        customer_email=email,
        received_at=NOW,
        interpretation=interpretation(**entities),
    )
