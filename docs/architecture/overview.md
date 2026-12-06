# Architecture overview

Status: the shape is DECIDED through ADRs 0003–0005 and 0007–0010: a Nuxt.js + TypeScript agent workspace in front of one FastAPI backend process with layered modules, a fixed analysis pipeline, in-process mocks, a replay provider and in-memory approval state. The repository layout, module names, ticket storage before persistence (D11) and the frontend–backend integration (D12) are PROPOSED or OPEN. Nothing is implemented. How facts, policies and the LLM interact is in [Grounding](grounding.md); risks are in [Security](../security.md).

## System context

```mermaid
flowchart LR
    agent([Support agent])
    subgraph fe[Agent workspace: Nuxt.js + TypeScript]
        ui[Pages and components<br/>inbox, ticket view, analysis,<br/>facts, policies, next action, draft]
        server[Nuxt server routes<br/>API proxy, proposed D12]
    end
    subgraph be[SupportPilot backend: one FastAPI process]
        api[REST API /api/v1<br/>+ Swagger for developers]
        mocks[Mock booking, payment<br/>and refund services]
        policies[Policy retriever]
    end
    llm[(OpenAI API)]
    data[(Synthetic data, ParkFly policies,<br/>recordings: backend data folder)]
    helpdesk[Helpdesk adapter<br/>future, not in MVP]

    agent --> ui --> server --> api
    api -- ticket text only --> llm
    api --> mocks --> data
    api --> policies --> data
    helpdesk -. future .-> api
```

- **Two applications, one repository:** the Nuxt workspace and the FastAPI backend. This is a frontend and its API, not microservices ([ADR 0010](../adr/0010-nuxt-agent-workspace.md)). The backend stays one process: no database until Milestone 7, no queue, no separate services.
- **The workspace displays; the backend decides.** Priority, escalation, next action and all business rules are computed only in the backend.
- **Swagger** is a developer tool. Agents use the workspace.
- The only external call is to OpenAI, and it only receives synthetic ticket text ([data and privacy](../product/data-and-privacy.md)).
- Mock business services run **in-process** behind interfaces ([ADR 0005](../adr/0005-tech-stack.md)). Policies are documents searched in memory; there is no policy API.
- Without an OpenAI key, the replay provider serves recorded responses for known tickets ([ADR 0008](../adr/0008-replay-llm-provider.md)), which also lets the workspace be developed without a key.
- Nothing leaves the system towards customers ([ADR 0002](../adr/0002-human-in-the-loop-assist.md)).

## Repository layout — PROPOSED (D17)

```
.
├── backend/                     # FastAPI service (uv project)
│   ├── pyproject.toml
│   ├── src/supportpilot/
│   │   ├── main.py              # app factory, wires dependencies
│   │   ├── config.py            # settings from environment, incl. rule thresholds (D9)
│   │   ├── api/v1/              # routes and HTTP schemas
│   │   ├── application/         # use cases: analyze_ticket, later drafts and approvals
│   │   ├── domain/              # taxonomy, models, escalation rules, next-action table, ports
│   │   ├── ai/                  # openai_provider, replay_provider, prompts/, schemas, telemetry
│   │   ├── integrations/        # mock business services, policy search, in-memory stores
│   │   └── evaluation/          # keyword baseline, evaluation runner
│   ├── data/
│   │   ├── business/            # synthetic bookings, payments, refunds
│   │   ├── policies/            # ParkFly policy documents with category tags
│   │   ├── recordings/          # replay provider recordings
│   │   └── evaluation/          # development, held-out and adversarial sets (JSONL)
│   └── tests/
│       ├── unit/                # domain rules, validation, decision table
│       ├── integration/         # API endpoints with fake or replay provider
│       └── evaluation/          # opt-in runs against the real LLM
├── frontend/                    # Nuxt.js + TypeScript agent workspace
│   ├── nuxt.config.ts
│   ├── app.vue
│   ├── pages/                   # inbox (index), tickets/[id]
│   ├── components/              # ticket list, analysis panel, facts panel, policies, next action, draft editor
│   ├── composables/             # API access (useTickets, useAnalysis, ...)
│   ├── server/api/              # proxy routes to the backend (D12)
│   ├── types/                   # API types generated from the backend's OpenAPI schema (D12)
│   └── tests/                   # component tests and end-to-end tests (tools: D15)
├── docs/
├── CLAUDE.md, README.md, CONTRIBUTING.md
└── docker-compose.yml           # Milestone 8
```

This is a target, not a scaffold to create up front: each folder is created by the first task that needs it. The empty `data/` and `tests/` folders currently at the repository root would move into `backend/`.

### Backend dependency rules

```mermaid
flowchart LR
    api --> application
    application --> domain
    ai --> domain
    integrations --> domain
    evaluation --> application
    main --> api & application & ai & integrations
```

