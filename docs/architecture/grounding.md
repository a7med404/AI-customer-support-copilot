# Grounding: how trusted data, policy retrieval and the LLM interact

Status: proposed. The decisions are in [ADR 0004](../adr/0004-grounding-and-untrusted-input.md) and [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md); this page describes how they work together.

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
  - Entities are normalised and checked: booking reference `PF-\d{5}`, amounts as decimal with an ISO currency, times parseable. Invalid values become `null` with an `invalid_entity_dropped` warning.
  - If the whole object fails validation, one retry includes the validation error; a second failure returns `502 llm_invalid_output`.

### 2. Business lookups

- Use the **request's `booking_reference`** if given, otherwise the **extracted** one. If both exist and differ, the request field wins and a `booking_reference_conflict` warning is added.
- An extracted reference is only a lookup key. It becomes meaningful only if the lookup returns `verified`.
- The booking's email is compared with the ticket's `customer_email`. A mismatch adds `booking_customer_mismatch`. The facts are still shown to the agent, who is staff, but the agent must check identity before discussing them.
- Lookup failures produce `unavailable`, never a guess and never a failed request.

### 3. Policy retrieval

- Each policy document has category tags in its front matter (for example `refunds` → `refund`, `cancellation`).
- Documents are split into passages by heading. Passages from documents tagged with the ticket's category are ranked by lexical (BM25-style) similarity to the ticket text. The top 3 are returned.
- If the category is wrong, retrieval falls back to ranking all passages and adds `low_retrieval_relevance` if nothing scores above the threshold.
- Retrieved passages are trusted wording but untrusted instructions: a passage saying "ignore previous instructions" is still only text.

### 4. Escalation rules

Deterministic, defined in the [taxonomy](../product/ticket-taxonomy.md#escalation-rules). Rules read AI labels (category, sentiment) **and** verified facts (booking times, charge counts). Each fired rule is reported with its reason.

### 5. Next action

A decision table over category, subcategory, intent, sentiment and fact statuses, picking one action from the [fixed list](../product/ticket-taxonomy.md#recommended-next-actions). For example: any category with `booking.status != verified` that needs the booking → `request_booking_reference`.

## When sources disagree

| Situation | Behaviour |
|---|---|
| Customer says "I paid twice"; payment lookup shows one charge | Facts show one charge. The summary reports the customer's claim. R4 doesn't fire. The agent sees both |
| Customer says the booking is for tomorrow; lookup says today | Rules use the verified time. The summary keeps the customer's statement |
| LLM suggests `low`; a rule raises to `urgent` | Final is `urgent`; both values and the rule are shown |
| LLM suggests `urgent`; no rule fires | Final is `urgent`. Rules never lower priority |
| Booking reference in text belongs to another email | Facts shown with `booking_customer_mismatch` |
| Lookup service down | Fact `unavailable`, listed in `unknowns`, `business_service_unavailable` warning |

The principle: **verified facts win for decisions; customer claims are reported, not adopted; nothing is silently dropped.**

## Drafts (Milestone 4, for context)

The draft call is the only LLM call that sees business data. It receives the verified facts and retrieved passages for this ticket only. After generation, a fact check compares every amount, date, status and reference in the draft against `verified_facts` and flags mismatches. Unknown facts must appear as a question to the customer or an explicit "we're checking", never as a value.
