"""FastAPI application factory and composition root.

This is the only place that chooses implementations: settings decide which interpretation
provider the app uses; the ticket store is the in-memory one, seeded with synthetic tickets
(ADR 0013); the booking, payment and refund services are the mocks over synthetic fixtures; and
the policy library is the Markdown one (ADR 0014). Fixtures and policies are loaded and checked
once, at startup: a broken file stops the app instead of failing a request. Tests pass their own
implementations to `create_app`.
"""

import json
from pathlib import Path

from fastapi import FastAPI
from pydantic import ValidationError

from bookings.fixtures import FixtureBookingLookup, load_business_fixtures
from core import health
from core.config import ConfigurationError, Settings, load_settings
from core.http_errors import register_error_handlers
from core.version import VERSION
from interpretation.provider_interface import InterpretationProvider
from investigation.investigate import BusinessServices
from payments.fixtures import FixturePaymentLookup, FixtureRefundLookup
from policies.library import PolicyLibrary, load_policy_library
from providers.openai_provider import build_openai_provider
from providers.replay_provider import ReplayInterpretationProvider
from tickets import router as tickets_router
from tickets.schemas import AnalyzeTicketRequest
from tickets.store import InMemoryTicketStore, TicketStore
from tickets.use_cases import create_ticket

API_V1_PREFIX = "/api/v1"


def build_interpretation_provider(settings: Settings) -> InterpretationProvider:
    if settings.llm_provider == "replay":
        return ReplayInterpretationProvider(settings.recordings_dir)
    if settings.llm_provider == "openai":
        return build_openai_provider(settings)
    raise ConfigurationError(f"Unknown LLM provider '{settings.llm_provider}'.")


def build_ticket_store(settings: Settings) -> TicketStore:
    """The in-memory store, seeded from the seed file. Seeds pass the same validation as the
    API; an invalid seed file stops startup instead of being half loaded."""
    store = InMemoryTicketStore()
    for request in load_seed_tickets(settings.seed_tickets):
        create_ticket(tickets_router.submission_from(request), store)
    return store


def build_business_services() -> BusinessServices:
    fixtures = load_business_fixtures()
    return BusinessServices(
        FixtureBookingLookup(fixtures),
        FixturePaymentLookup(fixtures),
        FixtureRefundLookup(fixtures),
    )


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
    business_services: BusinessServices | None = None,
    policy_library: PolicyLibrary | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    provider = interpretation_provider or build_interpretation_provider(settings)
    store = ticket_store if ticket_store is not None else build_ticket_store(settings)
    services = business_services or build_business_services()
    policies = policy_library or load_policy_library()

    app = FastAPI(title="SupportPilot API", version=VERSION)
    app.state.settings = settings
    app.state.interpretation_provider = provider
    app.state.ticket_store = store
    app.state.business_services = services
    app.state.policy_library = policies
    register_error_handlers(app)
    app.include_router(health.router, prefix=API_V1_PREFIX)
    app.include_router(tickets_router.router, prefix=API_V1_PREFIX)
    return app


app = create_app()
