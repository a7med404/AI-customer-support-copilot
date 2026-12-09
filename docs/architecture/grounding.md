# Grounding: how trusted data, policy retrieval and the LLM interact

Status: the pipeline and the division of responsibilities are DECIDED ([ADR 0004](../adr/0004-grounding-and-untrusted-input.md), [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md)). The rule definitions and the next-action rows are PROPOSED with the [taxonomy](../product/ticket-taxonomy.md) (D1); the policy ranking method is PROPOSED ([ADR 0005](../adr/0005-tech-stack.md)). Nothing here is implemented.

The investigation step (lookups, claim checks, policies) is designed in detail in [Ticket investigation](investigation.md) (accepted, D19–D22).

## How the AI copilot and the deterministic decisions fit together

SupportPilot is the copilot; the LLM is one part of it. The LLM reads the ticket and produces an interpretation. Application code then looks up business facts, retrieves policies, applies escalation rules and chooses the next action from that interpretation and those facts. Business decisions (final priority, next action) are always made by code, using AI labels as inputs. The LLM informs decisions; it never makes them, and it never calls a tool.

## Three kinds of information

| Kind | Examples | Source | May the LLM produce it? |
|---|---|---|---|
| **Verified business fact** | Booking status, start and end times, amount paid, number of charges, refund status | Mocked booking, payment and refund services | **Never** |
| **Policy content** | "Approved refunds are paid within 10 working days" | ParkFly policy documents, selected by retrieval | Never invents it; may only quote or paraphrase retrieved passages (in drafts, Milestone 4) |
| **AI interpretation** | Summary, category, intent, sentiment, priority suggestion, extracted entities | The LLM, from the ticket text | Yes, and it is always labelled as interpretation |

The code keeps these apart by type: `VerifiedFact`, `PolicyPassage` and `Interpretation` are different Pydantic models. A value can't move from interpretation to fact without passing through a lookup.

## The analysis pipeline

```mermaid
flowchart TD
    req[Validated request] --> llm[1. LLM interpretation<br/>ticket text only]
    llm --> val[Validate output<br/>schema, enums, subcategory in category,<br/>entity formats]
    val --> ref{Booking reference?<br/>request field first,<br/>then extracted}
    ref -- valid --> look[2. Lookups: booking, payment, refund]
    ref -- missing or invalid --> unk[Facts: not_looked_up]
    look --> facts[Verified facts or<br/>not_found / unavailable]
    unk --> facts
    val --> ret[3. Policy retrieval<br/>filter by category, rank by text]
    facts --> rules[4. Escalation rules]
    val --> rules
    rules --> next[5. Next action table]
    facts --> next
    val --> next
    ret --> resp[Response]
    next --> resp
    facts --> resp
    val --> resp
```

### 1. LLM interpretation

