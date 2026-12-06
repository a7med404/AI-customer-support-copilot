"""`GET /api/v1/health`, per the health contract in `docs/api/README.md`."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from supportpilot import __version__

router = APIRouter(tags=["health"])

# No LLM provider is wired up in Milestone 1, so the health check reports the default.
# Configuration (openai or replay) arrives with the provider interface in Milestone 2.
_LLM_PROVIDER: Literal["openai", "replay"] = "openai"


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    llm_provider: Literal["openai", "replay"]


@router.get("/health")
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__, llm_provider=_LLM_PROVIDER)
