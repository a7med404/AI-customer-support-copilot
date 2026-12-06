# Roadmap

Status: milestone names DECIDED (`CLAUDE.md` §14, revised by the owner to build the Nuxt workspace alongside the backend); goals and exit criteria PROPOSED. Targets are hypotheses to validate, not results.

Principles:
- Each milestone owns distinct responsibilities; a responsibility appears in exactly one milestone.
- Each capability milestone delivers the backend API **and** the workspace view that uses it.
- No endpoint or view is built before its [API contract](api/README.md) is approved.

| # | Milestone | Backend owns | Workspace (Nuxt) owns |
|---|---|---|---|
| 0 | Product discovery and requirements | Specification and decisions | Specification and decisions |
| 1 | Foundation | uv project, request contract, app skeleton, health endpoint | Nuxt + TypeScript project, Tailwind, layout shell, API integration setup |
| 2 | Ticket analysis | LLM interpretation, providers, ticket inbox endpoints, evaluation foundation, model selection | Inbox, ticket view, interpretation and priority display |
| 3 | Business context | Synthetic business data and mocks, policy retrieval, escalation rules, warnings | Verified facts, unknowns, policies, final priority with rules, warnings |
| 4 | Copilot: recommendations and response drafts | Next-action table, draft generation, draft fact check | Next action, draft display and editing |
| 5 | Human approval | Approve and reject, approval rule, in-memory draft store | Approval workflow |
| 6 | AI evaluation and reliability | Full dataset, held-out results, adversarial and draft evaluation, failure hardening | Error and degraded states |
| 7 | Persistence and observability | PostgreSQL, audit trail, logs and metrics | Audit history display |
| 8 | Finalization | Docker, deployment access controls | Accessibility, end-to-end tests, polish; handling-time study and draft ratings |

## Milestone 0: Product discovery and requirements

**Goal:** an approved specification, so building can start without reopening the basics. No application code.

Exit criteria:
- [ ] D1 approved: the refined [taxonomy](product/ticket-taxonomy.md), escalation rules, next-action table, entity list and initial thresholds.
- [ ] The [analyze API contract](api/tickets-analyze.md) and the health contract approved.
- [ ] D17 (repository layout) decided, since the first task creates it.
- [ ] Every other entry in the [decisions register](open-decisions.md) is DECIDED or scheduled for a named milestone.
- [ ] No unresolved contradiction between documents ([review package](project-review-package.md)).
- [ ] The documentation PR is merged into `main`.

## Milestone 1: Foundation

**Goal:** both applications exist, are tested, and can talk to each other. No LLM, no business data.

Backend exit criteria:
- [ ] `uv sync`, `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` succeed; commands documented in `CLAUDE.md`.
- [ ] The request model implements every validation rule in the analyze contract, each covered by a parametrised test.
- [ ] `POST /api/v1/tickets/analyze` returns `422` with field details for invalid requests and `200` with `analysis_id`, `advisory: true` and version-only `meta` for valid ones; covered by integration tests.
- [ ] `GET /api/v1/health` implemented per contract, with a test.
- [ ] Configuration validated at startup; `.env.example` with placeholders only.

Workspace exit criteria:
- [ ] Nuxt + TypeScript project with Tailwind CSS (and Nuxt UI if D13 is approved); type check, lint and unit tests run from documented commands (tools per D15).
- [ ] A layout shell (header, navigation, content area) with an empty inbox placeholder.
- [ ] API integration set up per D12: the workspace calls `GET /api/v1/health` and shows backend status, including a "replay mode" banner; covered by a test with a mocked backend.

## Milestone 2: Ticket analysis

**Goal:** agents see their tickets and the AI interpretation of each, measured against a keyword baseline from the start.

