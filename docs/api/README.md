# API contracts

All endpoints live under `/api/v1` on the FastAPI backend. The Nuxt agent workspace and Swagger are both clients. **Rule:** no endpoint is implemented and no workspace view is built until its contract here is approved ([ADR 0010](../adr/0010-nuxt-agent-workspace.md)).

| Endpoint | Purpose | Contract | Milestone |
|---|---|---|---|
| `GET /api/v1/health` | Liveness check; lets the workspace confirm the backend is reachable | PROPOSED, below | 1 |
| `POST /api/v1/tickets/analyze` | Stateless analysis of one ticket; used by the Milestone 1 ticket submission page | PROPOSED: [tickets-analyze.md](tickets-analyze.md) | 1 (validation) → 2 → 3 |
| Ticket inbox endpoints (create, list, get, analyse a stored ticket) | Feed the inbox and ticket view | NOT WRITTEN; depends on D11 and D14 | 2 |
| Draft endpoints (generate, edit, get) | Suggested response | NOT WRITTEN; outline below; depends on D18 | 4 |
| Draft decision endpoint (approve, reject) | Human approval | NOT WRITTEN; outline below; depends on D16, D18 | 4 |

## `GET /api/v1/health` — PROPOSED

Response `200 OK`:

```json
{ "status": "ok", "version": "0.1.0", "llm_provider": "openai" }
```

- `version`: the backend package version.
- `llm_provider`: `openai` or `replay`, so the workspace can show a "replay mode" banner and nobody mistakes recorded results for live ones ([ADR 0008](../adr/0008-replay-llm-provider.md)).
- Contains no secrets, configuration values or model keys.

## Ticket inbox endpoints — outline only

The inbox needs tickets that persist between requests, which the stateless analyze endpoint doesn't provide. Until D11 (ticket storage) and D14 (conversation model) are decided, this is an outline, not a contract:

- `POST /api/v1/tickets`: submit a ticket (same validation as the analyze request).
- `GET /api/v1/tickets`: list tickets for the inbox, with final priority once analysed.
- `GET /api/v1/tickets/{id}`: one ticket with its latest analysis.
- `POST /api/v1/tickets/{id}/analysis`: analyse a stored ticket using the same `analyze_ticket` use case as the stateless endpoint, so there's one implementation of the pipeline.

The contract must be written and approved at the start of Milestone 2, before the inbox is built.

## Draft endpoints — outline only

Follows the [draft lifecycle](../architecture/draft-lifecycle.md) (D18). To be written as a contract at the start of Milestone 4:

- `POST /api/v1/tickets/{id}/drafts`: generate a draft (version 1) from the ticket's latest analysis.
- `GET /api/v1/drafts/{draft_id}`: the draft with all versions and the decision, if any.
- `POST /api/v1/drafts/{draft_id}/versions`: save an agent edit as a new version; the backend re-runs the fact check. Refused after a decision.
- `POST /api/v1/drafts/{draft_id}/decision`: approve a named version (with acknowledged flags if it has any) or reject with a reason. Refused if the draft already has a decision.

There is no send endpoint.
