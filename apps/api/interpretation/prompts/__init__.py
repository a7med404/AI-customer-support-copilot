"""Prompts for the interpretation providers, kept apart from the provider code.

Each prompt is a Markdown file in this folder, named after its version. A prompt's wording is
part of its version: results, recordings and evaluation runs record which version produced
them, so any change to a prompt file needs a new file and version, never an edit in place.

The analysis prompt's labels follow docs/product/ticket-taxonomy.md; a test checks that every
label value in the code's taxonomy appears in it.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from interpretation.models import TicketText

ANALYZE_PROMPT_VERSION = "analyze-v2"
"""Version of the ticket-analysis prompt (`<version>.md` in this folder). Recordings and results
are tied to it. (`analyze-v1` was the version label of the hand-written replay fixtures made
before any real prompt existed; it has no prompt file.)"""

_PROMPTS_DIR = Path(__file__).parent


@dataclass(frozen=True)
class Prompt:
    version: str
    instructions: str


def load_prompt(version: str) -> Prompt:
    path = _PROMPTS_DIR / f"{version}.md"
    return Prompt(version=version, instructions=path.read_text(encoding="utf-8"))


ANALYZE_PROMPT = load_prompt(ANALYZE_PROMPT_VERSION)


def render_ticket(ticket: TicketText) -> str:
    """The ticket as model input: its text only, never email or business data.

    JSON rather than tags around raw text: escaping means the customer's text can't close
    the ticket early and pose as instructions.
    """
    return json.dumps({"subject": ticket.subject, "body": ticket.body}, ensure_ascii=False)
