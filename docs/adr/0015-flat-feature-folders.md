# 0015. Backend organised by feature, directly in apps/api

- **Status:** accepted (owner decision, 2026-12-08)
- **Date:** 2026-12-08

## Context

The backend was a `src/supportpilot/` package split by layer: `api`, `application`, `domain`, `ai`, `integrations` and `evaluation`. Each feature was spread over four or five folders. Understanding tickets meant opening `domain/tickets.py`, `application/tickets.py`, `integrations/memory_ticket_store.py`, `domain/ports.py` and `domain/errors.py`. Some file names said nothing about their contents (`domain/models.py`, `domain/ports.py`). The owner's priorities are that it's obvious where functionality lives, and that every folder has one understandable purpose.

## Decision

The backend is organised **by feature**, with each feature a top-level package directly in `apps/api/`:
- `core` (shared foundations);
- `tickets`, `interpretation`, `providers` and `investigation`;
- `bookings`, `payments` and `policies`;
- `evaluation`;
- `main.py`.

The project isn't built or installed as a package (`[tool.uv] package = false`). Commands run from `apps/api/`, which is how Python finds the packages: `uv run uvicorn main:app`, `uv run python -m evaluation.run`, and pytest with `pythonpath = ["."]`.

Inside a feature, file names say what a file holds:
- `models.py` holds data shapes;
- `service.py` holds use cases;
- `rules.py` and `ranking.py` hold pure logic;
- `store.py`, `fixtures.py` and `library.py` say where the data comes from;
- `router.py` and `schemas.py` hold the HTTP side.

The rules from ADR 0003 and the overview are unchanged:
- Interfaces sit next to their feature, and use cases depend on interfaces, not implementations.
- Only `main.py` chooses implementations.
- Pure logic has no I/O.
- `core` imports no feature.

Behaviour, the API contract and the OpenAPI schema are unchanged. The version shown by the health endpoint is read from `pyproject.toml`, now that there's no installed package to read it from.

The paths named in ADRs 0009 and 0013 (`domain/ports.py`) are historical. Those interfaces now live with their features, for example `tickets/store.py`.

## Alternatives

- **Keep the layered `src/supportpilot/` package.** Each layer is uniform, but every feature is spread over many folders, which is the problem this decision solves.
- **Feature folders inside `src/supportpilot/`.** This keeps a namespace (`supportpilot.tickets`) and an installable package, so import names can't collide with installed libraries. It costs a level of nesting that the owner chose to remove.
- **One `business/` folder for bookings, payments and refunds.** The records and the fixture loader stay together, but it doesn't match how people look for "payments". The owner chose separate `bookings/` and `payments/` folders.

## Consequences

- **Easier:**
  - One folder per feature.
  - The file names are the same in every feature.
  - The interfaces and errors of a feature are next to it.
- **Top-level package names are generic** (`core`, `tickets`, `providers`). A future dependency that ships a top-level package with one of these names would clash. Check for this when adding dependencies. Moving everything under a namespace package fixes it if it ever happens.
- **Commands must run from `apps/api/`.** This is already how every documented command runs.
- **`bookings` and `payments` depend on each other through the fixture loader** (`bookings/fixtures.py`), which validates payments and refunds against bookings. The loader could be split per folder later; that changes test setup, so it wasn't part of this move.
- Old commands (`python -m supportpilot.…`) are written into evaluation reports generated before this change. Rerunning a report regenerates its text with the new command.
