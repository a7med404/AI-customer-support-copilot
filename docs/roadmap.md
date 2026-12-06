# Roadmap

Status: milestone names DECIDED (`CLAUDE.md` §14); goals and exit criteria PROPOSED. Targets are hypotheses to validate, not results. Each milestone owns distinct responsibilities; a responsibility appears in exactly one milestone.

| # | Milestone | Owns |
|---|---|---|
| 0 | Product discovery and requirements | Specification and decisions |
| 1 | Python backend foundation | Project tooling, request contract, app skeleton |
| 2 | LLM integration | LLM interpretation, provider interface, replay provider, evaluation foundation, model selection |
| 3 | Business context, policy retrieval and decision rules | Synthetic business data and mocks, policies and retrieval, escalation rules, next-action table, warnings |
| 4 | Response generation and human approval | Drafts, draft fact check, approval flow, in-memory draft store |
| 5 | AI evaluation and reliability | Full dataset, held-out results, adversarial and draft evaluation, reliability hardening |
| 6 | Persistence and observability | PostgreSQL storage, audit trail, logs and metrics |
| 7 | Deployment and portfolio documentation | Docker run, access controls, handling-time study, portfolio write-up |

## Milestone 0: Product discovery and requirements

**Goal:** an approved specification, so building can start without reopening the basics. No application code.

Exit criteria:
- [ ] D1 approved: the refined [taxonomy](product/ticket-taxonomy.md), escalation rules, next-action table, entity list and initial thresholds.
- [ ] The [analyze API contract](api/tickets-analyze.md) approved.
- [ ] Every entry in the [decisions register](open-decisions.md) is either DECIDED or explicitly scheduled for a later milestone (D5 candidates at Milestone 2, D8 UI at Milestone 7, D10 before Milestone 5 data work).
- [ ] No unresolved contradiction between documents (checked in the [review package](project-review-package.md)).
- [ ] The documentation PR is merged into `main`.

## Milestone 1: Python backend foundation

**Goal:** a FastAPI service that accepts and validates analyze requests, with tooling in place. No LLM, no business data.

Exit criteria:
- [ ] `uv sync`, `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` all succeed; the commands are documented in `CLAUDE.md`.
- [ ] The request model implements every validation rule in the API contract, each covered by a parametrised test (valid and invalid cases).
- [ ] `POST /api/v1/tickets/analyze` returns `422` with field details for invalid requests and `200` with `analysis_id`, `advisory: true` and `meta` (versions only) for valid ones; covered by API integration tests.
- [ ] The endpoint and its schemas appear in the generated OpenAPI document (Swagger UI).
- [ ] Configuration is read from the environment and validated at startup; `.env.example` exists with placeholders only.

## Milestone 2: LLM integration

**Goal:** the `interpretation` section produced by the LLM, measured against a keyword baseline from the start.

Exit criteria:
- [ ] The 90-ticket development set is labelled and committed ([evaluation foundation](evaluation.md#stage-1-evaluation-foundation-milestones-23)).
- [ ] The keyword baseline is measured on it before any LLM result is recorded.
- [ ] The evaluation runner computes the foundation metrics from one command and records dataset, model, prompt, taxonomy and rules versions.
- [ ] The OpenAI provider returns schema-validated interpretations; invalid entities are nulled with a warning; malformed output and API errors are handled as the contract specifies, each with a test.
- [ ] Prompts are stored as versioned files outside business logic.
- [ ] Model, latency, token usage and estimated cost are recorded for every call.
- [ ] The replay provider ([ADR 0008](adr/0008-replay-llm-provider.md)) serves recorded responses; integration tests use it or a fake and never call OpenAI.
- [ ] Two candidate models are run on the development set and one is selected (D5), with the comparison recorded.

## Milestone 3: Business context, policy retrieval and decision rules

**Goal:** `verified_facts`, `policies`, `decision` and `warnings` added to every analysis. Lookups are orchestrated by application code, not LLM tool calls ([ADR 0004](adr/0004-grounding-and-untrusted-input.md)).

Exit criteria:
- [ ] Seeded synthetic bookings, payments and refunds, and in-process read-only mock services behind interfaces, with configurable simulated failures.
- [ ] Fact statuses (`verified`, `not_found`, `not_looked_up`, `unavailable`) and `unknowns` behave as the contract specifies, each with a test.
- [ ] Policy documents written with category tags; retrieval returns up to 3 cited passages and falls back as described in [Grounding](architecture/grounding.md).
- [ ] Rules R1–R7 and the next-action table implemented as pure functions with a unit test per rule and per table row.
- [ ] Every warning in the contract has a test that raises it.
- [ ] The development set is extended with the business scenarios; the runner reports fact-status, rules-fired, final-priority urgent recall and precision, and next-action accuracy.

## Milestone 4: Response generation and human approval

**Goal:** a cited draft reply that a human approves, edits or rejects.

Exit criteria:
- [ ] Draft and draft-decision endpoints have an approved contract before implementation.
- [ ] Drafts use only verified facts and retrieved passages, with citations; unknown facts appear as questions or "we're checking".
- [ ] The draft fact check flags any amount, date, status or reference that doesn't match `verified_facts`, with tests.
- [ ] Approve, edit and reject work through the API; an automated test proves a draft without an approval record can't be marked ready to send.
- [ ] Draft state is stored in memory behind a storage interface ([ADR 0009](adr/0009-approval-state-before-persistence.md)).

## Milestone 5: AI evaluation and reliability

**Goal:** honest results against every analysis and draft target, and a pipeline that fails safely.

Exit criteria:
- [ ] The full dataset (400 tickets, 240 held out), the 40-case adversarial set and the 60-case draft set are built as described in the [evaluation strategy](evaluation.md).
- [ ] Every analysis and draft metric is computed on the held-out test set, with confidence intervals for urgent recall.
- [ ] LLM-judged metrics are calibrated against human ratings, with agreement reported.
- [ ] The adversarial set passes, or every failure is documented with a fix or an accepted risk.
- [ ] Timeouts, retries and degraded paths are tested under simulated failures.
- [ ] A results write-up states every target as met or missed, with its limits.

## Milestone 6: Persistence and observability

**Goal:** durable storage and observable AI behaviour.

Exit criteria:
- [ ] PostgreSQL implementations of the storage interfaces for tickets, analyses, drafts and the approval audit trail; the in-memory store is retired.
- [ ] Structured logs and metrics for latency, cost, failures and escalations, without ticket bodies, emails or secrets.

## Milestone 7: Deployment and portfolio documentation

**Goal:** anyone can run the demo and understand what was built and what it achieved.

Exit criteria:
- [ ] One-command local run with Docker, working with an OpenAI key or in replay mode.
- [ ] Any public deployment has an API key, per-key rate limiting and an OpenAI spend limit ([Security](security.md#deployment-access-control)).
- [ ] D8 decided; if the handling-time study runs, it is reported with its limits.
- [ ] Draft acceptance is measured with human raters.
- [ ] README with architecture, demo walkthrough and measured results.

## First implementation task (after the specification is approved)

Small and independent of every open decision:

1. Initialise the uv project (Python 3.12+).
2. Configure Ruff and Pytest.
3. Create the `AnalyzeTicketRequest` Pydantic model per the [API contract](api/tickets-analyze.md).
4. Write parametrised validation tests: field lengths, required fields, unknown fields rejected, channel enum, email format, `received_at` time zone required, booking-reference format.

## Later (not scheduled)

- Dutch and German support.
- A simulated helpdesk adapter (for example Zendesk-shaped webhooks).
- Team lead and operations views.
- An LLM-generated next-action recommendation, evaluated against the decision table.
