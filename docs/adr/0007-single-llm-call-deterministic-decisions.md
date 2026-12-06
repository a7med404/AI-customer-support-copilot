# 0007. One LLM call per analysis; policy selection and next action decided by code

- **Status:** proposed
- **Date:** 2026-12-06

## Context

`POST /api/v1/tickets/analyze` must return labels, entities, verified facts, policies, a priority and a recommended next action. Each LLM call adds latency, cost, a failure mode and something to evaluate. The [taxonomy](../product/ticket-taxonomy.md) gives every ticket a category and subcategory, which is enough for code to choose policies and a next action once the facts are known.

## Decision

The analysis pipeline makes **exactly one LLM call**, before any business lookup:

1. **LLM interpretation** of the ticket text only: summary, category, subcategory, intent, sentiment, priority suggestion with reason, and entities. Output is schema-constrained and validated.
2. **Deterministic business lookups** using the validated booking reference (from the request field if given, otherwise from extraction).
3. **Policy retrieval** filtered by category tags, ranked by lexical search over the ticket text.
4. **Escalation rules** over labels, entities and verified facts.
5. **Next action** chosen by a decision table over category, subcategory, intent, sentiment and fact statuses.

Drafting a reply is a separate endpoint and a separate LLM call (Milestone 4).

## Alternatives

- **A second LLM call that sees the facts and recommends the next action.** Handles odd cases better, but doubles latency and cost, and puts business data into a prompt that also contains untrusted ticket text. Worth trying later if the decision table underperforms in evaluation; the table then becomes its baseline.
- **An agent loop where the LLM chooses lookups and actions.** Most flexible, least predictable, hardest to evaluate. Contradicts [ADR 0004](0004-grounding-and-untrusted-input.md)'s fixed pipeline.
- **LLM-ranked policy retrieval.** Better relevance on paraphrased questions, at the cost of another call. Category filtering already narrows 10–20 documents to a handful.

## Consequences

- The analysis LLM call sees **only the ticket text**, never business data. A prompt injection in the ticket has no other customer's data to leak and no tool to call.
- Next-action quality depends on the decision table and the category label. Misclassification propagates, and the evaluation measures this.
- Analysis latency is roughly one LLM call plus fast local lookups.
- `CLAUDE.md` lists next-action recommendation as an AI feature. Under this ADR it is a deterministic feature that consumes AI labels. If you want it LLM-driven from the start, this ADR should be rejected.
