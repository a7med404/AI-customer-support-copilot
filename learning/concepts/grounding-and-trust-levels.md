# Grounding and trust levels

**In one line:** every piece of information says where it came from, and only business records count as facts.

## What it is
**Grounding** means tying answers to trusted sources instead of the model's memory. Here it's built into the response: each section has a `source`, and with it a trust level.

| Section | Source | Trust |
|---|---|---|
| `interpretation` | `llm` | Useful, never a fact |
| `verified_facts` | `business_api` | The only place booking, payment and refund data appears |
| `claim_checks` | `rules` | What the customer says, compared with the records |
| `policies` | `policy_retrieval` | ParkFly's wording; relevance may be imperfect |
| `decision` (next; rules decided in D1) | `rules` | Final priority and next action, by deterministic code |

## Why SupportPilot needs it
LLMs produce confident, plausible, wrong details. A support agent acting on an invented refund date creates real harm.

## Where it lives
- Separate Pydantic models per kind: `Interpretation`, `VerifiedFacts`, `ClaimCheck`, `PolicyPassage`. A value can't move from one to another without a lookup.
- `apps/api/tickets/schemas.py`: the response sections.

## How it works here
- An AI-extracted booking reference is only a **lookup key**. It becomes data only when the booking service returns that booking.
- The customer's claims stay claims ([claim checks](claim-checks.md)).
- Policy text is evidence, never a fact about this booking.
- The workspace shows each section under its own coloured sign plate.

## Common mistakes
- Putting AI output and records in one object "for convenience". Trust levels get lost.
- Letting the prompt include business data "to help". The model then repeats it as if verified.

## Related
[Grounding doc](../../docs/architecture/grounding.md) · [ADR 0004](../../docs/adr/0004-grounding-and-untrusted-input.md) · [Provenance](provenance-and-fact-statuses.md)
