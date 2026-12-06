# Decisions register

Status of every decision raised during Milestone 0. A decision is **DECIDED** only when the project owner has settled it; where it is recorded is listed. Everything else needs the owner's input.

## Summary

| # | Decision | Status | Needed by | Recorded in |
|---|---|---|---|---|
| D1 | Refined taxonomy, escalation rules, next-action table, entity list, threshold values | **OPEN**: awaiting approval | Milestone 0 | [Taxonomy](product/ticket-taxonomy.md), [ADR 0006](adr/0006-classification-and-escalation.md) |
| D2 | Next action by deterministic decision table | **DECIDED** | — | [ADR 0007](adr/0007-single-llm-call-deterministic-decisions.md) |
| D3 | Mock business services in-process | **DECIDED** | — | [ADR 0005](adr/0005-tech-stack.md) |
| D4 | Replay provider for keyless runs and deterministic tests | **DECIDED** | — | [ADR 0008](adr/0008-replay-llm-provider.md) |
| D5 | Model selection | Process **DECIDED**; candidates and cost ceiling **OPEN** | Milestone 2 | [Evaluation](evaluation.md#model-selection) |
| D6 | In-memory draft approval state until Milestone 7 | **DECIDED** | — | [ADR 0009](adr/0009-approval-state-before-persistence.md) |
| D7 | No auth locally; auth, rate limiting and spend limit before public deployment | **DECIDED** | — | [Security](security.md#deployment-access-control) |
| D8 | Agent UI | **DECIDED, superseded**: Nuxt.js + TypeScript workspace is a core requirement; Swagger is a developer tool | — | [ADR 0010](adr/0010-nuxt-agent-workspace.md) |
| D9 | Thresholds are configurable and tuned by evaluation | Policy **DECIDED**; values approved with D1 | — | [ADR 0005](adr/0005-tech-stack.md), list below |
| D10 | Size of the urgent test sample | **OPEN** | Milestone 6 data work | [Evaluation](evaluation.md#honest-limits) |
| D11 | Ticket storage for the inbox before persistence | **OPEN** (new) | Milestone 2 | Below |
| D12 | Frontend–backend integration | **OPEN** (new) | Milestone 1 (workspace) | Below |
| D13 | Nuxt UI as the component library | **OPEN** (proposed by the owner, not yet confirmed) | Milestone 1 (workspace) | [ADR 0010](adr/0010-nuxt-agent-workspace.md) |
| D14 | Conversation model: single message or thread per ticket | **OPEN** (new) | Milestone 2 | Below |
| D15 | Frontend tooling and accessibility target | **OPEN** (new) | Milestone 1 (workspace) | Below |
| D16 | Approver identity without authentication | **OPEN** (new) | Milestone 5 | Below |
| D17 | Repository layout | **OPEN** (new) | First task | [Architecture overview](architecture/overview.md#repository-layout--proposed-d17) |

## Still needing the owner's input

### D1. Approve the refined taxonomy

Changed since the first review:
- `theft_or_loss` split into `vehicle_break_in`, `vehicle_theft` and `lost_property` (27 subcategories).
- A canonical entity list with normalisation rules.
- Escalation rules revised: no sentiment-driven priority (R6 matches legal or chargeback threat phrases), R1 limited to blocking subcategories and a 3-hour window, R2 limited to vehicle theft, R7 lowered to `high`.
- The next-action table rewritten: explicit rows for blocked customers by booking status, so an unverified booking never falls through to operator contact; a new action `check_booking_manually` for when the booking service is down; worked examples.
- The R6 threat phrase list still needs its first version.

**Recommendation:** approve. Blocks the labelled dataset and the LLM output schema.

### D5. Model candidates and cost ceiling

Process decided (two candidates on the development set; cheapest that meets the targets). Still needed: the two candidates (recommendation: one small, low-cost model and one larger model, chosen at Milestone 2 so they're current) and a cost ceiling per analysis.

### D10. Size of the urgent test sample

With 40 urgent test tickets and 2 misses (observed recall 0.95), the 95% confidence interval is roughly 0.83–0.99. About 80 would narrow it to roughly ±0.05. **Recommendation:** 80.

### D11. Ticket storage for the inbox before persistence

The inbox needs tickets that persist between requests; PostgreSQL arrives in Milestone 7.

- **In-memory ticket store behind an interface, seeded from synthetic tickets at startup** (same pattern as ADR 0009). Simple; lost on restart, but the seed data reloads.
- **Bring PostgreSQL forward to Milestone 2.** Durable; earlier infrastructure, against the "persistence when needed" principle.

**Recommendation:** in-memory, seeded, behind an interface. Record as a new ADR when decided.

### D12. Frontend–backend integration

- **Browser calls FastAPI directly (CORS).** Simplest. But once D7 requires an API key for public deployment, the key would have to live in the browser, where anyone can read it.
- **Nuxt server routes proxy `/api/**` to FastAPI.** The browser only talks to the Nuxt server; the backend key stays server-side; one origin, no CORS.
- **Types:** generate TypeScript types from FastAPI's OpenAPI schema (for example with `openapi-typescript`, a new development dependency), or write them by hand. Generated types catch contract drift between the two applications.

**Recommendation:** Nuxt server proxy, with generated types.

### D13. Nuxt UI

Proposed by the owner. It's built on Tailwind CSS, fits the decided stack, and provides accessible components (tables, forms, modals) the workspace needs. **Recommendation:** confirm.

### D14. Conversation model

The analyze contract treats a ticket as one customer message. The workspace brief mentions "customer conversation".

- **One inbound message per ticket (MVP).** The ticket view shows the customer's message and, after approval, the approved reply. Matches every existing contract and the evaluation data.
- **Threads of several messages.** More realistic, but changes the analyze contract, the prompt, the evaluation data and the taxonomy's tie-break rules.

**Recommendation:** one message per ticket for the MVP; threads later.

### D15. Frontend tooling and accessibility target

**Recommendation:**
- pnpm as the package manager.
- Vitest with `@nuxt/test-utils` for unit and component tests.
- Playwright for end-to-end tests.
- WCAG 2.2 AA as the accessibility target, checked in Milestone 8.
- ESLint via the official Nuxt ESLint module; TypeScript type checking in the test command.

### D16. Approver identity without authentication

Approval records "who approved" (ADR 0009), but D7 means no login locally.

- **Choose an agent from a fixed synthetic agent list in the workspace,** sent with each decision. Clearly not authentication.
- **Add local login now.** Real identity, but ahead of D7's plan.

**Recommendation:** fixed synthetic agent list for local use; real authentication with the public-deployment controls.

### D17. Repository layout

- **`backend/` and `frontend/` folders** (proposed in the [architecture overview](architecture/overview.md)). Each toolchain (uv, pnpm) and Dockerfile is self-contained; CI can run per folder.
- **Backend at the repository root, frontend in `frontend/`.** Keeps the existing empty root `data/` and `tests/` folders where they are; mixes two toolchains at the root.

**Recommendation:** `backend/` and `frontend/`. The first implementation task creates `backend/`, so this is needed first.

## Decided

| # | Decision | Notes |
|---|---|---|
| D2 | Next action by an ordered, deterministic decision table over AI labels, fact statuses and fired rules | The LLM informs, code decides |
| D3 | Mock services in-process behind interfaces | HTTP implementation possible later |
| D4 | Replay provider | Extends ADR 0003; never used for evaluation |
| D5 (process) | Two candidate models compared before selecting one | Candidates and ceiling open |
| D6 | Draft approval state in memory until Milestone 7 | Demo-only; rule enforced in the application layer |
| D7 | No auth locally; API key, rate limiting and OpenAI spend limit before public deployment | |
| D8 | Nuxt.js + TypeScript + Tailwind CSS agent workspace, built incrementally; no React; Swagger as developer tool | Supersedes the earlier "Swagger first" decision |
| D9 (policy) | Thresholds in configuration with documented defaults | Values below |

### Initial threshold values (approved with D1)

| Value | Default | Where |
|---|---|---|
| R1 window around the booking | 3 h before start to 3 h after end | [Taxonomy](product/ticket-taxonomy.md#escalation-rules) |
| R3 imminent travel window | 48 h | Taxonomy |
| Ticket body length | ≤ 5,000 characters | [API contract](api/tickets-analyze.md) |
| p95 analysis latency | ≤ 8 s | [MVP scope](product/mvp-scope.md) |
| Booking reference extraction recall | ≥ 0.98 | [Evaluation](evaluation.md) |
| Policy passages returned | Top 3 | [Grounding](architecture/grounding.md) |
| LLM retries | 2 on transient errors, 1 corrective retry on invalid output | [Architecture overview](architecture/overview.md) |
