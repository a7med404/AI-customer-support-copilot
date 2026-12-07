"""FastAPI dependencies. The provider and settings are chosen once, in `create_app`."""

from fastapi import Request

from supportpilot.config import Settings
from supportpilot.domain.ports import InterpretationProvider, TicketStore


def get_interpretation_provider(request: Request) -> InterpretationProvider:
    return request.app.state.interpretation_provider


def get_ticket_store(request: Request) -> TicketStore:
    return request.app.state.ticket_store


def get_settings(request: Request) -> Settings:
    return request.app.state.settings
