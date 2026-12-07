"""Keeps the test suite independent of the developer's machine.

Runs before any test module is imported (and so before `supportpilot.main` builds its app):
SupportPilot and OpenAI settings from the shell are removed, and the `.env` file is turned off.
Tests that need settings pass them explicitly.
"""

import os

for name in list(os.environ):
    if name.startswith("SUPPORTPILOT_") or name.startswith("OPENAI_"):
        del os.environ[name]
os.environ["SUPPORTPILOT_ENV_FILE"] = ""


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def no_backoff_waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Retries back off with real sleeps in production; tests record the waits instead."""
    waits: list[float] = []
    monkeypatch.setattr("supportpilot.ai.openai_provider._wait", waits.append)
    return waits
