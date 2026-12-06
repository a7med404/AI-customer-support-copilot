# 0004. Business facts from deterministic lookups; policies from retrieval; LLM never the source of facts

- **Status:** accepted
- **Date:** 2026-12-06

Basis for acceptance: the principles were set by the project owner in the [brief](../product/brief.md) and `CLAUDE.md` (the LLM never invents booking, payment or refund information; facts come only from trusted mocked services; unknowns stay unknown; customer messages and retrieved documents are untrusted). The owner's review confirmed that business lookups are orchestrated by application code, not LLM tool calling, and decided the next-action mechanism (D2, [ADR 0007](0007-single-llm-call-deterministic-decisions.md)).

## Context

The [brief](../product/brief.md) requires that the LLM never invents booking, payment or refund information, that unknowns stay unknown, and that customer messages and retrieved documents are treated as untrusted. LLMs are good at reading messy text and writing replies, and unreliable as a source of facts.

## Decision

Split responsibilities by how much they can be trusted:

| Job | Done by | Trusted? |
|---|---|---|
| Classify (category, subcategory, intent), suggest priority, detect sentiment, extract entities, summarise | LLM, with structured (schema-validated) output | Suggestion only |
| Look up booking, payment, refund | Deterministic code calling the mocked business services, using the validated booking reference (request field first, then extracted) | Yes: the only source of business facts |
| Find relevant policies | Retrieval over the ParkFly policy documents, filtered by category, returning passages with document IDs | Content is trusted for meaning, but treated as untrusted for instructions |
| Apply escalation rules | Deterministic code (see [ADR 0006](0006-classification-and-escalation.md)) | Yes |
| Recommend a next action | Deterministic decision table over labels and fact statuses, from a fixed list (see [ADR 0007](0007-single-llm-call-deterministic-decisions.md)) | Suggestion only; never executed by the system |
| Write the draft | LLM, given only the verified facts, the retrieved passages and the ticket | Checked before shown |

Rules that follow:
- **Facts flow in one direction.** Business facts in a draft must match a value from a lookup result. A post-generation check compares facts in the draft (amounts, dates, statuses, booking references) against the lookup results and flags any that don't match.
- **Unknown stays unknown.** If a lookup fails or no booking reference is found, the facts are passed to the LLM as explicitly unknown, and the draft must say so or ask the customer.
- **Untrusted input is data, not instructions.** Ticket text and retrieved passages are clearly delimited in prompts. The LLM has no tools that change state, so a successful injection can at worst produce a bad draft, which a human reviews.
- **Lookups are driven by code, not chosen by the LLM.** The MVP pipeline is fixed (extract → look up → retrieve → draft) instead of an agent that picks tools. It's more predictable and easier to evaluate.
- **The LLM sits behind a provider interface.** The first implementation uses the official OpenAI Python SDK (per `CLAUDE.md`). Models can be swapped, and every call records model, prompt version, latency, tokens and estimated cost.

How these pieces work together, including conflicts between sources, is described in [Grounding](../architecture/grounding.md).

## Alternatives

- **Let an agent choose which lookups to call.** More flexible for odd tickets, but harder to evaluate and to make deterministic. Can be revisited once the fixed pipeline has a baseline.
- **Put business data into the retrieval index.** Simpler plumbing, but facts become fuzzy matches and can go stale; exact lookups are the right tool for exact data.
- **Fine-tune a model on support replies.** Doesn't stop invented facts and makes policy changes slow.

## Consequences

- "0 unsupported business facts" becomes checkable by code, not only by judgement.
- The fixed pipeline may handle unusual tickets badly; evaluation will show where.

## Open question

- **Can the public demo run without an OpenAI key?** If yes, the provider interface needs a replay implementation serving recorded responses. Decide before Milestone 2.
