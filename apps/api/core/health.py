"""`GET /api/v1/health`, per the health contract in `docs/api/README.md`."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from core.config import Settings
from core.dependencies import get_settings
from core.version import VERSION

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    llm_provider: Literal["openai", "replay"]


@router.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    return HealthResponse(status="ok", version=VERSION, llm_provider=settings.llm_provider)
