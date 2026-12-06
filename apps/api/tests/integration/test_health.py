"""`GET /api/v1/health` (docs/api/README.md)."""

from fastapi.testclient import TestClient

from supportpilot import __version__
from supportpilot.main import create_app

client = TestClient(create_app())


def test_health_returns_the_contract_body() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__, "llm_provider": "openai"}


def test_health_is_in_the_openapi_schema() -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert "/api/v1/health" in paths
