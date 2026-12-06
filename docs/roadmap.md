# Roadmap

Status: milestone names and scope DECIDED by the owner (`CLAUDE.md` §14); exit criteria PROPOSED. Two placements are proposals because the owner's milestone list doesn't mention them: the **ticket inbox** in Milestone 2 and the **next action** in Milestone 3. Targets are hypotheses to validate, not results.

Principles:
- Each milestone owns distinct responsibilities; a responsibility appears in exactly one milestone.
- Each capability milestone delivers the backend capability **and** the workspace view that uses it.
- No endpoint or view is built before its [API contract](api/README.md) is approved.
- The backend owns business rules, AI orchestration, verified facts and approval validation; the workspace owns presentation, interactions and API communication.

| # | Milestone | Backend (`apps/api`) owns | Workspace (`apps/web`) owns |
|---|---|---|---|
| 0 | Product discovery and requirements | Specification and decisions | Specification and decisions |
| 1 | Foundation | uv project, analyze request validation, health endpoint | Nuxt + TypeScript + Tailwind project, layout, ticket submission page, API connection, basic response display |
| 2 | LLM ticket analysis | LLM interpretation, providers, inbox endpoints, evaluation foundation, model selection | Inbox, ticket view, classification, summary, sentiment and priority display |
| 3 | Business context and policy retrieval | Synthetic business data and mocks, policy retrieval, escalation rules, next-action table, warnings | Verified facts, unknowns, policies, final priority with rules, next action, warnings |
| 4 | Response generation and human approval | Drafts with versions, fact check, approval validation, in-memory draft store | Draft display, editing, approval and rejection |
| 5 | AI evaluation and reliability | Full evaluation, failure hardening, business-impact measurement | Frontend and backend end-to-end tests |
| 6 | Persistence and observability | PostgreSQL, audit trail, logs and metrics | Approval history display |
| 7 | Deployment, accessibility, UX polish and portfolio | Docker, deployment access controls | Accessibility, UX polish, portfolio presentation |

## Milestone 0: Product discovery and requirements

**Goal:** an approved specification, so building can start without reopening the basics. No application code.

Exit criteria:
- [ ] D1 approved: the refined [taxonomy](product/ticket-taxonomy.md), escalation rules, next-action table, entity list and initial thresholds.
- [ ] The [analyze API contract](api/tickets-analyze.md) and the health contract approved.
- [ ] Every other entry in the [decisions register](open-decisions.md) is DECIDED or scheduled for a named milestone.
- [ ] No unresolved contradiction between documents ([review package](project-review-package.md)).
- [ ] The documentation PR is merged into `main`.

## Milestone 1: Foundation

**Goal:** both applications exist, are tested, and talk to each other: an agent can submit a ticket in the workspace and see the backend's basic response. No LLM, no business data.

Backend (`apps/api`) exit criteria:
- [ ] `uv sync`, `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` succeed; commands documented in `CLAUDE.md`.
- [ ] The request model implements every validation rule in the analyze contract, each covered by a parametrised test.
- [ ] `POST /api/v1/tickets/analyze` returns `422` with field details for invalid requests and `200` with `analysis_id`, `advisory: true` and version-only `meta` for valid ones; covered by integration tests.
- [ ] `GET /api/v1/health` implemented per contract, with a test.
- [ ] Configuration validated at startup; `.env.example` with placeholders only.

Workspace (`apps/web`) exit criteria:
- [ ] Nuxt + TypeScript project with Tailwind CSS (and Nuxt UI if D13 is approved); type check, lint and unit tests run from documented commands (tools per D15).
- [ ] An initial layout (header, navigation, content area) showing backend status from `GET /api/v1/health`, including a "replay mode" banner.
- [ ] A ticket submission page whose form mirrors the analyze request fields.
- [ ] Submitting calls the backend per D12 and displays the response: field-level `422` errors next to the form fields, or the `analysis_id` and `meta` on success.
- [ ] Component tests for the form's valid, invalid and error states, with a mocked backend.

## Milestone 2: LLM ticket analysis

**Goal:** agents see the AI interpretation of their tickets, measured against a keyword baseline from the start.

