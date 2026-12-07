"""FastAPI application factory."""

from fastapi import FastAPI

from supportpilot import __version__
from supportpilot.api.v1 import health

API_V1_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(title="SupportPilot API", version=__version__)
    app.include_router(health.router, prefix=API_V1_PREFIX)
    return app


app = create_app()