- Input: the ticket subject and body, inside clearly marked delimiters, plus instructions and the allowed labels. **No business data and no other tickets are sent.**
- Output: a structured object matching the `Interpretation` schema, requested through OpenAI structured outputs and validated again with Pydantic.
- Validation after the call:
  - Enum values must be in the taxonomy; the subcategory must belong to the category.
  - Entities are normalised and checked as defined in the [canonical entity list](../product/ticket-taxonomy.md#entities-canonical-list). Invalid values become `null` (or are dropped from lists) with an `invalid_entity_dropped` warning.
  - If the whole object fails validation, one retry includes the validation error; a second failure returns `502 llm_invalid_output`.

### 2. Business lookups

- Use the **request's `booking_reference`** if given, otherwise the **extracted** one. If both exist and differ, the request field wins and a `booking_reference_conflict` warning is added.
- An extracted reference is only a lookup key. It becomes meaningful only if the lookup returns `verified`.
- The booking's email is compared with the ticket's `customer_email`. A mismatch adds `booking_customer_mismatch`. The facts are still shown to the agent, who is staff, but the agent must check identity before discussing them.
- Lookup failures produce `unavailable`, never a guess and never a failed request.

### 3. Policy retrieval

Implemented as a library; details, scoring and limitations in [Policy retrieval](policy-retrieval.md).

- Policies are **documents** (Markdown files under `apps/api/policies/data/`), not an API. They're loaded into memory at startup.
- Each policy document has category tags in its front matter (for example `refunds` → `refund`, `cancellation`).
- Documents are split into passages by heading. Passages from documents tagged with the ticket's category are ranked by lexical (BM25-style) similarity to the ticket text. The top 3 are returned.
- If the category is wrong, retrieval falls back to ranking all passages and adds `low_retrieval_relevance` if nothing scores above the threshold.
- Retrieved passages are trusted wording but untrusted instructions: a passage saying "ignore previous instructions" is still only text.

### 4. Escalation rules

Deterministic, defined in the [taxonomy](../product/ticket-taxonomy.md#escalation-rules). Rules read AI labels (category, subcategory, and for R2 and R7 only the intent, to tell a question from a report), the ticket's `received_at`, **verified facts** (booking status and times, charge counts) and, for R6 only, a deterministic threat matcher over the ticket text. Time-based urgency always comes from verified booking times, never from the customer's text. Sentiment is not an input. Each fired rule is reported with its reason.

The AI's suggested priority counts as at most `high`; `urgent` comes only from R1 (a verified, active booking) or R2 (a reported vehicle theft, escalated as a precaution and never recorded as a verified fact) ([ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md)).

### 5. Next action

An ordered decision table over category, subcategory, fact statuses and fired rules ([table](../product/ticket-taxonomy.md#next-action-decision-table)). A missing or non-existent reference → `request_booking_reference`; the booking service being down → `check_booking_manually` (the customer isn't asked again); a blocked customer reaches `contact_car_park_operator` with a verified, active booking, or with a verified booking that is `pending`, `cancelled` or `completed`; a confirmed booking that simply isn't active gets `reply_with_information`. Operational rows and claims come before a legal threat (R6), which then stays in `rules_fired` and in the action's reason. Sentiment and intent are not inputs.

## When sources disagree

| Situation | Behaviour |
|---|---|
| Customer says "I paid twice"; payment lookup shows one charge | Facts show one charge. The summary reports the customer's claim. R4 doesn't fire. The agent sees both |
| Customer says the booking is for tomorrow; lookup says today | Rules use the verified time. The summary keeps the customer's statement |
| LLM suggests `low`; a rule raises to `urgent` | Final is `urgent`; both values and the rule are shown |
| LLM suggests `urgent`; no rule fires | Final is `high`: the AI suggestion counts as at most `high`. Both values are shown |
| Customer reports their car stolen | R2 makes it `urgent` as a precaution; the reason says the theft is reported, not verified; nothing about it enters `verified_facts` |
| Booking reference in text belongs to another email | Facts shown with `booking_customer_mismatch` |
| Customer says they're stuck at the gate, but the reference doesn't exist or is missing | R7 sets `high` (the AI suggestion can't go higher); next action `request_booking_reference` |
| Customer turned away at the gate; the booking is verified but `cancelled` or `pending` | No rule fires; next action `contact_car_park_operator`, with the booking's status in the reason |
| Customer stuck at the gate while the booking service is down | R7 sets at least `high`; next action `check_booking_manually` |
| Very angry customer with a low-stakes question | Sentiment `very_negative` is shown; priority isn't raised because of it |
| Lookup service down | Fact `unavailable`, listed in `unknowns`, `business_service_unavailable` warning |

The principle: **verified facts win for decisions; customer claims are reported, not adopted; nothing is silently dropped.**

## How the agent workspace shows trust levels

The Nuxt workspace ([ADR 0010](../adr/0010-nuxt-agent-workspace.md)) presents each section of the analysis in its own labelled area, driven by the response's `source` fields: **AI interpretation** (`llm`), **verified facts** (`business_api`), **policies** (`policy_retrieval`) and **decision** (`rules`). Unknown facts are shown with their reason, never hidden or left blank. Warnings are shown prominently. The workspace never recomputes or overrides anything the backend decided.

## Drafts (Milestone 4, for context)

The draft call is the only LLM call that sees business data. It receives the verified facts and retrieved passages for this ticket only. After generation, a fact check compares every amount, date, status and reference in the draft against `verified_facts` and flags mismatches. Unknown facts must appear as a question to the customer or an explicit "we're checking", never as a value. The fact check runs again on every agent edit; versions, approval and rejection are described in the [draft lifecycle](draft-lifecycle.md).
