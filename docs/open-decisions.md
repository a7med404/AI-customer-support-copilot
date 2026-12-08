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
| D6 | In-memory draft approval state until Milestone 6 | **DECIDED** | — | [ADR 0009](adr/0009-approval-state-before-persistence.md) |
| D7 | No auth locally; auth, rate limiting and spend limit before public deployment | **DECIDED** | — | [Security](security.md#deployment-access-control) |
| D8 | Agent UI | **DECIDED, superseded**: Nuxt.js + TypeScript workspace is a core MVP requirement; Swagger is a developer tool | — | [ADR 0010](adr/0010-nuxt-agent-workspace.md) |
| D9 | Thresholds are configurable and tuned by evaluation | Policy **DECIDED**; values approved with D1 | — | [ADR 0005](adr/0005-tech-stack.md), list below |
| D10 | Size of the urgent test sample | **OPEN** | Milestone 5 data work | [Evaluation](evaluation.md#honest-limits) |
| D11 | Ticket storage for the inbox before persistence | **DECIDED** | — | [ADR 0013](adr/0013-in-memory-ticket-store.md) |
| D12 | Frontend–backend integration: Nuxt server proxy + types generated from OpenAPI | **DECIDED** | — | [API contracts](api/README.md#frontend-integration), [ADR 0010](adr/0010-nuxt-agent-workspace.md) |
| D13 | Nuxt UI as the component library | **DECIDED** | — | [ADR 0012](adr/0012-nuxt-ui-component-library.md) |
| D14 | Conversation model: single message or thread per ticket | **DECIDED** | — | [ADR 0013](adr/0013-in-memory-ticket-store.md), [inbox contract](api/tickets-inbox.md) |
| D15 | Frontend tooling and accessibility target: pnpm, ESLint, Vitest + `@nuxt/test-utils`, Playwright, WCAG 2.2 AA | **DECIDED** | — | [ADR 0010](adr/0010-nuxt-agent-workspace.md) |
| D16 | Approver identity without authentication | **OPEN** | Milestone 4 | Below |
| D17 | Repository layout | **DECIDED**: monorepo with `apps/api/`, `apps/web/`, `evaluation/`, `docs/`, `scripts/`; runtime data lives with its module ([ADR 0016](adr/0016-data-lives-with-its-owner.md)) | — | [ADR 0010](adr/0010-nuxt-agent-workspace.md), [overview](architecture/overview.md#repository-layout) |
| D18 | Draft lifecycle and representation | **OPEN** (lifecycle shape proposed by the owner; representation proposed) | Milestone 4 | [ADR 0011](adr/0011-draft-lifecycle.md), [Draft lifecycle](architecture/draft-lifecycle.md) |
| D19 | Separate re-investigation endpoint (refresh facts without a new LLM call) | **DECIDED**: not now; investigation runs inside the analysis | — | [ADR 0014](adr/0014-investigation-provenance-and-claim-checks.md) |
| D20 | Payment and refund lookups depend on a verified booking | **DECIDED** | — | [ADR 0014](adr/0014-investigation-provenance-and-claim-checks.md) |
| D21 | Hand-written business fixtures first, generator script for evaluation volume | **DECIDED** | — | [Investigation](architecture/investigation.md#6-synthetic-data-and-mock-services) |
| D22 | Investigation design: provenance per record, claim checks, partial results, new warnings | **DECIDED** | — | [ADR 0014](adr/0014-investigation-provenance-and-claim-checks.md) |

## Still needing the owner's input

### D1. Approve the refined taxonomy

Includes:
- 28 subcategories (`theft_or_loss` split into `vehicle_break_in`, `vehicle_theft`, `lost_property`).
- A canonical entity list with normalisation rules.
- Escalation rules R1–R7: no sentiment-driven priority, R1 limited to blocking subcategories in a 3-hour window, R2 vehicle theft only, R7 at `high`.
- The ordered next-action table with nine actions (all listed, with workspace labels, in the API contract's enum) and test cases NA-01 to NA-20. Blocked customers with a missing or non-existent reference get `request_booking_reference` (row 4) before any operator-contact row, as the owner required.
- **One refinement to confirm:** when the booking service is down, blocked and booking-related tickets get `check_booking_manually` instead of `request_booking_reference`, because the customer may already have given a correct reference. If the owner prefers the literal rule, row 5 is dropped.
- The R6 threat phrase list still needs its first version.

**Recommendation:** approve, including the outage refinement.

### D5. Model candidates and cost ceiling

Process decided. Still needed: the two candidates (recommendation: one small, low-cost model and one larger model, chosen at Milestone 2 so they're current) and a cost ceiling per analysis.

### D10. Size of the urgent test sample

With 40 urgent test tickets and 2 misses (observed recall 0.95), the 95% confidence interval is roughly 0.83–0.99. About 80 would narrow it to roughly ±0.05. **Recommendation:** 80.

### D1 follow-up from the investigation design

When records disagree (`business_data_inconsistent`), may a rule treat them as verified? Recommendation: yes for rules that read one record (R1, R3), no for R4 (duplicate charge), which should require consistent payment data.

### D16. Approver identity without authentication

Approval records who decided ([draft lifecycle](architecture/draft-lifecycle.md)), but D7 means no login locally.

- **Choose an agent from a fixed synthetic agent list in the workspace,** sent with each edit and decision. Clearly not authentication.
- **Add local login now.** Real identity, ahead of D7's plan.

**Recommendation:** fixed synthetic agent list for local use; real authentication with the public-deployment controls.

### D18. Draft lifecycle and representation

The owner proposed `generated → edited (optional) → approved | rejected`. The [draft lifecycle](architecture/draft-lifecycle.md) adds a representation: append-only versions (version 1 is the generated text), the fact check re-run on every edit, approval naming a version and acknowledging any flags, rejection with a reason from a fixed list, and terminal decisions. `approved` means approved inside SupportPilot; there is no sending capability.

**Recommendation:** approve. It refines ADR 0002's lifecycle without changing its decision, and makes draft acceptance measurable from data.

## Decided

| # | Decision | Notes |
|---|---|---|
| D2 | Next action by an ordered, deterministic decision table over AI labels, fact statuses and fired rules | The LLM informs, code decides |
| D3 | Mock services in-process behind interfaces | HTTP implementation possible later |
| D4 | Replay provider | Extends ADR 0003; never used for evaluation |
| D5 (process) | Two candidate models compared before selecting one | Candidates and ceiling open |
| D6 | Draft approval state in memory until Milestone 6 | Demo-only; rule enforced in the application layer |
| D7 | No auth locally; API key, rate limiting and OpenAI spend limit before public deployment | |
| D8 | Nuxt.js + TypeScript + Tailwind CSS agent workspace as a core MVP requirement; no React; Swagger as developer tool | Supersedes "Swagger first" |
| D9 (policy) | Thresholds in configuration with documented defaults | Values below |
| D11 | In-memory ticket store behind an interface, seeded from synthetic tickets at startup; demo-only until PostgreSQL in Milestone 6 | Owner approved the recommendation. [ADR 0013](adr/0013-in-memory-ticket-store.md) |
| D12 | The browser calls the Nuxt app at `/api/v1/...`; a Nuxt server route proxies to the backend; backend URL and key are server-only configuration; TypeScript types generated from OpenAPI with `openapi-typescript`, with a staleness check | Owner approved the recommendation. Details in [API contracts](api/README.md#frontend-integration) |
| D13 | Nuxt UI (v4) as the workspace component library, with semantic colours, local fonts and icons (no third-party requests), and the existing components migrated in one task before new views | Owner confirmed after a compatibility spike. [ADR 0012](adr/0012-nuxt-ui-component-library.md) |
| D14 | One inbound customer message per ticket for the MVP; threads later (they change the analyze contract, prompt, evaluation data and labelling rules) | Owner approved the recommendation |
| D15 | pnpm; ESLint via the official Nuxt module; TypeScript type checking; Vitest with `@nuxt/test-utils` for unit and component tests; Playwright for end-to-end tests (Milestone 5); WCAG 2.2 AA, checked in Milestone 7 | Owner approved the recommendation |
| D19 | Investigation runs inside the analysis; a re-investigation endpoint (lookups without a new LLM call) is deferred until agents need it | Owner approved the recommendation. [ADR 0014](adr/0014-investigation-provenance-and-claim-checks.md) |
| D20 | Payment and refund lookups need a verified booking; otherwise `not_looked_up` with `booking_not_found` or `booking_not_verified` | Owner approved the recommendation. Analyze contract Example 3 updated |
| D21 | Hand-written scenario fixtures (now in `apps/api/bookings/data/` and `payments/data/`) matching the inbox seed tickets first; a generator script when evaluation needs volume | Owner approved the recommendation |
| D22 | Provenance per record, the `claim_checks` section, partial results by default, lookups by booking reference only, four new warning codes, `policies.status`, `meta.policy_version` | Owner approved the recommendation. [ADR 0014](adr/0014-investigation-provenance-and-claim-checks.md), [Investigation](architecture/investigation.md) |
| D17 | Monorepo: `apps/api/` (FastAPI), `apps/web/` (Nuxt), `evaluation/`, `docs/`, `scripts/` (originally a shared `data/` folder, replaced by ADR 0016); backend owns business rules, AI orchestration, verified facts and approval validation; frontend owns presentation, interactions and API communication | Owner's structure; folders inside each app are proposed |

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
