# 0006. AI classification with deterministic escalation rules

- **Status:** accepted (owner decision D1, 2026-12-08), with the refined [ticket taxonomy](../product/ticket-taxonomy.md). Amended by [ADR 0019](0019-bounded-ai-priority-and-rule-precedence.md) (2026-12-09): the AI suggestion counts as at most `high`, R2 is a precautionary escalation of a reported theft, R6 uses a threat matcher, and operational next actions come before R6
- **Date:** 2026-12-06

## Context

Urgent tickets must not be missed (target: urgent recall ≥ 0.95, see the [brief](../product/brief.md)), but every false `urgent` costs an agent's immediate attention. The LLM reads messy messages well but can be inconsistent. Some urgent situations can be recognised exactly from business data, for example a booking that is active right now.

## Decision

- The LLM labels each ticket with category, subcategory, intent and sentiment, and suggests a priority with a short reason, as schema-validated output.
- Deterministic **escalation rules** (R1–R7, defined in the [taxonomy](../product/ticket-taxonomy.md#escalation-rules)) then run on the labels, the ticket's `received_at`, verified facts and, for legal threats only, a fixed phrase list. Rules can only **raise** priority.
- The final priority is the highest of the AI suggestion and every fired rule. The response records the AI suggestion and each fired rule with its reason.
- Design principles for the rules:
  - **Verified facts drive time-based decisions.** "Active now" and "travelling soon" come from verified booking times, never from the customer's text.
  - **Sentiment never sets priority.** It's shown to the agent and evaluated, nothing more.
  - **Only two rules can reach `urgent`:** an active, verified booking with a blocking problem (R1), and vehicle theft (R2). Everything else reaches at most `high`, which limits false urgent escalations.
  - **An unverifiable booking can't lower urgency, but can't create it either.** R7 sets a `high` floor; the AI suggestion can still make it `urgent`.
- Rules and taxonomy are versioned (`rules_version`, `taxonomy_version` in the response). Thresholds are configuration ([ADR 0005](0005-tech-stack.md)).
- Refinements approved with D1 (2026-12-08):
  - **R7 skips information questions.** It doesn't fire when the AI intent is `get_information`: a question about access isn't a reported disruption.
  - **R4 needs consistent payment data.** Records that disagree can't confirm a duplicate charge.
  - **R6 has its first phrase list** (version 1, in the taxonomy).

## Alternatives

- **LLM only.** Simplest, but misses can't be guarded against, and there's no explanation tied to data.
- **Rules only.** Predictable, but brittle on free text; keyword rules miss rephrased urgency.
- **Rules that can also lower priority.** Would cut false alarms, but a wrong lowering is the costliest error. Revisit only with evidence from evaluation.
- **Sentiment-based escalation** (the reviewed version had `very_negative` → `high`). Dropped: anger doesn't measure time-criticality, and it would escalate every angry low-stakes ticket.

## Consequences

- Urgent recall becomes partly independent of the model, and every escalation has a clear reason.
- A stranded customer whose booking can't be verified relies on the AI suggestion for `urgent`. The evaluation reports recall for that scenario separately.
- The R6 phrase list can be triggered deliberately; it can only reach `high`, and the matched phrase is shown.
- Over-escalation is still possible. The evaluation reports precision for `urgent` alongside recall.
