# 0020. Decision-engine refinements from the M3.7 design review

- **Status:** accepted (owner decision, 2026-12-09), with the [decision engine design](../architecture/decision-engine.md). Refines [ADR 0019](0019-bounded-ai-priority-and-rule-precedence.md) and extends R7.
- **Date:** 2026-12-09

## Context

Reviewing the decision engine design against the D1 rules found cases the rules left open or contradictory:
1. **Spam could be `high` with "no action needed".** R6 excluded spam, but an AI suggestion of `high`, or R4 firing on a reference in the spam, could still make it `high`; other rules excluded spam only by accident of category.
2. **"Outside the active window" was undefined for untrustworthy booking times.** A verified booking always has its times, but nothing checks that the end is after the start.
3. **The window boundaries and how times in different offsets compare** weren't stated.
4. **R6's "skip conditions" step seemed to contradict its own positive cases.** "If you don't refund me, I'll sue" is a threat, but it begins with "if".
5. **R4's "consistent payment data" had no structured input,** and mixed the charges' consistency with the refunds'.
6. **Next-action rows were identified only by their position.**

## Decision

- **Spam guard:** every rule R1–R7 has the precondition "subcategory is not `spam`", checked first. The AI suggestion counts as `low` for spam. Spam is always `low`, with `no_action_needed`.
- **Booking times have three window states:**
  - **Active:** `starts_at − 3 h ≤ received_at ≤ ends_at + 3 h`, inclusive.
  - **Outside:** valid times outside that range.
  - **Unknown:** `ends_at` is before `starts_at`, reported by investigation as `booking_ends_before_start`.

  Only *outside* leads to `blocked_outside_window` (`reply_with_information`). A blocked customer whose confirmed booking has unknown times gets the new row `blocked_booking_times_unknown` (`contact_car_park_operator`).
- **R7 covers unknown booking times:** a blocking ticket (not `get_information`) whose booking is verified and `confirmed` but whose window is unknown gets `high`. R1 still needs a provably active window, so unknown times never reach `urgent`. R7 keeps its ID; its reason names the case. Cancelled, pending and completed bookings stay outside R7: their status is known.
- **All time comparisons are between instants,** with offsets required. The R3 window is `received_at ≤ starts_at ≤ received_at + 48 h`, inclusive.
- **R6 conditions:** a threat in the main clause of a conditional counts; an action inside the condition, or in a question, doesn't.
  - **Where a condition ends:** at a comma, at `then`, or at a later first-person subject that starts a pattern. The condition's own subject never ends it.
  - **Hypothetical modals** are never intents.
  - **`sue` without an object** counts after a stated intent.
  - **"Charge back"** may be one word, two words or hyphenated.
  - **Every phrase of the original D1 list** has a positive test case; the intentionally unsupported uses are listed in the taxonomy.
- **Structured inconsistencies and two separate payment checks.** Investigation reports four finding kinds:
  - `charge_amount_mismatch`;
  - `refunds_exceed_charges`;
  - `refund_paid_on_unfinished_booking`;
  - `booking_ends_before_start`.

  R4 reads two separate states:
  - **Charge consistency**, from the payment record: not looked up, unavailable, verified and consistent, or verified and inconsistent.
  - **Refund comparison:** not evaluated, consistent, or inconsistent.

  R4 confirms a duplicate *from the charges*. It needs verified, consistent charges and a refund comparison that isn't inconsistent. A comparison that wasn't evaluated is reported as such, never as consistent.
- **Stable next-action row IDs** (for example `blocked_active_booking`, `legal_threat`). They're exposed in the API as the optional `decision.next_action.rule_id`.

## Alternatives

- **Spam keeps the AI suggestion; only R6 is excluded.** Leaves `high` priority with `no_action_needed`, the inconsistency this fixes.
- **Exclude spam only where it can actually co-occur (R4, R6).** Correct today, but it relies on the category layout staying as it is; the explicit guard doesn't.
- **Unknown booking times get `check_booking_manually`.** That action means "the booking service is unavailable"; the service answered here, so the operator is the more accurate route, matching cancelled and pending bookings.
- **Leave unknown booking times to the AI suggestion.** Rejected by the owner: they're as uncertain as an unverified booking and deserve the same `high` floor.
- **Treat an unevaluated refund comparison as blocking R4.** Safer on paper, but it would let a refund-service outage hide a duplicate charge that the charge records already prove.

## Consequences

- **The next-action table has 16 rows.** The test cases live in the [taxonomy](../product/ticket-taxonomy.md):
  - NA-01 to NA-46 (next action);
  - PR-01 to PR-25 (priority);
  - SG-01 to SG-09 (spam guard);
  - TW-01 to TW-11 (time windows);
  - R6-P01 to R6-P21 and R6-N01 to R6-N16 (threat matcher).
- **The analyze contract gains the optional `decision.next_action.rule_id`.**
- **A real duplicate charge or threat in a ticket the AI misreads as spam isn't raised.** The evaluation reports spam precision.
- **A blocked customer with a cancelled, pending or completed booking still relies on the AI suggestion** (at most `high`) for priority. Their status is known, unlike unknown times.
