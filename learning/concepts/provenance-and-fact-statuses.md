# Provenance and fact statuses

**In one line:** each fact says which service gave it and when, and every non-answer says why.

## What it is
**Provenance** is where a piece of data came from. Each fact (booking, payment, refund) is an envelope:

| `status` | Meaning | `data` | `retrieved_at` | `reason` |
|---|---|---|---|---|
| `verified` | The service returned a record | yes | yes | – |
| `not_found` | The service answered: no record | – | yes | – |
| `not_looked_up` | No valid key to ask with | – | – | why |
| `unavailable` | The service failed or timed out | – | – | why |

## Why SupportPilot needs it
"No refund" and "we couldn't check refunds" lead to very different replies to a customer.

## Where it lives
- `apps/api/investigation/models.py`: `Fact` (its validator enforces the table above), `VerifiedFacts` and its `unknowns`.
- `apps/api/investigation/investigate.py`: turns each service answer into a fact.

## How it works here
- **Never a negative from an unknown:** `refunds: []` (verified) means "no refunds exist", while `status: unavailable` means "we don't know".
- `unknowns` lists every fact that isn't verified, so the agent sees the gaps at a glance.
- Payment and refunds are looked up **only for a verified booking** (D20). Otherwise they're `not_looked_up` with `booking_not_verified`.
- Provenance is per record (D22): every field in `data` came from that service at `retrieved_at`.

## Common mistakes
- Showing an unknown as empty, zero or "no".
- Using one status for both "not found" and "failed".

## Related
[ADR 0014](../../docs/adr/0014-investigation-provenance-and-claim-checks.md) · [Partial failures](partial-failures.md) · [Claim checks](claim-checks.md)
