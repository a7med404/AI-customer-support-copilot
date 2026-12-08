# SupportPilot API

FastAPI backend for SupportPilot. Specification: [`docs/`](../../docs/) at the repository root; contracts in [`docs/api/`](../../docs/api/README.md).

Requires [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if needed.

## Commands

Run from `apps/api/`:

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Run the API (with reload) | `uv run uvicorn main:app --reload` |
| Run all tests | `uv run pytest` |
| Run one test file | `uv run pytest tests/tickets/test_analyze_ticket_request.py` |
| Run tests matching a name | `uv run pytest -k booking_reference` |
| Lint | `uv run ruff check .` |
| Check formatting | `uv run ruff format --check .` |
| Format | `uv run ruff format .` |

## Settings

Copy [`.env.example`](.env.example) to `.env` (git-ignored); the API reads it at startup, and real environment variables override it. Restart the API after changing it: `--reload` only watches code. All settings are documented in `core/config.py`. The tests ignore `.env` and shell settings. The default provider is `replay`, which needs no key. With `SUPPORTPILOT_LLM_PROVIDER=openai`, `OPENAI_API_KEY` and `SUPPORTPILOT_OPENAI_MODEL` are required, and every analysis is one paid OpenAI call.

## Prompts and replay recordings

The analysis prompt is `interpretation/prompts/<version>.md`; the current version is `ANALYZE_PROMPT_VERSION` in `interpretation/prompts/__init__.py`. A changed prompt is a new file and version, never an edit to a committed one.

Replay recordings (`providers/recordings/`) are real OpenAI runs of synthetic tickets. With the openai provider configured:

| Task | Command |
|---|---|
| Record a new synthetic ticket | `uv run python -m providers.record_replays NAME --subject "..." --body "..."` |
| Re-record every recording after a prompt or taxonomy change | `uv run python -m providers.record_replays --refresh` |

With the API running: health at <http://127.0.0.1:8000/api/v1/health>, Swagger (developer tool) at <http://127.0.0.1:8000/docs>.

## Layout

One folder per feature, directly in `apps/api/` ([ADR 0015](../../docs/adr/0015-flat-feature-folders.md)). Commands run from this folder, which is how Python finds the packages; the backend isn't installed as a package.

```
apps/api/
├── main.py            # app factory: chooses the provider and store, registers the routes
├── core/              # shared: settings, taxonomy, value types, errors, HTTP error mapping, health
├── tickets/           # ticket endpoints and schemas, stored tickets, inbox use cases, ticket store
│   └── data/          #   inbox seed tickets
├── interpretation/    # the AI's reading of a ticket: models, output validation, prompts, provider interface
├── providers/         # LLM providers: OpenAI, replay, and the recording command
│   └── recordings/    #   replay recordings
├── investigation/     # investigation results, the rules behind them, and the orchestration
├── bookings/          # booking records, the booking service interface, the fixture loader
│   └── data/          #   car parks, bookings, simulated failures
├── payments/          # payment and refund records, their service interfaces and fixtures
│   └── data/          #   payments, refunds
├── policies/          # policy models, lexical ranking, the Markdown policy library
│   └── data/          #   policy documents
├── evaluation/        # evaluation code; its datasets, results and reports are in <repo>/evaluation/
└── tests/             # one folder per feature, like the code: core/, tickets/, interpretation/,
                       # providers/, investigation/, bookings_and_payments/, policies/, evaluation/;
                       # api/ holds the HTTP endpoint tests (TestClient), support/ shared helpers
```

Inside a feature, file names say what a file holds: `models.py` (data shapes), `use_cases.py` or a verb-named file such as `analyze.py` and `investigate.py` (use cases), `rules.py` or `ranking.py` (pure logic), `lookup.py`, `store.py` or `library.py` (an interface for getting data, sometimes with its in-memory implementation), `fixtures.py` (mocks over synthetic data), and `router.py` and `schemas.py` (HTTP). [Code walkthrough](../../docs/architecture/code-walkthrough.md) follows one ticket through these files. Interfaces sit next to their feature; only `main.py` chooses implementations.

Data a module reads at runtime lives in that module and is found from the module's own location, so commands work from any working directory ([ADR 0016](../../docs/adr/0016-data-lives-with-its-owner.md)).