Backend exit criteria:
- [ ] The 90-ticket development set labelled and committed in `data/evaluation/`; the keyword baseline measured on it before any LLM result is recorded ([evaluation foundation](evaluation.md#stage-1-evaluation-foundation-milestones-23)).
- [ ] The evaluation runner computes the foundation metrics from one command and records dataset, model, prompt, taxonomy and rules versions.
- [ ] The OpenAI provider returns schema-validated interpretations; invalid entities nulled with a warning; malformed output and API errors handled as the contract specifies, each with a test.
- [ ] Prompts stored as versioned files outside business logic; model, latency, tokens and estimated cost recorded per call.
- [ ] The replay provider serves recorded responses; integration tests never call OpenAI.
- [ ] Two candidate models compared on the development set and one selected (D5), with the comparison recorded.
- [ ] Ticket inbox contract approved (after D11, D14) and implemented, with tests.

Workspace exit criteria:
- [ ] Inbox lists tickets with status and AI-suggested priority; ticket view shows the customer's message.
- [ ] Analysis panel, labelled as AI-generated, shows summary, category, subcategory, intent, sentiment, priority suggestion with reason, and entities.
- [ ] Loading, empty and error states (`503`, `502`) handled; component tests for each panel state.

## Milestone 3: Business context and policy retrieval

**Goal:** every analysis carries verified facts, relevant policies, a final priority, a recommended next action and warnings, and agents can see which is which. Lookups are orchestrated by application code, not LLM tool calls ([ADR 0004](adr/0004-grounding-and-untrusted-input.md)).

Backend exit criteria:
- [ ] Seeded synthetic bookings, payments and refunds generated by a script in `scripts/` into `data/business/`; in-process read-only mock services behind interfaces, with configurable simulated failures.
- [ ] Fact statuses and `unknowns` behave as the contract specifies, each with a test.
- [ ] Policy documents written in `data/policies/` with category tags; retrieval returns up to 3 cited passages with the documented fallback.
- [ ] Rules R1–R7 implemented as pure functions, one unit test per rule.
- [ ] The next-action table implemented as a pure function, with tests NA-01 to NA-16 from the [taxonomy](product/ticket-taxonomy.md#decision-table-test-cases).
- [ ] Every warning in the contract has a test that raises it.
- [ ] The development set extended with business scenarios; the runner reports fact-status, rules-fired, final-priority urgent recall and precision, and next-action accuracy.

Workspace exit criteria:
- [ ] Verified facts panel, labelled as verified, with unknown facts and their reasons shown explicitly.
- [ ] Policies panel with document and passage references.
- [ ] Final priority with the AI suggestion and each fired rule's reason; next action with its reason; warnings displayed prominently.
- [ ] Component tests for verified, unknown and unavailable fact states.

## Milestone 4: Response generation and human approval

**Goal:** a cited draft reply that the agent can edit and then approve or reject, following the [draft lifecycle](architecture/draft-lifecycle.md). Nothing is sent.

Backend exit criteria:
- [ ] Draft and decision contracts approved (after D16, D18), then implemented.
- [ ] Drafts use only verified facts and retrieved passages, with citations; unknown facts appear as questions or "we're checking".
- [ ] Versions are append-only; the fact check runs on the generated version and on every agent edit, with tests.
- [ ] Approval names a version and requires acknowledging every fact-check flag on it; rejection requires a reason; both are refused after a decision. Each rule has a test.
- [ ] An automated test proves a draft without an approval record can't be marked ready to send.
- [ ] Drafts stored in memory behind an interface ([ADR 0009](adr/0009-approval-state-before-persistence.md)).

Workspace exit criteria:
- [ ] Draft shown with citations and fact-check flags; the agent can edit and save versions.
- [ ] Approve and reject actions with confirmation; flags must be acknowledged before approving; the resulting state is visible.
- [ ] No send action exists anywhere in the workspace.
- [ ] Component tests for each lifecycle path.

## Milestone 5: AI evaluation and reliability

**Goal:** honest results against every target, a system that fails safely, and end-to-end tests across both applications.

Exit criteria:
- [ ] The full dataset (400 tickets, 240 held out), the 40-case adversarial set and the 60-case draft set built as described in the [evaluation strategy](evaluation.md).
- [ ] Every analysis and draft metric computed on the held-out test set, with confidence intervals for urgent recall.
- [ ] LLM-judged metrics calibrated against human ratings, with agreement reported.
- [ ] The adversarial set passes, or every failure documented with a fix or an accepted risk.
- [ ] Timeouts, retries and degraded paths tested under simulated failures, including how the workspace presents them.
- [ ] End-to-end tests (tools per D15) cover the main agent journey against the backend in replay mode: submit or open a ticket → review analysis → edit draft → approve; and the reject path.
- [ ] Draft acceptance and the handling-time study run in the workspace and reported with their limits.
- [ ] A results write-up states every target as met or missed.

## Milestone 6: Persistence and observability

**Goal:** durable storage and observable AI behaviour.

Exit criteria:
- [ ] PostgreSQL implementations of the ticket and draft store interfaces, including the approval audit trail; in-memory stores retired.
- [ ] Structured logs and metrics for latency, cost, failures and escalations, without ticket bodies, emails or secrets.
- [ ] The workspace shows a draft's version and approval history.

## Milestone 7: Deployment, accessibility, UX polish and portfolio presentation

**Goal:** an accessible, polished, deployable product that presents what was built and what it achieved.

Exit criteria:
- [ ] Accessibility checked against the D15 target (proposed WCAG 2.2 AA) on every workspace page, with issues fixed or recorded.
- [ ] UX polish pass on the agent journey, without adding features beyond the workspace scope.
- [ ] One-command local run of both applications with Docker, working with an OpenAI key or in replay mode.
- [ ] Any public deployment has an API key, per-key rate limiting and an OpenAI spend limit ([Security](security.md#deployment-access-control)).
- [ ] README and portfolio presentation with architecture, demo walkthrough and measured results.

## First implementation task (after the specification is approved)

Small, backend-only, and independent of every open decision:

1. Initialise the uv project (Python 3.12+) in `apps/api/`.
2. Configure Ruff and Pytest.
3. Create the `AnalyzeTicketRequest` Pydantic model per the [analyze contract](api/tickets-analyze.md).
4. Write parametrised validation tests: field lengths, required fields, unknown fields rejected, channel enum, email format, `received_at` time zone required, booking-reference format.

Done when `uv run ruff check` and `uv run pytest` pass in `apps/api/`. The Nuxt project initialisation is the next task, once D12, D13 and D15 are decided.

## Later (not scheduled)

- Dutch and German support.
- A simulated helpdesk adapter (for example Zendesk-shaped webhooks).
- An LLM-generated next-action recommendation, evaluated against the decision table.
