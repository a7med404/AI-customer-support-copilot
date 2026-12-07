from typing import Any

import pytest


@pytest.fixture
def valid_output() -> dict[str, Any]:
    """A provider output that meets the contract. A fresh copy per test, safe to modify."""
    return {
        "summary": "Customer reports waiting 40 minutes for the shuttle at P3.",
        "category": "arrival_access",
        "subcategory": "shuttle_not_arrived",
        "intent": "report_problem",
        "sentiment": "negative",
        "priority_suggestion": {
            "level": "urgent",
            "reason": "Customer is waiting at the car park.",
        },
        "entities": {
            "booking_reference": "PF-48213",
            "airport": "Amsterdam",
            "car_park": "P3",
            "flight_time": "10:15",
            "flight_number": None,
            "licence_plate": None,
            "dates": [],
            "amounts": [],
        },
    }
