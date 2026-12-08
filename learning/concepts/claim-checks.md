# Claim checks

**In one line:** compare what the customer claims with the verified records, field by field, without ever turning a claim into a fact.

## What it is
A deterministic comparison of each claim (booking reference, amount, date, car park, licence plate) with the records. The outcome is one of:
- `matches`: the records agree;
- `differs`: the records say otherwise;
- `not_checkable`: there's nothing verified to compare with. This is never read as "differs".

## Why SupportPilot needs it
Customers misremember, and sometimes exaggerate. The agent should see "you say €40, the booking was €89" without the system deciding who's right.

## Where it lives
- `apps/api/investigation/rules.py`: `check_claims` and the `_check_*` helpers.
- The API's `claim_checks` section (`source: rules`).

## How it works here
- Each check records `claimed_from`: `request_field` (typed by the agent) or `extracted` (read by the AI).
- Amounts compare exact `Decimal`s in the same currency; dates use the booking's range.
- Car parks ignore generic words, so "P3 car park" matches "ParkFly P3 Schiphol". The audit found and fixed exactly this.
- Any `differs` adds a `claim_differs_from_records` warning. Rules don't read claim checks: they're context, not inputs to decisions.

## Common mistakes
- Fuzzy matching with similarity scores. Exact comparison after normalisation is explainable.
- Overwriting a record with the customer's value.

## Related
[Investigation §4.3](../../docs/architecture/investigation.md#43-claims-and-claim-checks-new) · [Grounding](grounding-and-trust-levels.md)