Backend exit criteria:
- [ ] Ticket inbox contract approved (after D11, D14) and implemented, with tests.
- [ ] The 90-ticket development set labelled and committed; the keyword baseline measured on it before any LLM result is recorded ([evaluation foundation](evaluation.md#stage-1-evaluation-foundation-milestones-23)).
- [ ] The evaluation runner computes the foundation metrics from one command and records dataset, model, prompt, taxonomy and rules versions.
- [ ] The OpenAI provider returns schema-validated interpretations; invalid entities nulled with a warning; malformed output and API errors handled as the contract specifies, each with a test.
- [ ] Prompts stored as versioned files outside business logic; model, latency, tokens and estimated cost recorded per call.
- [ ] The replay provider serves recorded responses; integration tests never call OpenAI.
- [ ] Two candidate models compared on the development set and one selected (D5), with the comparison recorded.

Workspace exit criteria:
- [ ] Inbox lists tickets with status and priority; ticket view shows the customer's message.
- [ ] Interpretation panel shows summary, category, subcategory, intent, sentiment, AI priority suggestion and entities, labelled as AI-generated.
- [ ] Loading, empty and error states (`503`, `502`) handled; component tests for each panel state.

## Milestone 3: Business context

**Goal:** every analysis carries verified facts, relevant policies, a final priority and warnings, and agents can see which is which. Lookups are orchestrated by application code, not LLM tool calls ([ADR 0004](adr/0004-grounding-and-untrusted-input.md)).

Backend exit criteria:
- [ ] Seeded synthetic bookings, payments and refunds; in-process read-only mock services behind interfaces, with configurable simulated failures.
- [ ] Fact statuses and `unknowns` behave as the contract specifies, each with a test.
- [ ] Policy documents written with category tags; retrieval returns up to 3 cited passages with the documented fallback.
- [ ] Rules R1–R7 implemented as pure functions, one unit test per rule.
- [ ] Every warning in the contract has a test that raises it.
- [ ] The development set extended with business scenarios; the runner reports fact-status, rules-fired and final-priority urgent recall and precision.

Workspace exit criteria:
- [ ] Verified facts panel, labelled as verified, with unknown facts and their reasons shown explicitly.
- [ ] Policies panel with document and passage references.
- [ ] Final priority with the AI suggestion and each fired rule's reason; warnings displayed prominently.
- [ ] Component tests for verified, unknown and unavailable fact states.

## Milestone 4: Copilot: recommendations and response drafts

**Goal:** agents get a recommended next action and an editable, cited draft reply.

Backend exit criteria:
- [ ] Next-action decision table implemented as a pure function, one unit test per row and per worked example in the taxonomy.
- [ ] Draft endpoint contract approved, then implemented.
- [ ] Drafts use only verified facts and retrieved passages, with citations; unknown facts appear as questions or "we're checking".
- [ ] The draft fact check flags any amount, date, status or reference not matching `verified_facts`, with tests.
- [ ] Draft storage behind an interface, in memory ([ADR 0009](adr/0009-approval-state-before-persistence.md)).

Workspace exit criteria:
- [ ] Next action shown with its reason.
- [ ] Draft shown with citations and fact-check flags; the agent can edit the text.
- [ ] No send action exists anywhere in the workspace at this milestone.

## Milestone 5: Human approval

**Goal:** a draft becomes "ready to send" only through an explicit human approval.

Backend exit criteria:
- [ ] Draft decision contract approved (after D16), then implemented: approve (as is or edited) and reject.
- [ ] An automated test proves a draft without an approval record can't be marked ready to send.
- [ ] Approver identity recorded with each decision, per D16.

Workspace exit criteria:
- [ ] Approve, approve-after-edit and reject actions, each with a confirmation step and visible resulting state.
- [ ] Unflagged and flagged drafts are visually distinct; approving a draft with fact-check flags needs an explicit acknowledgement.
- [ ] Component tests for each decision path.

## Milestone 6: AI evaluation and reliability

**Goal:** honest results against every analysis and draft target, and a system that fails safely.

Exit criteria:
- [ ] The full dataset (400 tickets, 240 held out), the 40-case adversarial set and the 60-case draft set built as described in the [evaluation strategy](evaluation.md).
- [ ] Every analysis and draft metric computed on the held-out test set, with confidence intervals for urgent recall.
- [ ] LLM-judged metrics calibrated against human ratings, with agreement reported.
- [ ] The adversarial set passes, or every failure documented with a fix or an accepted risk.
- [ ] Timeouts, retries and degraded paths tested under simulated failures, including how the workspace presents them.
- [ ] A results write-up states every target as met or missed, with its limits.

## Milestone 7: Persistence and observability

**Goal:** durable storage and observable AI behaviour.

Exit criteria:
- [ ] PostgreSQL implementations of the ticket and draft store interfaces, including the approval audit trail; in-memory stores retired.
- [ ] Structured logs and metrics for latency, cost, failures and escalations, without ticket bodies, emails or secrets.
- [ ] The workspace shows a ticket's approval history.

## Milestone 8: Finalization

**Goal:** an accessible, tested, deployable product, and evidence of its value.

Exit criteria:
- [ ] Accessibility checked against the target in D15 (proposed WCAG 2.2 AA) on every workspace page, with issues fixed or recorded.
- [ ] End-to-end tests cover the main agent journey: open inbox → open ticket → review analysis → edit draft → approve.
- [ ] One-command local run of both applications with Docker, working with an OpenAI key or in replay mode.
- [ ] Any public deployment has an API key, per-key rate limiting and an OpenAI spend limit ([Security](security.md#deployment-access-control)).
- [ ] The handling-time study and draft-acceptance ratings run in the workspace and are reported with their limits.
- [ ] README with architecture, demo walkthrough and measured results.

## First implementation task (after the specification is approved)

Small, backend-only, and independent of every open decision except the repository layout (D17):

1. Initialise the uv project (Python 3.12+) in `backend/`.
2. Configure Ruff and Pytest.
3. Create the `AnalyzeTicketRequest` Pydantic model per the [analyze contract](api/tickets-analyze.md).
4. Write parametrised validation tests: field lengths, required fields, unknown fields rejected, channel enum, email format, `received_at` time zone required, booking-reference format.

Done when `uv run ruff check` and `uv run pytest` pass. The Nuxt project initialisation is the next task, once D12, D13 and D15 are decided.

## Later (not scheduled)

- Dutch and German support.
- A simulated helpdesk adapter (for example Zendesk-shaped webhooks).
- Team lead and operations views.
- An LLM-generated next-action recommendation, evaluated against the decision table.
