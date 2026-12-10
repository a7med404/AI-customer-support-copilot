# Decision trail

Every important decision, why it was made, and what it led to. Decisions are numbered D1–D22 in the [open decisions register](../docs/open-decisions.md); the bigger ones have an ADR in [`docs/adr/`](../docs/adr/). Read a chain top to bottom: each decision causes the next.

## Chain 1: the AI advises, code decides

| Decision | Why | Led to |
|---|---|---|
| [ADR 0002](../docs/adr/0002-human-in-the-loop-assist.md): assist agents, never act autonomously | A wrong refund or a wrong message to a customer is expensive and hard to undo | No send endpoint anywhere; `advisory: true` on every analysis; human approval in Milestone 4 ([human in the loop](concepts/human-in-the-loop.md)) |
| [ADR 0004](../docs/adr/0004-grounding-and-untrusted-input.md): facts from lookups, policies from retrieval, the LLM never a source of facts | Models invent plausible numbers and dates | Separate response sections with a `source` each ([grounding](concepts/grounding-and-trust-levels.md)); customer text treated as untrusted ([prompt injection](concepts/prompts-and-injection.md)) |
| [ADR 0007](../docs/adr/0007-single-llm-call-deterministic-decisions.md) and D2: one LLM call per analysis; the next action by a decision table | Cheaper, faster, testable, explainable | The pipeline in the [code walkthrough](../docs/architecture/code-walkthrough.md); the decision table is decided (D1) and built next |
| [ADR 0006](../docs/adr/0006-classification-and-escalation.md) and D1 (decided 2026-12-08): AI classifies, deterministic rules escalate | Escalation must be predictable and auditable | The taxonomy's rules R1–R7 and the ordered next-action table; the decision layer is built next |
| [ADR 0019](../docs/adr/0019-bounded-ai-priority-and-rule-precedence.md), D1 revised (2026-12-09): the AI can't make a ticket `urgent`; operations before legal escalation | A review found cases where a legal threat hid a stranded customer and text alone reached `urgent` | Only R1 and R2 reach `urgent`; R6 is a threat matcher, not a word list; 15-row next-action table with 41 test cases |
| [ADR 0020](../docs/adr/0020-decision-engine-refinements.md), M3.7 design approved (2026-12-09): spam guard, booking-time states, R7 for unknown times, separate charge and refund checks, stable row IDs | Reviewing the engine design found spam that could be `high`, undefined "outside the window", and R4 inputs that mixed charges with refunds | The [decision engine design](../docs/architecture/decision-engine.md) and its test cases; implementation starts with structured inconsistencies |
| Unresolved-reference reasons (2026-12-10): no reference, a malformed one and one that matches no booking keep D1's action but get their own reasons | Asking for a reference the customer already gave reads as if it was never given | Reason templates RR-01 to RR-04 in the taxonomy; workspace label "Get or confirm a valid booking reference" |

## Chain 2: running without a paid model

| Decision | Why | Led to |
|---|---|---|
| [ADR 0008](../docs/adr/0008-replay-llm-provider.md) and D4: a replay provider | Demos and tests must work without an API key and give the same answer every time | [Replay provider](concepts/replay-provider.md); recordings in `apps/api/providers/recordings/`; evaluation refuses replay |
| [ADR 0003](../docs/adr/0003-standalone-api-with-adapters.md): a standalone API with adapters | Real systems plug in later without changing the core | [Interfaces and the composition root](concepts/interfaces-and-composition-root.md): provider, lookups, policy library and store are all swappable |
| D5: model chosen by evaluation (**candidates and cost ceiling open**) | "Which model?" is a measurement, not an opinion | [Evaluation](concepts/evaluation.md): dataset, keyword baseline, comparison and consistency tools |

## Chain 3: investigation

| Decision | Why | Led to |
|---|---|---|
| D3: mock business services run in-process | Realistic behaviour without infrastructure | `bookings/` and `payments/` with synthetic fixtures |
| D21: hand-written scenario fixtures first | Every fixture tells one story you can read; volume comes later | 18 bookings matching the inbox seed tickets (double charge, timeout, no payment, …) |
| D22 / [ADR 0014](../docs/adr/0014-investigation-provenance-and-claim-checks.md): provenance per record, claim checks, partial results | The agent must know where each fact came from, and what's unknown | [Provenance and fact statuses](concepts/provenance-and-fact-statuses.md), [claim checks](concepts/claim-checks.md), [partial failures](concepts/partial-failures.md) |
| D20: payment and refunds only for a verified booking | They're keyed by booking ID; guessing would mix up customers | `not_looked_up` with `booking_not_verified` instead of a guess |
| D19: investigation runs inside the analysis; no separate endpoint for now | One request, one LLM call, and the interpretation never comes from a client | Both analysis endpoints return `verified_facts`, `claim_checks` and `policies` (M3.6) |
| ADR 0014 decision 10: lexical retrieval written in-house | No new infrastructure for about 35 passages; easy to explain | [Lexical retrieval (BM25)](concepts/lexical-retrieval-bm25.md) |
| D9: thresholds are settings, tuned by evaluation (initial values approved with D1) | Magic numbers hide decisions | The policy relevance threshold is `0.0` until evaluation tunes it |

## Chain 4: the workspace

| Decision | Why | Led to |
|---|---|---|
| D8 / [ADR 0010](../docs/adr/0010-nuxt-agent-workspace.md): a Nuxt + TypeScript workspace is part of the product | Agents need a real tool; Swagger is for developers | `apps/web/`; every capability milestone ships backend and UI together |
| D12: a Nuxt server proxy plus types generated from OpenAPI | The browser never knows the backend's address; types can't drift from the API | `server/api/v1/[...path].ts`; `pnpm api:types`, and a check that fails when the types are stale |
| D13 / [ADR 0012](../docs/adr/0012-nuxt-ui-component-library.md): Nuxt UI | Accessible components without building them | Semantic colours, the wayfinding sign-plate design |
| D11, D14 / [ADR 0013](../docs/adr/0013-in-memory-ticket-store.md): an in-memory ticket store, one message per ticket | An inbox before the database milestone | `tickets/store.py`; lost on restart, by design |

## Chain 5: a codebase you can read

| Decision | Why | Led to |
|---|---|---|
| [ADR 0015](../docs/adr/0015-flat-feature-folders.md): one folder per feature, directly in `apps/api/` | Find a feature in one place instead of across layers | `core/`, `tickets/`, `interpretation/`, `providers/`, `investigation/`, `bookings/`, `payments/`, `policies/` |
| [ADR 0016](../docs/adr/0016-data-lives-with-its-owner.md): data lives with its module; evaluation assets in `evaluation/` | Ownership is visible; paths can't drift | `policies/data/`, `bookings/data/`, …; `evaluation/{datasets,results,reports}` |
| [ADR 0017](../docs/adr/0017-names-that-say-what-code-does.md): names that say what code does | No translating while reading | `use_cases.py`, `output_validation.py`, `BookingLookup`, the code walkthrough |

## Still open

| Decision | Blocks | Note |
|---|---|---|
| **D5**: second candidate model and cost ceiling | Picking the production model | One model measured so far |
| D10: size of the urgent test sample | Trusting urgent-recall numbers | Milestone 5 |
| D16: approver identity without authentication | Approval in Milestone 4 | |
| D18: draft lifecycle and representation | Response drafting in Milestone 4 | [Draft lifecycle](../docs/architecture/draft-lifecycle.md) |

D1 (taxonomy, rules, next actions) was decided on 2026-12-08: see [D1 decisions](../docs/open-decisions.md#d1-decisions-2026-12-08).
