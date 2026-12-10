# Architecture overview

Status: the shape is DECIDED through ADRs 0003–0005 and 0007–0010: a monorepo with a Nuxt.js + TypeScript agent workspace (`apps/web`) and one FastAPI backend process (`apps/api`) with layered modules, a fixed analysis pipeline, in-process mocks, a replay provider and in-memory approval state; the workspace reaches the backend through a Nuxt server proxy with generated types (D12). Module and file names are PROPOSED; ticket storage before persistence (D11) and the draft lifecycle (D18) are OPEN. Nothing is implemented. How facts, policies and the LLM interact is in [Grounding](grounding.md); risks are in [Security](../security.md).

## System context

```mermaid
flowchart LR
    agent([Support agent])
    subgraph fe[Agent workspace: Nuxt.js + TypeScript]
        ui[Pages and components<br/>inbox, ticket view, analysis,<br/>facts, policies, next action, draft]
        server[Nuxt server routes<br/>API proxy, D12]
    end
    subgraph be[SupportPilot backend: one FastAPI process]
        api[REST API /api/v1<br/>+ Swagger for developers]
        mocks[Mock booking, payment<br/>and refund services]
        policies[Policy retriever]
    end
    llm[(OpenAI API)]
    data[(Synthetic data, ParkFly policies,<br/>recordings: data folder)]
    helpdesk[Helpdesk adapter<br/>future, not in MVP]

    agent --> ui --> server --> api
    api -- ticket text only --> llm
    api --> mocks --> data
    api --> policies --> data
    helpdesk -. future .-> api
```

- **Two independent applications, one repository:** `apps/web` (Nuxt workspace) and `apps/api` (FastAPI backend). This is a frontend and its API, not microservices ([ADR 0010](../adr/0010-nuxt-agent-workspace.md)). The backend stays one process: no database until Milestone 6, no queue, no separate services.
- **Ownership (DECIDED):** the backend owns business rules, AI orchestration, verified facts and approval validation. The frontend owns presentation, user interactions and API communication. Business rules are never duplicated in TypeScript.
- **Swagger** is a developer tool. Agents use the workspace.
- The only external call is to OpenAI, and it only receives synthetic ticket text ([data and privacy](../product/data-and-privacy.md)).
- Mock business services run **in-process** behind interfaces ([ADR 0005](../adr/0005-tech-stack.md)). Policies are documents searched in memory; there is no policy API.
- Without an OpenAI key, the replay provider serves recorded responses for known tickets ([ADR 0008](../adr/0008-replay-llm-provider.md)), which also lets the workspace be developed without a key.
- Nothing leaves the system towards customers ([ADR 0002](../adr/0002-human-in-the-loop-assist.md)).

## Repository layout

The top level (`apps/api/`, `apps/web/`, `evaluation/`, `docs/`, `scripts/`) is the owner's structure (D17, DECIDED; data placement in [ADR 0016](../adr/0016-data-lives-with-its-owner.md)). Folders inside each application are PROPOSED.

```
.
├── apps/
│   ├── api/                     # FastAPI backend (uv project)
│   │   ├── pyproject.toml
│   │   ├── main.py              # app factory, wires dependencies
│   │   ├── core/                # settings (incl. rule thresholds, D9), taxonomy, shared types, errors, health
│   │   ├── tickets/             # ticket endpoints and schemas, inbox use cases, ticket store
│   │   │   └── data/            # inbox seed tickets
│   │   ├── interpretation/      # interpretation models, output validation, prompts, provider interface
│   │   ├── providers/           # OpenAI and replay providers
│   │   │   └── recordings/      # replay provider recordings
│   │   ├── investigation/       # facts, claim checks, investigation rules and orchestration
│   │   ├── decision/            # final priority and next action: situation, R6 matcher, rules (pure)
│   │   ├── bookings/            # booking records, service interface, fixtures
│   │   │   └── data/            # car parks, bookings, simulated failures
│   │   ├── payments/            # payment and refund records, service interfaces, fixtures
│   │   │   └── data/            # payments, refunds
│   │   ├── policies/            # policy models, ranking, policy library
│   │   │   └── data/            # ParkFly policy documents with category tags
│   │   ├── evaluation/          # keyword baseline, evaluation runner
│   │   └── tests/               # one folder per feature, mirroring the code; api/ for HTTP endpoint
│   │                            # tests with a fake or replay provider
│   └── web/                     # Nuxt.js + TypeScript agent workspace
│       ├── nuxt.config.ts
│       ├── app/                 # the application (Nuxt 4 layout)
│       │   ├── app.vue
│       │   ├── pages/           # index (inbox), tickets/new (submission), tickets/[id]
│       │   ├── components/      # app/ (shell), inbox/, ticket/, shared/ (used by several pages)
│       │   ├── composables/     # API actions, backend health, page trail
│       │   ├── layouts/         # the workspace layout
│       │   ├── utils/           # display labels, API errors, request building
│       │   └── assets/          # CSS
│       ├── server/api/          # proxy routes to the backend (D12)
│       ├── types/               # API types generated from the backend's OpenAPI schema with openapi-typescript (D12)
│       └── tests/               # Vitest + @nuxt/test-utils component tests; Playwright end-to-end tests (D15)
├── evaluation/                  # project-wide evaluation assets
│   ├── datasets/                # development, held-out and adversarial sets (JSONL)
│   ├── results/                 # machine-written run folders (manifest, predictions, metrics)
│   └── reports/                 # human-readable reports and comparisons
├── scripts/                     # developer scripts: seeded synthetic-data generation, recording refresh
├── docs/
├── CLAUDE.md, README.md, CONTRIBUTING.md
└── docker-compose.yml           # Milestone 7
```

