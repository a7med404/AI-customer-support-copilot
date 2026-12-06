# Decisions register

Status of every decision raised during Milestone 0. A decision is **DECIDED** only when the project owner has settled it; where it is recorded is listed. Everything else needs the owner's input.

## Summary

| # | Decision | Status | Recorded in |
|---|---|---|---|
| D1 | Approve the refined ticket taxonomy, escalation rules and next-action table | **OPEN: awaiting approval of the revised version** | [Taxonomy](product/ticket-taxonomy.md), [ADR 0006](adr/0006-classification-and-escalation.md) |
| D2 | Next action by deterministic decision table | **DECIDED** | [ADR 0007](adr/0007-single-llm-call-deterministic-decisions.md) |
| D3 | Mock business services in-process | **DECIDED** | [ADR 0005](adr/0005-tech-stack.md) |
| D4 | Replay provider for keyless demos and deterministic tests | **DECIDED** | [ADR 0008](adr/0008-replay-llm-provider.md) |
| D5 | Model selection | **DECIDED: process** (evaluate two candidates). **OPEN: candidates and cost ceiling** | [Evaluation](evaluation.md#model-selection) |
| D6 | In-memory approval state behind an interface until Milestone 6 | **DECIDED** | [ADR 0009](adr/0009-approval-state-before-persistence.md) |
| D7 | No auth locally; auth and rate limiting before public deployment | **DECIDED** | [Security](security.md#deployment-access-control) |
| D8 | Swagger first; minimal agent UI later if needed | **DECIDED: Swagger for Milestones 1–6.** **OPEN: whether to build the UI** (decide at Milestone 7) | [Roadmap](roadmap.md) |
| D9 | Numeric thresholds are initial, configurable values subject to evaluation | **DECIDED: policy.** Values approved with D1 | [ADR 0005](adr/0005-tech-stack.md), list below |
| D10 | Size of the urgent test sample | **OPEN** (new) | [Evaluation](evaluation.md#honest-limits) |

## Still needing the owner's input

### D1. Approve the refined taxonomy

The taxonomy was revised after the independent review. The reviewed version is no longer the one being approved. Changes:

- `theft_or_loss` split into `vehicle_break_in`, `vehicle_theft` and `lost_property` (27 subcategories instead of 25).
- A canonical entity list added, with normalisation rules.
- Escalation rules revised: sentiment removed (R6 now matches legal or chargeback threat phrases), R1 limited to blocking subcategories and a 3-hour window, R2 limited to vehicle theft, R7 lowered from `urgent` to `high`. Each change is explained in the [taxonomy](product/ticket-taxonomy.md#changes-from-the-reviewed-version).
- An ordered next-action decision table added (its mechanism is decided by D2; its rows are part of D1).
- The R6 threat phrase list needs its first version agreed.

**Recommendation:** approve. This blocks the labelled dataset and the LLM output schema.

### D5. Model candidates and cost ceiling

The process is decided: run the Milestone 2 development set on two candidate OpenAI models and select the cheapest that meets the category macro-F1 and urgent-recall targets. Still needed from the owner:

- **Which two candidates.** Recommendation: one small, low-cost model and one larger model from the current OpenAI line-up, chosen at Milestone 2 so they're current.
- **A cost ceiling per analysis**, to judge results against. No figure has been set.

### D8. Minimal agent UI

Swagger is the working surface through Milestone 6. A handling-time study needs a realistic surface; timing people in Swagger would measure Swagger. Decide at Milestone 7 whether to run the study and build the smallest possible screen (one page: ticket, analysis, draft, approve), without a frontend framework.

### D10. Size of the urgent test sample

The plan has at least 40 urgent tickets in the held-out test set. If the system misses 2 of 40 (observed recall 0.95), the 95% confidence interval is roughly 0.83–0.99, so the result can't show the true recall is above 0.90.

- **Keep 40:** less labelling; report the interval and treat the target as indicative.
- **Raise to about 80:** the interval narrows to roughly ±0.05; costs about 40 more hand-checked urgent tickets.

**Recommendation:** raise to 80 urgent test tickets, since urgent recall is the safety-critical metric.

## Decided

| # | Decision | Notes |
|---|---|---|
| D2 | Next action chosen by a deterministic, ordered decision table over AI labels, fact statuses and fired rules | The LLM informs, code decides. An LLM-generated recommendation may be evaluated later against the table as baseline, via a new ADR |
| D3 | Mock booking, payment and refund services run in-process behind interfaces | An HTTP implementation can be added later behind the same interfaces |
| D4 | Replay provider for keyless demos and deterministic tests | Extends ADR 0003; evaluation never runs in replay mode |
| D5 (process) | Two candidate models evaluated on the development set before selecting one | Candidates and cost ceiling still open |
| D6 | Draft approval state in memory behind a storage interface until Milestone 6 | Demo-only; the approval rule is enforced in the application layer |
| D7 | No authentication for local use; API key and rate limiting required before any public deployment, plus a hard spend limit on the OpenAI account | Recorded in security |
| D8 (part) | Swagger is the working surface through Milestone 6 | UI decision at Milestone 7 |
| D9 (policy) | Thresholds live in configuration with documented defaults and are tuned through evaluation | The default values are below |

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
