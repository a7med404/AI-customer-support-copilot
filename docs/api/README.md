# API contracts

All endpoints live under `/api/v1` on the FastAPI backend. The Nuxt agent workspace and Swagger are both clients. **Rule:** no endpoint is implemented and no workspace view is built until its contract here is approved ([ADR 0010](../adr/0010-nuxt-agent-workspace.md)).

| Endpoint | Purpose | Contract | Milestone |
|---|---|---|---|
| `GET /api/v1/health` | Liveness check; lets the workspace confirm the backend is reachable | PROPOSED, below | 1 |
| `POST /api/v1/tickets/analyze` | Stateless analysis of one ticket; used by the Milestone 1 ticket submission page | APPROVED (with D1): [tickets-analyze.md](tickets-analyze.md) | 1 (validation) → 2 → 3 |
| Ticket inbox endpoints (create, list, get, analyse a stored ticket) | Feed the inbox and ticket view | APPROVED: [tickets-inbox.md](tickets-inbox.md) | 2 |
| Investigation sections of the analysis (`verified_facts`, `claim_checks`, `policies`) | Trusted facts and policies for both analysis endpoints | Delivered, part of [tickets-analyze.md](tickets-analyze.md): investigation runs inside the analysis, with no separate endpoint ([D19](../architecture/investigation.md)) | 3 |
| Draft endpoints (generate, edit, get) | Suggested response | NOT WRITTEN; outline below; depends on D18 | 4 |
| Draft decision endpoint (approve, reject) | Human approval | NOT WRITTEN; outline below; depends on D16, D18 | 4 |

## `GET /api/v1/health` — PROPOSED

Response `200 OK`:

```json
{ "status": "ok", "version": "2026.50.1", "llm_provider": "openai" }
```

- `version`: the backend package version.
- `llm_provider`: `openai` or `replay`, so the workspace can show a "replay mode" banner and nobody mistakes recorded results for live ones ([ADR 0008](../adr/0008-replay-llm-provider.md)).
- Contains no secrets, configuration values or model keys.

## Frontend integration

**DECIDED (D12):** the workspace reaches the backend through Nuxt server routes, with TypeScript types generated from the backend's OpenAPI schema.

- **Proxy.** The browser calls the Nuxt app at the same paths (`/api/v1/...`). A Nuxt server route (in `apps/web/server/`) forwards each call to the backend unchanged, so request and response bodies are exactly the ones in these contracts. The backend's base URL, and any API key needed for public deployment (D7), live in server-only runtime configuration and never reach the browser. No CORS configuration is needed.
- **Types.** TypeScript types for every request, response, error and enum are generated from the backend's OpenAPI schema with `openapi-typescript` (a development dependency of `apps/web`) into `apps/web/types/`. A script in `scripts/` regenerates them; a check fails when the committed types are out of date, so the two applications can't drift silently.
- **Request bodies** are sent exactly as specified: for analyze, the flat ticket object, built 1:1 from the submission form's fields.
- **Validation errors:** each `error.fields[].field` names a request field, which the form uses to place the message next to that field.
- **Display mappings** for enums (for example next-action labels) live in the workspace and are defined in the contract that introduces the enum ([next-action labels](tickets-analyze.md#decisionnext_actionaction)). A workspace test iterates over each generated enum and fails if a value has no mapping.

## Draft endpoints — outline only

Follows the [draft lifecycle](../architecture/draft-lifecycle.md) (D18). To be written as a contract at the start of Milestone 4:

- `POST /api/v1/tickets/{id}/drafts`: generate a draft (version 1) from the ticket's latest analysis.
- `GET /api/v1/drafts/{draft_id}`: the draft with all versions and the decision, if any.
- `POST /api/v1/drafts/{draft_id}/versions`: save an agent edit as a new version; the backend re-runs the fact check. Refused after a decision.
- `POST /api/v1/drafts/{draft_id}/decision`: approve a named version (with acknowledged flags if it has any) or reject with a reason. Refused if the draft already has a decision.

An approved draft is approved inside SupportPilot and nothing more. There is no send endpoint, send field or send button, and no endpoint changes a draft after its decision.
