# FastAPI patterns

**In one line:** thin route handlers, dependencies injected, one error format, and types generated for the frontend.

## Patterns used here
- **App factory:** `create_app(...)` in `apps/api/main.py` builds the app with its settings, provider, store, services and policy library, and stores them on `app.state`. Tests call it with fakes.
- **Dependencies:** `Depends(get_ticket_store)` and the like in `tickets/router.py` hand each handler what it needs. Handlers never create services.
- **Thin handlers:** each handler calls the use case with the same name (`use_cases.analyze_stored_ticket`) and maps the result to a response. No business rules live in routes.
- **One error format:** `core/http_errors.py` maps each known exception to a status and a code, and FastAPI's default 422 is replaced by the contract's shape, with `fields`. Clients branch on `error.code`, not on the status.
- **Sync handlers:** FastAPI runs them in a thread pool, which is why the in-memory store has a lock.
- **OpenAPI to TypeScript:** `pnpm api:types` generates `apps/web/types/api.d.ts`, and `api:types:check` fails when it's stale (D12).

## Common mistakes
- Logic in route handlers, which is hard to test without HTTP.
- Returning exception messages to clients: they can leak internals, or even keys.

## Related
[Interfaces](interfaces-and-composition-root.md) · [Pydantic patterns](pydantic-patterns.md) · [API contracts](../../docs/api/README.md)
