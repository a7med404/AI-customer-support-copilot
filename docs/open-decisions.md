# Decisions register

Status of every decision raised during Milestone 0. A decision is **DECIDED** only when the project owner has settled it; where it is recorded is listed. Everything else needs the owner's input.

## Summary

| # | Decision | Status | Needed by | Recorded in |
|---|---|---|---|---|
| D1 | Refined taxonomy, escalation rules, next-action table, entity list, threshold values | **DECIDED** (2026-12-08, revised 2026-12-09) | — | [Taxonomy](product/ticket-taxonomy.md), [ADR 0006](adr/0006-classification-and-escalation.md), [ADR 0019](adr/0019-bounded-ai-priority-and-rule-precedence.md) |
| D2 | Next action by deterministic decision table | **DECIDED** | — | [ADR 0007](adr/0007-single-llm-call-deterministic-decisions.md) |
| D3 | Mock business services in-process | **DECIDED** | — | [ADR 0005](adr/0005-tech-stack.md) |
| D4 | Replay provider for keyless runs and deterministic tests | **DECIDED** | — | [ADR 0008](adr/0008-replay-llm-provider.md) |
| D5 | Model selection | Process **DECIDED**; candidates and cost ceiling **OPEN** | Milestone 2 | [Evaluation](evaluation.md#model-selection) |
| D6 | In-memory draft approval state until Milestone 6 | **DECIDED** | — | [ADR 0009](adr/0009-approval-state-before-persistence.md) |
| D7 | No auth locally; auth, rate limiting and spend limit before public deployment | **DECIDED** | — | [Security](security.md#deployment-access-control) |
| D8 | Agent UI | **DECIDED, superseded**: Nuxt.js + TypeScript workspace is a core MVP requirement; Swagger is a developer tool | — | [ADR 0010](adr/0010-nuxt-agent-workspace.md) |
| D9 | Thresholds are configurable and tuned by evaluation | **DECIDED**; initial values approved with D1 (2026-12-08). The policy relevance threshold has no value yet: it's tuned by evaluation | — | [ADR 0005](adr/0005-tech-stack.md), list below |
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

### D5. Model candidates and cost ceiling

Process decided. Still needed: the two candidates (recommendation: one small, low-cost model and one larger model, chosen at Milestone 2 so they're current) and a cost ceiling per analysis.

### D10. Size of the urgent test sample

With 40 urgent test tickets and 2 misses (observed recall 0.95), the 95% confidence interval is roughly 0.83–0.99. About 80 would narrow it to roughly ±0.05. **Recommendation:** 80.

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
| D1 | Taxonomy, escalation rules R1–R7, the next-action table and initial thresholds | Owner approved on 2026-12-08, with the decisions listed under [D1 decisions](#d1-decisions-2026-12-08) |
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

### D1 decisions (2026-12-08)

The owner approved the taxonomy, R1–R7 and the next-action table as written in the [taxonomy](product/ticket-taxonomy.md#escalation-rules), with these decisions (row numbers as of that date; see the revisions below):
- **Blocked customer, booking can't be verified** (no reference, or it doesn't exist): ask for the reference first (`request_booking_reference`). The reason tells the agent to contact the operator once the booking is verified. R7 guarantees at least `high`.
- **Booking service down:** `check_booking_manually` instead of asking the customer again (row 5, and row 10 for other booking-related tickets).
- **R7 skips information questions:** it doesn't fire when the AI intent is `get_information`.
- **Verified booking, blocking issue, not active:** `reply_with_information` (new row 7). Operator contact needs an active booking (row 6, R1 fired).
- **R6 phrase list version 1** as listed in the taxonomy (replaced on 2026-12-09 by the R6 threat matcher, below).
- **Records that disagree:** R1 and R3 still use the booking; R4 needs consistent payment data.
- **Booking email mismatch:** no rule or action of its own; the existing warning tells the agent to verify identity.

No change to the next-action enum or the API contract was needed: every action used is one of the nine already defined.

### D1 revisions (2026-12-09, [ADR 0019](adr/0019-bounded-ai-priority-and-rule-precedence.md))

After a pre-implementation review, the owner decided:
- **Operations before legal escalation:** the blocking rows (operational responses) and claims (damage, break-in, theft) come before R6. R6 stays in `rules_fired` and is noted in the action's reason. No secondary-action field and no new action.
- **R6 threat matcher:** deterministic, first-person intent or past action, skipping questions, conditions and negations; positive and negative test cases R6-P01 to R6-N12. No LLM call.
- **Spam and feedback separated:** spam gets `no_action_needed` and never fires R6; feedback comes after R6, so a genuine threat escalates.
- **R2 is precautionary:** `R2_reported_vehicle_theft` escalates a reported theft to `urgent`; it's never a verified fact. It doesn't fire for information questions.
- **Verified is not usable:** a blocking ticket with a verified `pending`, `cancelled` or `completed` booking gets `contact_car_park_operator`; a confirmed booking outside the active window keeps `reply_with_information`.
- **AI suggestion bounded:** it counts as at most `high`; only R1 and R2 reach `urgent`.

The next-action table now has 15 rows; test cases NA-01 to NA-41 and PR-01 to PR-10.

### Decision-engine refinements (DECIDED 2026-12-09, [ADR 0020](adr/0020-decision-engine-refinements.md))

From the review of the [decision engine design](architecture/decision-engine.md) (M3.7), approved by the owner:
- **Spam guard:** no rule R1–R7 fires for spam, and the AI suggestion counts as `low`; spam is always `low`.
- **Booking times:**
  - Windows have three states (active, outside, unknown), with inclusive boundaries, compared as instants.
  - A confirmed booking whose end is before its start has unknown times, never "outside".
  - A blocked customer with unknown times gets the new row `blocked_booking_times_unknown` (`contact_car_park_operator`), and **R7 now fires for them (`high`)**. R1 still needs a provably active booking.
- **R6:**
  - a threat in the main clause of a conditional counts; an action inside a condition, a question or a modal doesn't;
  - every phrase of the original list has a positive test case, and the intentionally unsupported uses are listed.
- **Payment evidence:** structured findings and two separate states.
  - **Charge consistency:** not looked up, unavailable, verified consistent, or verified inconsistent.
  - **Refund comparison:** not evaluated, consistent, or inconsistent.
  - R4 needs verified, consistent charges and a refund comparison that isn't inconsistent. "Not evaluated" is never called consistent.
- **Stable next-action row IDs:** 16 rows, exposed as the optional `decision.next_action.rule_id`.

Test cases: NA-01 to NA-46, PR-01 to PR-25, SG-01 to SG-09, TW-01 to TW-11, R6-P01 to R6-P21, R6-N01 to R6-N16.

### Clarification: unresolved booking references (DECIDED 2026-12-10)

During M3.8.2 the owner reviewed how D1 groups three booking situations under one action, `request_booking_reference`: no reference, a malformed reference, and a valid reference that matches no booking (`not_found`). The grouping is deliberate in D1 (the action's meaning already covered "the one given doesn't exist"). It stays, with these clarifications:
- **Same rows, same action, no new enum value.** `blocked_no_reference` and `booking_no_reference` are unchanged in position and action.
- **Situation-specific reasons:** no reference → ask for it; malformed → say it isn't valid and ask for the correct one; no matching booking from the customer's message → ask the customer to check or correct it; no matching booking from a reference the agent entered → the agent checks the entry before contacting the customer ([templates](product/ticket-taxonomy.md#reasons-for-an-unresolved-reference), test cases RR-01 to RR-04).
- **Reasons state only what the records show:** they don't claim a likely cause (such as a typo) without evidence.
- **Workspace label:** "Get or confirm a valid booking reference" (was "Ask for booking reference"); the enum value is unchanged.
- **`check_booking_manually` stays reserved for outages:** a reference that matches no booking was answered by the service, so a manual lookup has nothing new to search with (lookups are by reference only, D22).

### Initial threshold values (approved with D1, 2026-12-08)

| Value | Default | Where |
|---|---|---|
| R1 window around the booking | 3 h before start to 3 h after end | [Taxonomy](product/ticket-taxonomy.md#escalation-rules) |
| R3 imminent travel window | 48 h | Taxonomy |
| Ticket body length | ≤ 5,000 characters | [API contract](api/tickets-analyze.md) |
| p95 analysis latency | ≤ 8 s | [MVP scope](product/mvp-scope.md) |
| Booking reference extraction recall | ≥ 0.98 | [Evaluation](evaluation.md) |
| Policy passages returned | Top 3 | [Grounding](architecture/grounding.md) |
| LLM retries | 2 on transient errors, 1 corrective retry on invalid output | [Architecture overview](architecture/overview.md) |
