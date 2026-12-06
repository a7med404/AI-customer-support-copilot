# Architecture overview

Status: the shape (one process, layers, fixed pipeline, in-process mocks, replay provider, in-memory approval state) is DECIDED through ADRs 0003–0005 and 0007–0009; module and file names are PROPOSED. Nothing is implemented. The reasons behind each part are in the [ADRs](../adr/). How facts, policies and the LLM interact is in [Grounding](grounding.md); risks are in [Security](../security.md).

## System context

```mermaid
flowchart LR
    agent([Support agent])
    subgraph sp[SupportPilot: one FastAPI process]
        api[REST API + Swagger]
        mocks[Mock booking, payment<br/>and refund services]
        policies[Policy retriever]
    end
    llm[(OpenAI API)]
    data[(Synthetic data and ParkFly policies<br/>files in the data folder)]
    helpdesk[Helpdesk adapter<br/>future, not in MVP]

    agent -- analyse ticket, later approve drafts --> api
    api -- ticket text only --> llm
    api --> mocks
    api --> policies
    mocks --> data
    policies --> data
    helpdesk -. future .-> api
```

- One process, one deployable. No database until Milestone 6, no queue, no separate services.
- The only external call is to OpenAI, and it only receives synthetic ticket text ([data and privacy](../product/data-and-privacy.md)).
- Mock business services run **in-process** behind interfaces, not as HTTP services ([ADR 0005](../adr/0005-tech-stack.md)).
- Policies are documents searched in memory; there is no policy API.
- Without an OpenAI key, the replay provider serves recorded responses for known demo tickets ([ADR 0008](../adr/0008-replay-llm-provider.md)).
- Nothing leaves the system towards customers ([ADR 0002](../adr/0002-human-in-the-loop-assist.md)).

## Module layout (modular monolith)

```
src/supportpilot/
├── main.py               # FastAPI app factory, wires dependencies
├── config.py             # settings from environment, validated at startup, incl. rule thresholds (D9)
├── api/
│   └── v1/
│       ├── tickets.py    # POST /api/v1/tickets/analyze
│       └── schemas.py    # HTTP request/response models
├── application/
│   └── analyze_ticket.py # the use case: runs the pipeline in order
├── domain/
│   ├── taxonomy.py       # enums: category, subcategory, intent, sentiment, priority, next action
│   ├── models.py         # Ticket, Interpretation, VerifiedFact, PolicyPassage, Decision, Warning
│   ├── escalation.py     # escalation rules R1–R7 (pure functions)
│   ├── next_action.py    # next-action decision table (pure function)
│   └── ports.py          # interfaces: LLMProvider, BookingService, PaymentService, RefundService, PolicyRetriever, DraftStore (M4)
├── ai/
│   ├── openai_provider.py   # LLMProvider implementation using the OpenAI SDK
│   ├── replay_provider.py   # LLMProvider serving recorded responses (ADR 0008)
│   ├── prompts/             # versioned prompt files, e.g. analyze-v1.md
│   ├── schemas.py           # the structured-output schema for the LLM
│   └── telemetry.py         # model, latency, tokens, estimated cost per call
├── integrations/
│   ├── mock_business.py  # booking/payment/refund services reading data/business/*.json
│   ├── policy_search.py  # loads data/policies/*.md, lexical ranking
│   └── memory_store.py   # in-memory DraftStore, demo-only (M4, ADR 0009)
└── evaluation/
    ├── baseline.py       # keyword baseline classifier (M2)
    └── run.py            # runs datasets through the use case and scores the metrics

data/
├── business/             # bookings.json, payments.json, refunds.json (synthetic)
├── policies/             # ParkFly policy documents with category tags
├── recordings/           # replay provider recordings (ADR 0008)
└── evaluation/           # dev and held-out test sets, adversarial set (JSONL)

tests/
├── unit/                 # domain rules, validation, decision table
├── integration/          # API endpoint with fake LLM provider
└── evaluation/           # opt-in runs against the real LLM
```

This is a target, not a scaffold to create up front. Each module is created when the first task that needs it lands.

### Dependency rules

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
- `application` depends on the **interfaces** in `domain/ports.py`, never on `ai` or `integrations` directly. `main.py` plugs in the real implementations; tests plug in fakes.
- `api` only translates HTTP to the use case and back. No business logic.
- The OpenAI SDK is imported only in `ai/openai_provider.py`, so the provider stays replaceable.

## Request flow

```mermaid
sequenceDiagram
    actor Agent
    participant API as api/v1/tickets
    participant UC as analyze_ticket
    participant LLM as LLMProvider (OpenAI)
    participant Biz as Booking/Payment/Refund
    participant Pol as PolicyRetriever
    participant Dom as domain rules

    Agent->>API: POST /api/v1/tickets/analyze
    API->>API: validate request (Pydantic)
    API->>UC: analyze(ticket)
    UC->>LLM: interpret(ticket text)
    LLM-->>UC: Interpretation (validated, invalid entities nulled)
    UC->>Biz: lookups by validated booking reference
    Biz-->>UC: VerifiedFacts (verified / not_found / unavailable)
    UC->>Pol: search(category, ticket text)
    Pol-->>UC: PolicyPassages
    UC->>Dom: escalation rules + next-action table
    Dom-->>UC: Decision
    UC-->>API: TicketAnalysis
    API-->>Agent: 200 response (see API contract)
```

One LLM call per analysis ([ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md)). The full contract is in [`POST /api/v1/tickets/analyze`](../api/tickets-analyze.md).

## Components and their decisions

| Component | Responsibility | Decided in |
|---|---|---|
| API layer | HTTP, validation, Swagger, error mapping | [ADR 0003](../adr/0003-standalone-api-with-adapters.md) |
| `analyze_ticket` use case | Runs the fixed pipeline | [ADR 0004](../adr/0004-grounding-and-untrusted-input.md), [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md) |
| Taxonomy | Labels for prediction and evaluation | [Ticket taxonomy](../product/ticket-taxonomy.md), [ADR 0006](../adr/0006-classification-and-escalation.md) |
| Escalation rules | Raise priority from labels and verified facts | [ADR 0006](../adr/0006-classification-and-escalation.md) |
| Next-action table | Pick one action from a fixed list | [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md) |
| LLM provider | Structured interpretation, telemetry, retries | [ADR 0004](../adr/0004-grounding-and-untrusted-input.md), [ADR 0005](../adr/0005-tech-stack.md) |
| Replay provider | Recorded responses for keyless demos and deterministic tests; refused by the evaluation runner | [ADR 0008](../adr/0008-replay-llm-provider.md) |
| Mock business services | Read-only, in-process lookups over synthetic data | [ADR 0003](../adr/0003-standalone-api-with-adapters.md), [ADR 0005](../adr/0005-tech-stack.md) |
| Policy retriever | Category filter plus lexical ranking, in memory | [ADR 0005](../adr/0005-tech-stack.md) |
| Evaluation runner | Scores the metrics on datasets | [Evaluation strategy](../evaluation.md) |
| Draft generation and approval | Milestone 4; second LLM call, fact check, approval lifecycle; in-memory store until Milestone 6 | [ADR 0002](../adr/0002-human-in-the-loop-assist.md), [ADR 0009](../adr/0009-approval-state-before-persistence.md) |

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
