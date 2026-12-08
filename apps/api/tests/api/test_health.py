"""`GET /api/v1/health` (docs/api/README.md)."""

import pytest
from fastapi.testclient import TestClient

from core.config import Settings
from core.version import VERSION
from main import create_app


def test_health_returns_the_contract_body() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": VERSION, "llm_provider": "replay"}


@pytest.mark.parametrize("provider", ["replay", "openai"])
def test_health_reports_the_configured_provider(provider: str) -> None:
    # Any provider object will do: health only reports the setting.
    settings = Settings(llm_provider=provider, openai_api_key="sk-test", openai_model="test-model")
    app = create_app(settings, interpretation_provider=object())  # type: ignore[arg-type]

    assert TestClient(app).get("/api/v1/health").json()["llm_provider"] == provider


def test_health_is_in_the_openapi_schema() -> None:
    paths = TestClient(create_app()).get("/openapi.json").json()["paths"]

    assert "/api/v1/health" in paths
