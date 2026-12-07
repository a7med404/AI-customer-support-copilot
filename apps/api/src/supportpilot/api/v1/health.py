"""`GET /api/v1/health`, per the health contract in `docs/api/README.md`."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from supportpilot import __version__
from supportpilot.api.dependencies import get_settings
from supportpilot.config import Settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    llm_provider: Literal["openai", "replay"]


@router.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    return HealthResponse(status="ok", version=__version__, llm_provider=settings.llm_provider)