This is a target, not a scaffold to create up front: each folder is created by the first task that needs it.

**Who owns which data** ([ADR 0016](../adr/0016-data-lives-with-its-owner.md)): data a backend module reads at runtime lives in that module, and its path is resolved from the module's own file, never from the working directory. Evaluation assets are project-wide and live in `evaluation/`, because they measure the system as a whole rather than belong to one module.

To see how these folders work together on a real request, read the [code walkthrough](code-walkthrough.md).

### Backend dependency rules

The backend is organised by feature, one folder each, directly in `apps/api/` ([ADR 0015](../adr/0015-flat-feature-folders.md)).

```mermaid
flowchart LR
    interpretation --> core
    providers --> interpretation
    tickets --> interpretation & decision
    investigation --> interpretation & bookings & payments
    decision --> interpretation & investigation & bookings & payments
    bookings <--> payments
    policies --> core
    evaluation --> tickets & providers
    main --> tickets & providers & core
```

- `core` imports no feature. Every feature may use it.
- `decision` is pure: it reads the interpretation and the investigation's models (and the booking and payment data they carry) and never calls a service, a provider or FastAPI ([design](decision-engine.md)). The `tickets` use case calls it after the investigation (`record_analysis`); the router only maps its result into the response.
- Pure logic (models, `rules.py`, `ranking.py`, interpretation validation) has no I/O, no FastAPI and no OpenAI SDK, and is tested without mocks.
- Use cases (`tickets/use_cases.py`, `interpretation/analyze.py`, `investigation/investigate.py`) depend on **interfaces** that sit next to their feature: the provider interface in `interpretation/provider_interface.py`, the booking, payment and refund lookups in `bookings/lookup.py` and `payments/lookups.py`, the policy library and ticket store in their own modules. Never on an implementation. `main.py` plugs in real implementations; tests plug in fakes.
- `bookings` and `payments` depend on each other only through the fixture loader (`bookings/fixtures.py`), which checks every payment and refund against its booking. Their models don't.
- Routers (`tickets/router.py`, `core/health.py`) only translate HTTP to the use case and back. No business logic.
- The OpenAI SDK is imported only in the OpenAI provider.

### Frontend rules

- TypeScript throughout; Vue single-file components with Nuxt conventions. No React.
- Components render data from the API; they contain no business rules.
- Each trust level has its own clearly labelled area: AI interpretation, verified facts (with unknowns shown), policies, decision. The labels come from the response's `source` fields.
- Customer and LLM text is rendered as text (interpolation), never as HTML.
- A view is built only after the API contract it uses is approved ([API contracts](../api/README.md)).
- The frontend owns presentation, user interactions and API communication only. Approval validation (for example "a flagged draft needs acknowledgement") is enforced by the backend; the workspace may show the same requirement, but the backend's answer is authoritative.
- Keep the interface focused: no dashboards or administration screens.
- API calls go through the Nuxt server proxy and use the generated types; request bodies match the contracts exactly (for analyze, the flat ticket object). See [frontend integration](../api/README.md#frontend-integration).
- Enum display mappings (for example next-action labels) live in the workspace, with a test that fails when an enum value has no mapping.
- No send action exists anywhere: approved means approved inside SupportPilot.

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
| Policy retriever | Category filter plus lexical ranking, in memory ([Policy retrieval](policy-retrieval.md)) | [ADR 0005](../adr/0005-tech-stack.md), [ADR 0014](../adr/0014-investigation-provenance-and-claim-checks.md) |
| Ticket store | Holds tickets and their latest analysis for the inbox, in memory until Milestone 6 | [ADR 0013](../adr/0013-in-memory-ticket-store.md) |
| Draft store | Draft versions and decisions ([lifecycle](draft-lifecycle.md)), in memory until Milestone 6 | [ADR 0009](../adr/0009-approval-state-before-persistence.md), [ADR 0011](../adr/0011-draft-lifecycle.md) |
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
