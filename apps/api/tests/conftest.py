"""Keeps the test suite independent of the developer's machine.

Runs before any test module is imported (and so before `main` builds its app):
SupportPilot and OpenAI settings from the shell are removed, and the `.env` file is turned off.
Tests that need settings pass them explicitly.
"""

import os

for name in list(os.environ):
    if name.startswith("SUPPORTPILOT_") or name.startswith("OPENAI_"):
        del os.environ[name]
os.environ["SUPPORTPILOT_ENV_FILE"] = ""


from typing import Any  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def no_backoff_waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Retries back off with real sleeps in production; tests record the waits instead."""
    waits: list[float] = []
    monkeypatch.setattr("providers.openai_provider._wait", waits.append)
    return waits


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
