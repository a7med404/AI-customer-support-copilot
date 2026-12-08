"""FastAPI dependency for the settings, chosen once in `create_app`."""

from fastapi import Request

from core.config import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings
