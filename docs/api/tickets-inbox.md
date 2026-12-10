# Ticket inbox endpoints

Status: **APPROVED** by the owner (2026-12-07). Builds on D11 ([ADR 0013](../adr/0013-in-memory-ticket-store.md): in-memory ticket store) and D14 (one customer message per ticket). Milestone 2.

These endpoints feed the inbox (S18) and the ticket view. They store tickets and their latest analysis; the analysis itself is exactly the [analyze contract](tickets-analyze.md)'s response, produced by the same `analyze_ticket` use case.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/tickets` | Store a new ticket (not analysed yet) |
| `GET /api/v1/tickets` | List tickets for the inbox, in the order agents should work on them |
| `GET /api/v1/tickets/{ticket_id}` | One ticket with its latest analysis |
| `POST /api/v1/tickets/{ticket_id}/analysis` | Analyse a stored ticket and keep the result as its latest analysis |

`POST /api/v1/tickets/analyze` stays as it is: a stateless analysis for API clients, which stores nothing.

URLs carry only the ticket ID, never ticket content or customer details.

## The ticket

A ticket is one inbound customer message (D14) plus what SupportPilot knows about it.

| Field | Type | Meaning |
|---|---|---|
| `ticket_id` | string (UUID) | Assigned by the backend when the ticket is stored |
| `external_id` | string or null | As submitted |
| `channel` | `email`, `web_form` or `chat` | As submitted |
| `subject` | string or null | As submitted |
| `body` | string | The customer's message, as submitted |
| `customer_email` | string | As submitted |
| `received_at` | string (ISO 8601 with offset) | When the customer sent it, as submitted |
| `booking_reference` | string or null | As submitted (the reference the agent entered, not one the AI extracted) |
| `created_at` | string (ISO 8601, UTC) | When SupportPilot stored the ticket |
| `status` | `new` or `analysed` | See [Status](#status) |
| `latest_analysis` | object or null | The latest analysis: exactly an [analyze response](tickets-analyze.md#response-200-ok). `null` while `status` is `new` |

The submitted fields have the same rules and the same validation messages as the [analyze request](tickets-analyze.md#request).

### Status

| Value | Meaning | Workspace label |
|---|---|---|
| `new` | Stored, not analysed yet | Not analysed |
| `analysed` | Has a latest analysis | Analysed |

A failed analysis doesn't change the status. Draft and approval statuses arrive with their contracts in Milestone 4; adding a value is a contract change.

## `POST /api/v1/tickets`

Request: the same flat body as [`POST /api/v1/tickets/analyze`](tickets-analyze.md#request).

Response `201 Created`: the stored ticket, with `status: "new"` and `latest_analysis: null`. Storing doesn't analyse: analysis is a separate, explicit call, so storing a ticket never costs a model call.

## `GET /api/v1/tickets`

Response `200 OK`:

```json
{
  "tickets": [
    {
      "ticket_id": "3f0c9a52-6a8e-4c1e-9d0b-2b7f1e4a9c11",
      "external_id": "T-10293",
      "channel": "email",
      "subject": "Shuttle not here!!",
      "preview": "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for 40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!",
      "customer_email": "sam.devries@example.com",
      "received_at": "2026-12-06T07:42:00Z",
      "status": "analysed",
      "category": "arrival_access",
      "subcategory": "shuttle_not_arrived",
      "priority": { "level": "urgent", "source": "llm" }
    }
  ]
}
```

- `preview`: the first 160 characters of the body, with runs of whitespace collapsed to one space; `…` is appended when the body is longer.
- `category`, `subcategory` and `priority` come from the latest analysis; all three are `null` while the ticket is `new`.
- `priority.source` says where the level comes from. Every analysed ticket now has `rules`: the final priority after the escalation rules (the analysis's `decision.priority.final`). `llm` (the AI suggestion) was used by Milestone 2 analyses only. The workspace labels it accordingly ("Final").
- **Order (decided by the backend; the workspace shows it as given):**
  1. `new` tickets first, oldest `received_at` first: their urgency is unknown until they're analysed.
  2. Then analysed tickets by priority, `urgent`, `high`, `normal`, `low`; within a level, oldest `received_at` first (waiting longest). The priority is the final priority (`source: rules`), where only R1 and R2 reach `urgent`: an AI suggestion of `urgent` alone sorts as `high`, and spam sorts as `low`.
- No pagination or filtering: the store is demo-scale (at most 1,000 tickets, [ADR 0013](../adr/0013-in-memory-ticket-store.md)).

## `GET /api/v1/tickets/{ticket_id}`

Response `200 OK`: the full [ticket](#the-ticket), including `latest_analysis`.

## `POST /api/v1/tickets/{ticket_id}/analysis`

No request body. Runs the analysis on the stored ticket's text, exactly as the stateless endpoint does, and stores the result as the ticket's latest analysis (replacing any earlier one; history arrives with persistence).

Response `200 OK`: the [analyze response](tickets-analyze.md#response-200-ok). The ticket's `status` becomes `analysed`.

When the analysis fails, nothing is stored: the ticket keeps its status and any earlier analysis, and the response is the analyze contract's error (`no_replay_recording`, `llm_unavailable`, `llm_invalid_output`, `internal_error`).

## Errors

Same body shape and codes as the [analyze contract](tickets-analyze.md#errors), plus:

| Status | `code` | When |
|---|---|---|
| `404` | `ticket_not_found` | No ticket with this `ticket_id` (also after a restart: the store is in memory) |
| `409` | `ticket_store_full` | `POST /api/v1/tickets` when the store already holds 1,000 tickets |

A `ticket_id` that isn't a UUID is `ticket_not_found` too, so the response never reveals how IDs are made.

## Seed tickets

At startup the store loads the synthetic tickets in `apps/api/tickets/data/seed-tickets.json` as `new` tickets. They include the tickets that have replay recordings, so the inbox works end to end without an OpenAI key, and at least one without a recording, so the workspace's `no_replay_recording` state can be seen. The seed file is separate from the evaluation dataset.

## Workspace use

- **Inbox** (`/`): `GET /api/v1/tickets`, shown in the order given, grouped by status wherever the status changes ("Not analysed", "Analysed"). Each row shows the subject, the preview, the customer, the channel and, once analysed, the priority labelled by its source and the category, and links to the ticket view. In replay mode a "How this demo works" band above the list explains the demo and keys the sign plates.
- **Ticket view** (`/tickets/{ticket_id}`): `GET /api/v1/tickets/{ticket_id}`. It shows the workspace with the latest analysis, or an "Analyse ticket" action while the ticket is `new`, which calls `POST …/analysis`. The page survives a refresh: the ticket comes from the backend.
- **New ticket** (`/tickets/new`): `POST /api/v1/tickets`, then `POST …/analysis`, then the ticket view. A failed analysis still leaves the stored ticket, so the agent lands on its ticket view with the error and can retry.
- The current `/analyses/{analysis_id}` page and the browser-only analysis store are removed: the ticket view replaces them.
