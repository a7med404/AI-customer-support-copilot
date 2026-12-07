"""FastAPI application factory and composition root.

This is the only place that chooses implementations: settings decide which interpretation
provider the app uses, and the ticket store is the in-memory one, seeded with synthetic tickets
(ADR 0013). Tests pass their own provider and store to `create_app`.
"""

import json
from pathlib import Path

from fastapi import FastAPI
from pydantic import ValidationError

from supportpilot import __version__
from supportpilot.ai.openai_provider import OpenAIInterpretationProvider, build_openai_client
from supportpilot.ai.prompts import ANALYZE_PROMPT
from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.api.errors import register_error_handlers
from supportpilot.api.v1 import health, tickets
from supportpilot.api.v1.schemas import AnalyzeTicketRequest
from supportpilot.application.tickets import create_ticket
from supportpilot.config import ConfigurationError, Settings, load_settings
from supportpilot.domain.ports import InterpretationProvider, TicketStore
from supportpilot.integrations.memory_ticket_store import InMemoryTicketStore

API_V1_PREFIX = "/api/v1"


def build_interpretation_provider(settings: Settings) -> InterpretationProvider:
    if settings.llm_provider == "replay":
        return ReplayInterpretationProvider(settings.recordings_dir)
    if settings.llm_provider == "openai":
        # Settings validation guarantees both are set for the openai provider.
        assert settings.openai_api_key is not None and settings.openai_model is not None
        client = build_openai_client(
            settings.openai_api_key.get_secret_value(), settings.openai_timeout_seconds
        )
        return OpenAIInterpretationProvider(client, settings.openai_model, ANALYZE_PROMPT)
    raise ConfigurationError(f"Unknown LLM provider '{settings.llm_provider}'.")


def build_ticket_store(settings: Settings) -> TicketStore:
    """The in-memory store, seeded from the seed file. Seeds pass the same validation as the
    API; an invalid seed file stops startup instead of being half loaded."""
    store = InMemoryTicketStore()
    for request in load_seed_tickets(settings.seed_tickets):
        create_ticket(tickets.submission_from(request), store)
    return store


def load_seed_tickets(path: Path) -> list[AnalyzeTicketRequest]:
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))["tickets"]
        return [AnalyzeTicketRequest.model_validate(entry) for entry in entries]
    except (OSError, ValueError, KeyError, TypeError, ValidationError) as error:
        raise ConfigurationError(f"Invalid seed tickets file {path}: {error}") from error


def create_app(
    settings: Settings | None = None,
    interpretation_provider: InterpretationProvider | None = None,
    ticket_store: TicketStore | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    provider = interpretation_provider or build_interpretation_provider(settings)
    store = ticket_store if ticket_store is not None else build_ticket_store(settings)

    app = FastAPI(title="SupportPilot API", version=__version__)
    app.state.settings = settings
    app.state.interpretation_provider = provider
    app.state.ticket_store = store
    register_error_handlers(app)
    app.include_router(health.router, prefix=API_V1_PREFIX)
    app.include_router(tickets.router, prefix=API_V1_PREFIX)
    return app


app = create_app()
