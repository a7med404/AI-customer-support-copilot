"""FastAPI application factory and composition root.

This is the only place that chooses implementations: settings decide which interpretation
provider the app uses. Tests pass their own provider to `create_app`.
"""

from fastapi import FastAPI

from supportpilot import __version__
from supportpilot.ai.openai_provider import OpenAIInterpretationProvider, build_openai_client
from supportpilot.ai.prompts import SETUP_PLACEHOLDER_PROMPT
from supportpilot.ai.replay_provider import ReplayInterpretationProvider
from supportpilot.api.errors import register_error_handlers
from supportpilot.api.v1 import health, tickets
from supportpilot.config import ConfigurationError, Settings, load_settings
from supportpilot.domain.ports import InterpretationProvider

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
        return OpenAIInterpretationProvider(client, settings.openai_model, SETUP_PLACEHOLDER_PROMPT)
    raise ConfigurationError(f"Unknown LLM provider '{settings.llm_provider}'.")


def create_app(
    settings: Settings | None = None,
    interpretation_provider: InterpretationProvider | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    provider = interpretation_provider or build_interpretation_provider(settings)

    app = FastAPI(title="SupportPilot API", version=__version__)
    app.state.settings = settings
    app.state.interpretation_provider = provider
    register_error_handlers(app)
    app.include_router(health.router, prefix=API_V1_PREFIX)
    app.include_router(tickets.router, prefix=API_V1_PREFIX)
    return app


app = create_app()
