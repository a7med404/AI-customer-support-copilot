# SupportPilot API

FastAPI backend for SupportPilot. Specification: [`docs/`](../../docs/) at the repository root; contracts in [`docs/api/`](../../docs/api/README.md).

Requires [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if needed.

## Commands

Run from `apps/api/`:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Run the API (with reload) | `uv run uvicorn supportpilot.main:app --reload` |
| Run all tests | `uv run pytest` |
| Run one test file | `uv run pytest tests/unit/test_analyze_ticket_request.py` |
| Run tests matching a name | `uv run pytest -k booking_reference` |
| Lint | `uv run ruff check .` |
| Check formatting | `uv run ruff format --check .` |
| Format | `uv run ruff format .` |

## Settings

Copy [`.env.example`](.env.example) to `.env` (git-ignored); the API reads it at startup, and real environment variables override it. Restart the API after changing it: `--reload` only watches code. All settings are documented in `src/supportpilot/config.py`. The tests ignore `.env` and shell settings. The default provider is `replay`, which needs no key. With `SUPPORTPILOT_LLM_PROVIDER=openai`, `OPENAI_API_KEY` and `SUPPORTPILOT_OPENAI_MODEL` are required, and every analysis is one paid OpenAI call.

## Prompts and replay recordings

The analysis prompt is `src/supportpilot/ai/prompts/<version>.md`; the current version is `ANALYZE_PROMPT_VERSION` in `src/supportpilot/ai/__init__.py`. A changed prompt is a new file and version, never an edit to a committed one.

Replay recordings (`data/recordings/`) are real OpenAI runs of synthetic tickets. With the openai provider configured:

| Task | Command |
|---|---|
| Record a new synthetic ticket | `uv run python -m supportpilot.ai.record NAME --subject "..." --body "..."` |
| Re-record every recording after a prompt or taxonomy change | `uv run python -m supportpilot.ai.record --refresh` |

With the API running: health at <http://127.0.0.1:8000/api/v1/health>, Swagger (developer tool) at <http://127.0.0.1:8000/docs>.

## Layout

```
src/supportpilot/
├── main.py            # app factory; chooses the interpretation provider
├── config.py          # settings from the environment and .env
├── api/               # HTTP endpoints, request/response schemas, error mapping
├── application/       # use cases (analyze_ticket)
├── domain/            # taxonomy, models, provider interface, validation
├── ai/                # OpenAI and replay providers, prompts, recording command
├── integrations/      # in-memory ticket store (ADR 0013)
└── evaluation/        # dataset, metrics, keyword baseline, runner
tests/
├── unit/
└── integration/       # HTTP endpoints via TestClient
```
