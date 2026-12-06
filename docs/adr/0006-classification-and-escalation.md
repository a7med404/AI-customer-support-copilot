# 0006. AI classification with deterministic escalation rules

- **Status:** proposed (depends on approving the [ticket taxonomy](../product/ticket-taxonomy.md))
- **Date:** 2026-12-06

## Context

Urgent tickets must not be missed (target: urgent recall ≥ 0.95, see the [brief](../product/brief.md)). The LLM reads messy messages well, but on its own it can be inconsistent. Some urgent situations can be recognised exactly from business data, for example a booking that is active right now.

## Decision

- The LLM labels each ticket with category, subcategory, intent and sentiment, and suggests a priority with a short reason, as schema-validated output.
- Deterministic **escalation rules** then run on the labels, the extracted entities and the **verified facts**. Rules can only **raise** priority, never lower it.
- The final priority is the highest of the AI suggestion and every rule that fires. The response records the AI suggestion and each fired rule with its reason.
- The labels, priority definitions and rules (R1–R7) live in the [ticket taxonomy](../product/ticket-taxonomy.md), the single source for code and evaluation. Rules and taxonomy are versioned (`rules_version`, `taxonomy_version` in the response).

## Alternatives

- **LLM only.** Simplest, but misses can't be guarded against, and there's no explanation tied to data.
- **Rules only.** Predictable, but brittle on free text; keyword rules miss rephrased urgency.
- **Rules that can also lower priority.** Would cut false alarms, but a wrong lowering is the costliest error. Revisit only with evidence from evaluation.

## Consequences

- Urgent recall becomes partly independent of the model, and every escalation has a clear reason.
- Rules that read verified facts also catch urgent cases the text understates ("small question about my booking" while the booking is active and access is refused).
- Over-escalation is possible. The evaluation reports precision for `urgent` alongside recall.
- The labelled dataset can't be built until the taxonomy is approved.
