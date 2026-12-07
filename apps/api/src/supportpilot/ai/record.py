"""Records replay files from real OpenAI runs (docs/adr/0008-replay-llm-provider.md).

    uv run python -m supportpilot.ai.record NAME --body "..." [--subject "..."]
    uv run python -m supportpilot.ai.record --refresh

The first form analyses one new synthetic ticket and writes `data/recordings/NAME.json`. The
second re-runs every existing recording's ticket with the current prompt and overwrites it;
use it after a prompt or taxonomy change. Both need the openai provider configured (each
ticket is one paid API call) and only accept synthetic tickets (docs/product/data-and-privacy.md).
"""

import argparse
import json
import sys
from pathlib import Path

from supportpilot.ai.openai_provider import OpenAIInterpretationProvider
from supportpilot.config import Settings, load_settings
from supportpilot.domain.errors import InterpretationError
from supportpilot.domain.models import TicketText
from supportpilot.domain.taxonomy import TAXONOMY_VERSION
from supportpilot.main import build_interpretation_provider


def record(provider: OpenAIInterpretationProvider, ticket: TicketText, path: Path) -> None:
    result = provider.interpret(ticket)
    recording = {
        "ticket": ticket.model_dump(mode="json"),
        "model": result.model,
        "prompt_version": result.prompt_version,
        "taxonomy_version": TAXONOMY_VERSION,
        "output": result.interpretation.model_dump(mode="json"),
    }
    path.write_text(json.dumps(recording, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _openai_provider(settings: Settings) -> OpenAIInterpretationProvider:
    provider = build_interpretation_provider(settings)
    if not isinstance(provider, OpenAIInterpretationProvider):
        raise SystemExit("Recording needs SUPPORTPILOT_LLM_PROVIDER=openai.")
    return provider


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", nargs="?", help="recording file name, without .json")
    parser.add_argument("--subject")
    parser.add_argument("--body")
    parser.add_argument("--refresh", action="store_true", help="re-record every recording")
    args = parser.parse_args(argv)

    settings = load_settings()
    if args.refresh:
        jobs = [
            (TicketText.model_validate(json.loads(path.read_text())["ticket"]), path)
            for path in sorted(settings.recordings_dir.glob("*.json"))
        ]
    elif args.name and args.body:
        path = settings.recordings_dir / f"{args.name}.json"
        if path.exists():
            parser.error(f"{path.name} exists; use --refresh to re-record it")
        jobs = [(TicketText(subject=args.subject, body=args.body), path)]
    else:
        parser.error("give NAME and --body, or --refresh")

    provider = _openai_provider(settings)
    failed = 0
    for ticket, path in jobs:
        try:
            record(provider, ticket, path)
            print(f"recorded {path.name}")
        except InterpretationError as error:
            failed += 1
            print(f"FAILED {path.name}: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
