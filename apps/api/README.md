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

Copy [`.env.example`](.env.example) to `.env` (git-ignored); the API reads it at startup, and real environment variables override it. Restart the API after changing it: `--reload` only watches code. All settings are documented in `src/supportpilot/config.py`. The tests ignore `.env` and shell settings. The default provider is `replay`, which needs no key. With `SUPPORTPILOT_LLM_PROVIDER=openai`, `OPENAI_API_KEY` and `SUPPORTPILOT_OPENAI_MODEL` are required; the OpenAI provider doesn't analyse tickets yet (it uses a setup placeholder prompt, so every analysis fails with `llm_invalid_output`).

With the API running: health at <http://127.0.0.1:8000/api/v1/health>, Swagger (developer tool) at <http://127.0.0.1:8000/docs>.

## Layout

```
src/supportpilot/
├── main.py            # app factory
└── api/v1/
    ├── health.py      # GET /api/v1/health
    └── schemas.py     # AnalyzeTicketRequest (the analyze request contract)
tests/
├── unit/              # request validation
└── integration/       # HTTP endpoints via TestClient
```