- `domain` imports nothing from the project: no FastAPI, no OpenAI SDK. Rules and the decision table are pure functions, tested without mocks.
- `application` depends on the **interfaces** in `domain/ports.py` (LLM provider, business services, policy retriever, ticket store, draft store), never on `ai` or `integrations` directly. `main.py` plugs in real implementations; tests plug in fakes.
- `api` only translates HTTP to the use case and back. No business logic.
- The OpenAI SDK is imported only in the OpenAI provider.

### Frontend rules

- TypeScript throughout; Vue single-file components with Nuxt conventions. No React.
- Components render data from the API; they contain no business rules.
- Each trust level has its own clearly labelled area: AI interpretation, verified facts (with unknowns shown), policies, decision. The labels come from the response's `source` fields.
- Customer and LLM text is rendered as text (interpolation), never as HTML.
- A view is built only after the API contract it uses is approved ([API contracts](../api/README.md)).

## Request flow: analysing a ticket

```mermaid
sequenceDiagram
    actor Agent
    participant UI as Nuxt workspace
    participant API as FastAPI /api/v1
    participant UC as analyze_ticket
    participant LLM as LLMProvider
    participant Biz as Mock business services
    participant Pol as PolicyRetriever
    participant Dom as Domain rules

    Agent->>UI: open ticket
    UI->>API: request analysis
    API->>API: validate request (Pydantic)
    API->>UC: analyze(ticket)
    UC->>LLM: interpret(ticket text only)
    LLM-->>UC: Interpretation (validated)
    UC->>Biz: lookups by validated booking reference
    Biz-->>UC: verified / not_found / not_looked_up / unavailable
    UC->>Pol: search(category, ticket text)
    Pol-->>UC: PolicyPassages
    UC->>Dom: escalation rules + next-action table
    Dom-->>UC: Decision
    UC-->>API: TicketAnalysis
    API-->>UI: 200 (see API contract)
    UI-->>Agent: labelled panels: interpretation, facts, policies, decision
```

One LLM call per analysis ([ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md)). The analyze contract is in [`POST /api/v1/tickets/analyze`](../api/tickets-analyze.md); the endpoints the inbox and ticket view need are listed in [API contracts](../api/README.md).

## Components and their decisions

| Component | Responsibility | Decided in |
|---|---|---|
| Agent workspace | Inbox, ticket view, analysis panels, draft editing and approval | [ADR 0010](../adr/0010-nuxt-agent-workspace.md) |
| API layer | HTTP, validation, Swagger, error mapping | [ADR 0003](../adr/0003-standalone-api-with-adapters.md) |
| `analyze_ticket` use case | Runs the fixed pipeline | [ADR 0004](../adr/0004-grounding-and-untrusted-input.md), [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md) |
| Taxonomy | Labels, entities, rules, next-action table | [Ticket taxonomy](../product/ticket-taxonomy.md), [ADR 0006](../adr/0006-classification-and-escalation.md) |
| Escalation rules | Raise priority from labels and verified facts | [ADR 0006](../adr/0006-classification-and-escalation.md) |
| Next-action table | Pick one action, first match wins | [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md) |
| LLM provider | Structured interpretation, telemetry, retries | [ADR 0004](../adr/0004-grounding-and-untrusted-input.md), [ADR 0005](../adr/0005-tech-stack.md) |
| Replay provider | Recorded responses for keyless runs and deterministic tests; refused by the evaluation runner | [ADR 0008](../adr/0008-replay-llm-provider.md) |
| Mock business services | Read-only, in-process lookups over synthetic data | [ADR 0005](../adr/0005-tech-stack.md) |
| Policy retriever | Category filter plus lexical ranking, in memory | [ADR 0005](../adr/0005-tech-stack.md) |
| Ticket store | Holds tickets for the inbox before persistence | OPEN (D11) |
| Draft store | Drafts and decisions, in memory until Milestone 7 | [ADR 0009](../adr/0009-approval-state-before-persistence.md) |
| Evaluation | Keyword baseline and runner | [Evaluation strategy](../evaluation.md) |

## Failure behaviour

| Failure | Behaviour |
|---|---|
| Invalid request | `422` with field details |
| OpenAI timeout or transient error | Up to 2 retries with backoff, then `503 llm_unavailable` |
| LLM output fails validation | One corrective retry, then `502 llm_invalid_output` |
| Single invalid entity | Set to `null`, `invalid_entity_dropped` warning, analysis continues |
| Business lookup fails | Fact `unavailable`, warning, analysis continues |
| No relevant policy | Empty or low-score passages, `low_retrieval_relevance` warning |
| Missing configuration at startup | Process refuses to start with a clear message |
| Backend error shown in the workspace | The workspace shows the error code and message and keeps the ticket visible; it never shows a stale or partial analysis as if complete |
