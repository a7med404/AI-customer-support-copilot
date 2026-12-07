"""Prompts for the interpretation providers, kept apart from the provider code.

A prompt has a version: results, recordings and evaluation runs record which prompt produced
them, so a changed prompt must get a new version.

Only a setup placeholder exists so far. It proves the OpenAI integration (credentials,
network, error handling, output validation) without pretending to analyse anything: it asks
for an empty object, which the output contract rejects, so every call ends in
`llm_invalid_output`. The real analysis prompt replaces it.
"""

from dataclasses import dataclass

from supportpilot.domain.models import TicketText


@dataclass(frozen=True)
class Prompt:
    version: str
    instructions: str


SETUP_PLACEHOLDER_PROMPT = Prompt(
    version="setup-placeholder",
    instructions=(
        "This is a connectivity check, not an analysis. "
        "Reply with an empty JSON object, {}, and nothing else."
    ),
)


def render_ticket(ticket: TicketText) -> str:
    """The ticket as model input: its text only, never email or business data."""
    subject = ticket.subject or "(no subject)"
    return f"Subject: {subject}\n\nMessage:\n{ticket.body}"
