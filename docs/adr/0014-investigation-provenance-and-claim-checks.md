# 0014. Investigation: provenance per record, claim checks and partial results

- **Status:** accepted (owner decisions D19–D22, 2026-12-07)
- **Date:** 2026-12-07
- **Extends:**
  - [ADR 0004](0004-grounding-and-untrusted-input.md) and [grounding](../architecture/grounding.md), whose division of responsibilities is unchanged;
  - the proposed `verified_facts` and `policies` sections of the [analyze contract](../api/tickets-analyze.md).

## Context

Milestone 3 adds investigation: booking, payment and refund lookups, plus policy retrieval, after the AI's interpretation. Most of it was designed in Milestone 0. A review brief asked for things the design left open:
- explicit customer claims;
- a source and timestamp on every fact;
- the behaviour when one source fails while others succeed;
- several references in one ticket;
- records that disagree with each other;
- policy retrieval failing.

The full design is in [Ticket investigation](../architecture/investigation.md).

## Decision

1. **Investigation runs inside the analysis.** One analysis is one LLM call plus investigation, returned together by both analysis endpoints. There's no separate investigation endpoint for now (D19).
2. **Provenance on each record.** Each fact (booking, payment, refund) carries `source`, `status`, `reason` and `retrieved_at`, and has `data` only when `verified`. Fields inside `data` don't repeat the envelope.
3. **Claim checks are a deterministic section.**
   - `claim_checks` compares the customer's values (extracted entities and request fields) with verified records, field by field: `matches`, `differs` or `not_checkable`.
   - `not_checkable` is never read as `differs`.
   - Rules don't read claim checks.
4. **Payment and refund lookups depend on a verified booking.** Without one they're `not_looked_up`, with the reason (`booking_not_found` or `booking_not_verified`). This changes Example 3 of the analyze contract (D20).
5. **Partial results are the norm.** Only an interpretation failure fails the analysis. Every investigation failure becomes a status plus a warning, and the other sources' results are kept.
6. **Lookups are by booking reference only, never by email or name.** A ticket's sender isn't an identity. With several valid references in the text, one is used, chosen by the existing order, and `multiple_booking_references` names the others.
7. **New warning codes:** `multiple_booking_references`, `claim_differs_from_records`, `business_data_inconsistent` and `policy_retrieval_unavailable`. Records that disagree are shown as recorded, with a warning, never silently reconciled.
8. **`policies.status`** distinguishes `retrieved`, `none_relevant` and `unavailable`. `meta.policy_version` records which policy texts were searched.
9. **Hand-written scenario fixtures** in `data/business/` come first, matching the inbox seed tickets. A generator script follows when evaluation needs volume (D21).
10. **No new dependencies.** Policy ranking is BM25 written in-house, over Markdown documents with a hand-parsed header.

## Alternatives

- **A field-level provenance envelope** (`{value, source, retrieved_at, status}` on every field). Rejected: every field of a record shares one source and one moment, so it adds nesting without information.
- **Letting the LLM compare claims with facts.** Rejected: the interpretation call never sees business data (ADR 0004), and comparison is mechanical.
- **A separate investigation endpoint.** It allows refreshing facts without a new LLM call. Deferred, not rejected (D19).
- **Searching bookings by customer email** to resolve a missing reference. Rejected: the sender is untrusted, and it would expose other people's bookings.
- **Failing the analysis when a business service is down.** Rejected: a partial, honest result is more useful, as the analyze contract already says.

## Consequences

- **More explicit for the agent:** conflicts between the customer and the records, and the reason for every unknown, are visible.
- **Changes in the contract and code:**
  - the analyze contract gains `claim_checks`, a `source` per fact, `policies.status`, `meta.policy_version` and four warning codes;
  - Example 3 changes if D20 is accepted;
  - `record_analysis` must receive the whole submission, not just the text.
- **Rules:** escalation rules and the decision table (D1) read verified facts only. Whether an inconsistent record counts as verified for a rule is decided with D1.
- **Future integrations:** a real integration is another implementation of the same ports, and the contract doesn't change.
