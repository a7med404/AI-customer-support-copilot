# Glossary

Each term has one meaning across the docs and the code.

## Business (ParkFly)

- **ParkFly:** the fictional airport parking marketplace SupportPilot serves.
- **Car park operator:** a company running a car park listed on ParkFly, often with a shuttle to the airport.
- **Booking:** a traveller's reservation of a parking space for a period, identified by a booking reference.
- **Booking reference:** the booking's ID, prefixed `PF-` in synthetic data.
- **Payment:** the charge for a booking. Modelled only as status, amount and a fake transaction ID; no card data.
- **Refund:** money returned on a booking, with a status (for example requested, approved, paid, rejected).
- **Policy:** a fictional ParkFly rule document (for example cancellation, refunds, damage).

## Support workflow

- **Ticket:** one customer message submitted to SupportPilot for handling (whether a ticket can hold a thread of messages is D14).
- **Agent:** the human support agent handling a ticket and accountable for every reply.
- **Agent workspace:** the Nuxt.js + TypeScript application agents use: inbox, ticket view, analysis, verified facts, policies, next action, draft editing and approval. It displays backend results and computes no business rules.
- **Inbox:** the workspace's list of tickets, ordered by final priority.
- **Swagger:** FastAPI's generated API documentation page; a developer tool, not the agents' interface.
- **Analysis:** the response of `POST /api/v1/tickets/analyze`: interpretation, verified facts, policy passages, decision, warnings and meta.
- **Interpretation:** the AI-generated part of an analysis (summary, labels, priority suggestion, entities). Never treated as fact.
- **Decision:** the deterministic part of an analysis: final priority, rules fired and next action.
- **Category:** the type of issue, from the [ticket taxonomy](product/ticket-taxonomy.md).
- **Subcategory:** the specific issue within a category; always belongs to its category.
- **Intent:** what the customer wants done (for example `get_refund`, `get_status`), separate from what the ticket is about.
- **Priority:** `urgent`, `high`, `normal` or `low`. The **final priority** is the highest of the AI's suggestion, counted as at most `high`, and every escalation rule that fired; only R1 and R2 reach `urgent`.
- **Verified booking / confirmed booking:** *verified* means the booking service found the record; *confirmed* means its status is `confirmed`, so it can be used. A verified booking can also be `pending`, `cancelled` or `completed`.
- **Sentiment:** the customer's tone as detected from the ticket. Shown to the agent; never changes priority or next action.
- **Entity:** a structured detail extracted from the ticket text, from the [canonical entity list](product/ticket-taxonomy.md#entities-canonical-list). Always AI interpretation, never a verified fact.
- **Blocking subcategory:** a subcategory where the customer is typically stuck right now (for example `shuttle_not_arrived`); used by escalation rules R1 and R7.
- **Escalation rule:** deterministic code that can raise a ticket's priority, never lower it, and records why.
- **Next action:** a step the agent should take, chosen by the deterministic decision table from a fixed list. Suggested only; SupportPilot never carries it out.
- **Draft:** a reply SupportPilot proposes for a ticket, with states `generated`, `edited`, `approved` or `rejected` ([draft lifecycle](architecture/draft-lifecycle.md)). Never sent by SupportPilot.
- **Draft version:** one immutable text of a draft. Version 1 is the generated text; each saved agent edit adds a version.
- **Draft decision:** the agent's final verdict: approve a named version (acknowledging any fact-check flags) or reject with a reason. Terminal.
- **Approved:** a draft's final state after an agent approves a named version. It means approved inside SupportPilot, nothing more: SupportPilot has no sending capability. (The term "ready to send" is not used.)

## Grounding and trust

- **Lookup:** a deterministic call to the mocked booking, payment or refund service.
- **Verified fact:** a business value returned by a lookup. The only acceptable source of booking, payment or refund information.
- **Fact status:** `verified`, `not_found`, `not_looked_up` or `unavailable`.
- **Unknown:** a business fact without status `verified`. Shown explicitly, never guessed.
- **Investigation:** the part of an analysis that collects trusted information after the interpretation: verified facts from lookups, claim checks and relevant policies. Makes no decision ([Investigation](architecture/investigation.md)).
- **Claim:** something the ticket states (an extracted entity or a request field), for example an amount or a booking reference. Never a fact until a lookup confirms it.
- **Claim check:** a deterministic comparison of one claim with the verified record: `matches`, `differs` or `not_checkable` (nothing verified to compare with).
- **Customer claim:** something the customer states (for example "I was charged twice"). Reported in the interpretation as a claim, never adopted as a fact.
- **Warning:** a flag in an analysis telling the agent what to double-check; it never changes labels or facts.
- **Retrieval:** finding the policy passages relevant to a ticket.
- **Passage:** a section of a policy document returned by retrieval, with its document ID.
- **Citation:** a reference in a draft to the verified fact or passage it relies on.
- **Fact check:** code that compares business facts in a draft against lookup results.
- **Untrusted input:** content whose instructions are never followed: ticket text and retrieved passages.

## AI and evaluation

- **Provider interface:** the boundary through which all LLM calls go, so the provider can be replaced.
- **Replay provider:** an implementation of the provider interface that returns recorded responses, for keyless demos and deterministic tests. Never used for evaluation.
- **Keyword baseline:** a simple classifier based on keyword rules, used as the comparison point for LLM classification.
- **Prompt version:** an identifier for a stored prompt, recorded with every LLM call and evaluation result.
- **Adapter:** code translating between SupportPilot's ticket model and an external system such as a helpdesk.
- **Development set:** evaluation data used while tuning prompts.
- **Test set (held-out):** evaluation data used only for reported numbers.
- **Groundedness:** the share of a draft's claims supported by verified facts or cited passages.
- **Unsupported business fact:** a business fact in a draft that doesn't match any lookup result.
- **Baseline:** the reference result a metric is compared against (a simple classifier, or handling a ticket without SupportPilot).
