# Decision engine: implementation design (M3.7)

Status: **APPROVED (2026-12-09), revision 3.** Approved by the owner after two review rounds; implementation follows the order in section 9.

The decision engine turns an analysis into a **final priority** and **one next action**, each traceable to the rules and evidence behind it. It implements the rules in the [taxonomy](../product/ticket-taxonomy.md#escalation-rules):
- D1, revised by [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md);
- the refinements in [ADR 0020](../adr/0020-decision-engine-refinements.md) (accepted).

It's deterministic: no LLM call, no I/O and no clock. The same input always gives the same decision.

## 1. Where it sits

```mermaid
flowchart LR
    T[tickets/use_cases.py<br/>record_analysis] --> A[interpretation<br/>analyze_ticket: 1 LLM call]
    T --> I[investigation<br/>investigate: lookups, claims, consistency, policies]
    T --> D[decision<br/>decide: rules + table]
    D --> I
    D --> A
```

`record_analysis` already runs interpretation, then investigation. It gains one step: `decide(...)` on their results. The decision is stored on `AnalysisRecord` and returned as the contract's `decision` section and `meta.rules_version`.

**What the engine does not do:**
- **It doesn't look anything up, re-check claims or re-check consistency.** Investigation owns lookups, claim checks, consistency findings and policy retrieval; the engine reads their structured results.
- **It doesn't read sentiment, claim checks or policies** to decide (D1). Policy passages are only quoted as supporting evidence.
- **It doesn't parse warning messages.**
- **It doesn't change the interpretation or the investigation.**

## 2. Module and file structure

A new feature folder, following [ADR 0015](../adr/0015-flat-feature-folders.md). Every file is pure logic, so tests need no mocks.

```text
apps/api/decision/
├── __init__.py
├── models.py        # NextAction, RuleId, NextActionRuleId, DecisionInput, Decision, FiredRule,   (M3.8.2)
│                    # Evidence, DecisionThresholds, RULES_VERSION
├── situation.py     # derive(input) -> Situation: the facts the rules read, computed once       (M3.8.2)
├── threats.py       # the R6 threat matcher: find_threat(text) -> ThreatMatch | None            (M3.8.2)
├── explain.py       # shared wording (times, origins, unknown cases) and evidence builders        (M3.8.3)
├── escalation.py    # R1–R7 as data, the spam guard, the rule reasons                            (M3.8.3)
├── next_action.py   # the 16-row table as data, first match                                      (M3.8.3)
└── decide.py        # decide(input) -> Decision; decide_situation() for a derived situation       (M3.8.3)

apps/api/investigation/rules.py   # changed: find_inconsistencies returns structured findings (G1)
apps/api/investigation/models.py  # changed: Inconsistency, InconsistencyKind; Investigation.inconsistencies

apps/api/tests/decision/
├── test_models.py           # identifiers vs the documents, decision consistency rules           (M3.8.2)
├── test_threats.py          # R6-P01 … R6-P21, R6-N01 … R6-N16, phrase coverage, conditions      (M3.8.2)
├── test_situation.py        # booking states, TW-01 … TW-11, charge and refund states, provenance (M3.8.2)
├── test_escalation.py       # one test per rule, PR-01 … PR-25, spam guard SG-01 … SG-09          (M3.8.3)
├── test_next_action.py      # NA-01 … NA-46, RR-01 … RR-04, stable IDs, R6 note                 (M3.8.3)
├── test_decide.py           # the 19 review scenarios end to end, boundaries, thresholds         (M3.8.3)
└── test_invariants.py       # exhaustive checks over every enum combination                      (M3.8.3)
```

**Why several small files instead of one `rules.py`:**
- **`threats.py`** is text matching with its own test cases and nothing to do with facts.
- **`escalation.py` and `next_action.py`** keep the two evaluations visibly separate.
- **`situation.py`** is the one place where facts become the states the rules read.

**Dependencies:**
- `decision` imports from `core` (taxonomy enums), `interpretation.models` (`Interpretation`, `TicketText`), `investigation.models` (`Investigation`, `FactStatus`, `InconsistencyKind`) and `bookings.models` (`BookingStatus`).
- `tickets` imports `decision`. Nothing imports `tickets` from `decision`.
- There's no FastAPI, no provider, no settings object and no logging of ticket text.

## 3. Input and output contracts

### Input

```python
@dataclass(frozen=True)
class DecisionInput:
    """Everything the rules may read. Built by record_analysis from validated data only."""
    ticket: TicketText              # subject and body: read only by the R6 matcher
    received_at: datetime           # offset-aware (validated by the request schema)
    interpretation: Interpretation  # category, subcategory, intent, priority_suggestion
    investigation: Investigation    # verified facts, inconsistencies, policies
```

The engine never sees the customer's email or booking-reference field directly. The investigation already turned those into facts.

### Structured inconsistencies (from investigation, G1)

```python
class InconsistencyKind(StrEnum):
    CHARGE_AMOUNT_MISMATCH = "charge_amount_mismatch"                   # blocks R4
    REFUNDS_EXCEED_CHARGES = "refunds_exceed_charges"                   # blocks R4
    REFUND_PAID_ON_UNFINISHED_BOOKING = "refund_paid_on_unfinished_booking"
    BOOKING_ENDS_BEFORE_START = "booking_ends_before_start"             # new check; window unknown

class Inconsistency(_Model):
    kind: InconsistencyKind
    message: str           # the text the business_data_inconsistent warning is built from
```

`Investigation` gains `inconsistencies: tuple[Inconsistency, ...]`. It's internal; the API keeps showing the warning only. Each check runs only when the records it compares are verified, so an unavailable record never produces, or hides, a finding.

### The situation (derived once, then read by both evaluations)

```python
class BookingSituation(StrEnum):
    MISSING_REFERENCE = "missing_reference"  # booking not_looked_up: no valid reference (none, or malformed)
    NOT_FOUND = "not_found"                  # looked up with a reference; no such booking (M3.8.2)
    SERVICE_DOWN = "service_down"            # booking unavailable
    VERIFIED = "verified"

class Window(StrEnum):
    ACTIVE = "active"     # starts_at − 3 h ≤ received_at ≤ ends_at + 3 h, inclusive
    OUTSIDE = "outside"   # valid times, outside that range
    UNKNOWN = "unknown"   # times can't be trusted (booking_ends_before_start)

class ChargeConsistency(StrEnum):                   # from the payment record alone
    NOT_LOOKED_UP = "not_looked_up"                  # no verified booking to ask with
    NOT_FOUND = "not_found"                          # the service answered: no payment record (M3.8.2)
    UNAVAILABLE = "unavailable"
    VERIFIED_CONSISTENT = "verified_consistent"      # no charge_amount_mismatch
    VERIFIED_INCONSISTENT = "verified_inconsistent"  # charge_amount_mismatch

class RefundComparison(StrEnum):                     # refunds against charges
    NOT_EVALUATED = "not_evaluated"                  # refund or payment not verified: unknown, never "consistent"
    CONSISTENT = "consistent"
    INCONSISTENT = "inconsistent"                    # refunds_exceed_charges

@dataclass(frozen=True)
class Situation:
    category: Category
    subcategory: Subcategory
    intent: Intent
    spam: bool
    blocking: bool                         # subcategory in BLOCKING_SUBCATEGORIES
    booking_related: bool                  # category in BOOKING_RELATED_CATEGORIES
    booking: BookingSituation
    booking_fact: Fact[BookingData]        # provenance: status, reason, retrieved_at
    reference_used: BookingReferenceUsed | None  # the reference looked up and its origin (for RR reasons)
    booking_status: BookingStatus | None   # only when VERIFIED
    window: Window | None                  # only when VERIFIED and confirmed
    starts_within_r3_window: bool          # confirmed, valid times, received_at ≤ starts_at ≤ received_at + 48 h
    charges: ChargeConsistency
    payment_fact: Fact[PaymentData]        # provenance
    successful_charges: int | None         # only when the payment is verified
    refund_comparison: RefundComparison
    inconsistencies: frozenset[InconsistencyKind]
    policy_passages: tuple[str, ...]       # retrieved passage IDs, for the answer rows' evidence
    threat: ThreatMatch | None             # R6 matcher result on subject and body
    received_at: datetime

    @property
    def reference_unresolved(self) -> bool: ...  # MISSING_REFERENCE or NOT_FOUND (not SERVICE_DOWN)
```

**Times are compared as instants.** Every timestamp carries its offset, so `11:00+01:00` equals `10:00Z`; comparisons never use wall-clock digits. A timestamp without an offset would be a bug upstream: `situation.derive` rejects it with an error instead of guessing.

### Output

```python
class Evidence(BaseModel):          # where a reason comes from
    kind: Literal["verified_fact", "lookup", "request", "ai_label", "ticket_text", "policy", "threshold", "finding"]
    path: str                       # e.g. "verified_facts.booking.data.starts_at"
    value: str                      # e.g. "2026-12-06T07:00:00Z"

class FiredRule(BaseModel):
    rule_id: RuleId
    raised_to: Priority
    reason: str
    evidence: tuple[Evidence, ...]

class PriorityDecision(BaseModel):
    final: Priority
    ai_suggestion: Priority         # as the AI gave it
    ai_counted_as: Priority         # min(ai_suggestion, high), or low for spam; nothing else is accepted
    rules_fired: tuple[FiredRule, ...]   # in rule order R1…R7

class NextActionDecision(BaseModel):
    action: NextAction
    rule_id: NextActionRuleId       # stable row ID, e.g. "blocked_active_booking"
    reason: str                     # the row's reason, plus the R6 note when it applies
    r6_noted: bool                  # True when the R6 note was added (rows 2–7)
    evidence: tuple[Evidence, ...]

class Decision(BaseModel):
    source: Literal["rules"] = "rules"
    priority: PriorityDecision
    next_action: NextActionDecision
    rules_version: str
```

`NextAction` (9 values), `RuleId` (7) and `NextActionRuleId` (16) are `StrEnum`s in `decision/models.py`. **No new action values.**

**What the API returns:**
- **The contract's current fields:**
  - `decision.source`;
  - `decision.priority.final`, `decision.priority.ai_suggestion`, and `decision.priority.rules_fired[]` with `rule_id`, `raised_to` and `reason`;
  - `decision.next_action.action` and `decision.next_action.reason`;
  - `meta.rules_version`.
- **Approved addition:** `decision.next_action.rule_id`, the stable row ID, optional (contract updated).
- **Internal only** (stored, tested, used by evaluation): `ai_counted_as`, `r6_noted` and `evidence`.

### Example: a blocked customer who also threatens legal action (scenario 14, NA-26)

Input (abridged):

```json
{
  "ticket": { "subject": "Barrier", "body": "The barrier won't open. I will sue you if I miss my flight." },
  "received_at": "2026-12-06T07:20:00+01:00",
  "interpretation": { "category": "arrival_access", "subcategory": "entry_refused", "intent": "report_problem",
                      "priority_suggestion": { "level": "urgent", "reason": "Customer is stuck at the barrier." } },
  "investigation": { "verified_facts": { "booking": { "status": "verified",
      "data": { "booking_status": "confirmed", "starts_at": "2026-12-06T06:00:00Z", "ends_at": "2026-12-13T18:00:00Z" } },
      "payment": { "status": "verified" }, "refund": { "status": "verified" } },
    "inconsistencies": [] }
}
```

Internal `Decision`:

```json
{
  "source": "rules",
  "priority": {
    "final": "urgent", "ai_suggestion": "urgent", "ai_counted_as": "high",
    "rules_fired": [
      { "rule_id": "R1_active_booking_blocked", "raised_to": "urgent",
        "reason": "The customer reports entry_refused, and booking PF-48213 is verified, confirmed and active (2026-12-06 06:00 UTC to 2026-12-13 18:00 UTC; ticket received 2026-12-06 06:20 UTC).",
        "evidence": [
          { "kind": "ai_label", "path": "interpretation.subcategory", "value": "entry_refused" },
          { "kind": "verified_fact", "path": "verified_facts.booking.data.booking_status", "value": "confirmed" },
          { "kind": "verified_fact", "path": "verified_facts.booking.data.starts_at", "value": "2026-12-06T06:00:00Z" },
          { "kind": "threshold", "path": "r1_window", "value": "3 h before start to 3 h after end, inclusive" } ] },
      { "rule_id": "R6_legal_or_chargeback_threat", "raised_to": "high",
        "reason": "Potential legal or chargeback threat in the ticket: \"I will sue you if I miss my flight.\"",
        "evidence": [ { "kind": "ticket_text", "path": "body", "value": "I will sue you if I miss my flight." } ] }
    ]
  },
  "next_action": {
    "action": "contact_car_park_operator", "rule_id": "blocked_active_booking", "r6_noted": true,
    "reason": "The customer is blocked during an active booking; the operator can act on site. Potential legal or chargeback threat also detected (\"I will sue you if I miss my flight.\"): inform the team lead.",
    "evidence": [ { "kind": "verified_fact", "path": "verified_facts.booking.data.car_park.operator", "value": "Polder Parking BV" } ]
  },
  "rules_version": "1"
}
```

What the API returns:

```json
"decision": {
  "source": "rules",
  "priority": { "final": "urgent", "ai_suggestion": "urgent",
    "rules_fired": [ { "rule_id": "R1_active_booking_blocked", "raised_to": "urgent", "reason": "…" },
                     { "rule_id": "R6_legal_or_chargeback_threat", "raised_to": "high", "reason": "…" } ] },
  "next_action": { "action": "contact_car_park_operator", "rule_id": "blocked_active_booking",
                   "reason": "… inform the team lead." }
}
```

Contrasting cases:
- **PR-01:** an invoice request saying "URGENT", AI `urgent`, no rule fires. Result: `final: "high"`, `default` → `reply_with_information`.
- **PR-11:** spam with AI `urgent`. Result: `final: "low"`, `spam` → `no_action_needed`.

## 4. Rule evaluation flow

```mermaid
flowchart TD
    IN[DecisionInput] --> S[derive Situation<br/>once, from facts, findings and labels]
    S --> P[Priority: evaluate ALL rules R1–R7<br/>each fires or not, independently]
    S --> N[Next action: rows 1–16 in order<br/>FIRST match wins]
    P --> F[final = max of the AI suggestion, capped, and every raised_to]
    P -- R1 fired? R6 fired + sentence --> N
    F --> OUT[Decision]
    N --> OUT
```

1. **Derive the situation** (`situation.derive`). All fact interpretation happens here, once:
   - the booking situation, status and window;
   - the R3 window;
   - the charge consistency, successful charges and the refund comparison;
   - the threat.

   Each value records the evidence it came from.
2. **Evaluate priority rules** (`escalation.py`). Rules are data, a tuple of `PriorityRule(rule_id, raises_to, applies)`, where `applies(situation) -> FiredRule | None`. Every rule is evaluated; none depends on another's result or order. Then:
   ```python
   ai_counted_as = Priority.LOW if situation.spam else min(ai_suggestion, Priority.HIGH)  # ADR 0019, 0020
   final = max([ai_counted_as, *(r.raised_to for r in fired)])
   ```
   **The spam guard** is checked once, before every rule's own condition: for spam, no rule is evaluated further, R1 to R7 alike, so a spam ticket is always `low`. It doesn't rely on spam's category making the other conditions impossible.
3. **Choose the next action** (`next_action.py`). The table is data too, a tuple of `Row(rule_id, applies, action, reason)` in taxonomy order. The mechanics are a five-line loop: return the first row whose `applies(situation, fired)` is true. `default` always applies, so a match is guaranteed (asserted at import).
   - The table reads `situation` plus two outputs of step 2: whether R1 fired (`blocked_active_booking`) and whether R6 fired (`legal_threat` and the note).
   - **Unresolved-reference reasons:** rows `blocked_no_reference` and `booking_no_reference` choose their reason from the booking situation (`MISSING_REFERENCE` with the fact's `reason`, or `NOT_FOUND`) and, for `NOT_FOUND`, from `booking_reference_used.origin` ([templates](../product/ticket-taxonomy.md#reasons-for-an-unresolved-reference)). Their evidence cites the booking fact's status and reason, and the reference and its origin.
   - **The R6 note:** if R6 fired and the matched row comes before `legal_threat`, the reason ends with `Potential legal or chargeback threat also detected ("<sentence>"): inform the team lead.` and `r6_noted` is true. Spam can't have R6, so in practice that's rows 2–7.
4. **Assemble** the `Decision` with `RULES_VERSION = "1"`.

**Business rules vs. mechanics.** The rule and row definitions (conditions, levels, actions, reason templates) are declarative tuples that read like the taxonomy tables. The mechanics are two tiny functions: "evaluate all" and "first match". No rules engine, registry or plugin system.

**How each rule reads the situation** (all return `None` for spam):

| Rule | `applies` when | Evidence recorded |
|---|---|---|
| R1 | `blocking and window == ACTIVE` (provably active: confirmed, valid times, inside the window) | subcategory; booking status, `starts_at`, `ends_at`; `received_at`; window threshold |
| R2 | `subcategory == vehicle_theft and intent != get_information` | subcategory, intent; reason says "reported, not verified" |
| R3 | `category in {booking, cancellation} and starts_within_r3_window` | category; booking status, `starts_at`; `received_at`; 48 h threshold |
| R4 | `charges == VERIFIED_CONSISTENT and successful_charges > 1 and refund_comparison != INCONSISTENT` | successful-charge count; the charge-consistency state; the refund comparison's state, recorded as "not evaluated" when it is, never as "consistent" |
| R5 | `subcategory in {vehicle_damage, vehicle_break_in}` | subcategory |
| R6 | `threat is not None` | the matched sentence (original casing, ≤ 200 characters) and pattern |
| R7 | `blocking and intent != get_information and (booking != VERIFIED or (status == confirmed and window == UNKNOWN))` | subcategory, intent; booking fact status and reason, or the `booking_ends_before_start` finding; the reason names which case applied |

**How each next-action row reads it:**

| # | Row ID | `applies` when |
|---|---|---|
| 1 | `spam` | `spam` |
| 2 | `safety_incident` | subcategory in damage, break-in, theft |
| 3 | `blocked_no_reference` | `blocking and reference_unresolved` (missing reference or not found) |
| 4 | `blocked_service_down` | `blocking and booking == SERVICE_DOWN` |
| 5 | `blocked_active_booking` | `blocking and R1 fired` |
| 6 | `blocked_booking_not_usable` | `blocking and booking == VERIFIED and status in {pending, cancelled, completed}` |
| 7 | `blocked_booking_times_unknown` | `blocking and status == confirmed and window == UNKNOWN` |
| 8 | `legal_threat` | R6 fired |
| 9 | `feedback` | subcategory `feedback` |
| 10 | `blocked_outside_window` | `blocking and status == confirmed and window == OUTSIDE` |
| 11 | `lost_property` | subcategory `lost_property` |
| 12 | `booking_no_reference` | `booking_related and reference_unresolved` |
| 13 | `booking_service_down` | `booking_related and booking == SERVICE_DOWN` |
| 14 | `payment_or_refund` | subcategory in the six payment and refund subcategories |
| 15 | `unclear` | subcategory `unclassifiable` |
| 16 | `default` | always |

## 5. Missing, unavailable, unverified and inconsistent data

The rule is the taxonomy's: **unknown is never negative.** Each case maps to exactly one representation in `Situation`:

| Data state | How the situation represents it | Effect |
|---|---|---|
| Booking `not_looked_up` (no valid reference: none given, or malformed; the fact's `reason` says which) | `booking = MISSING_REFERENCE`; `window = None` | R1, R3 don't fire; R7 can; `blocked_no_reference` or `booking_no_reference` |
| Booking `not_found` (a reference was looked up; the service has no such booking) | `booking = NOT_FOUND` | Kept distinct for reasons and evidence, but the rules treat it as the taxonomy's "missing reference" group (`Situation.reference_unresolved`): same rows, R7 can fire. Never read as "the customer has no booking" |
| Booking `unavailable` | `SERVICE_DOWN` | R1, R3 don't fire; R7 can; `blocked_service_down` or `booking_service_down`, never asking again |
| Booking verified, `pending`/`cancelled`/`completed` | `VERIFIED`, `window = None` | R1, R3, R7 don't fire; a blocked customer gets `blocked_booking_not_usable` |
| Booking confirmed, times valid and outside | `window = OUTSIDE` | R1 doesn't fire; `blocked_outside_window` (after `legal_threat`) |
| Booking confirmed, `booking_ends_before_start` | `window = UNKNOWN`; `starts_within_r3_window = False` | R1, R3 don't fire; **R7 fires (`high`)** unless the intent is `get_information`; `blocked_booking_times_unknown`. Never treated as outside |
| Booking times missing | Can't happen for a verified booking (the model requires both); an unverified booking has no window | — |
| Payment not looked up (no verified booking) | `charges = NOT_LOOKED_UP` | R4 doesn't fire |
| Payment `not_found` (the service has no payment record for the booking) | `charges = NOT_FOUND` | R4 doesn't fire. Not "no charges" in the sense of a refund owed: only that no record exists |
| Payment `unavailable` | `charges = UNAVAILABLE` | R4 doesn't fire. Never "consistent", never "one charge" (PR-21) |
| Payment verified, `charge_amount_mismatch` | `charges = VERIFIED_INCONSISTENT` | R4 doesn't fire (NA-23, PR-20) |
| Payment verified, charges match the price | `charges = VERIFIED_CONSISTENT` | R4 can fire, subject to the refund comparison |
| Refunds exceed charges | `refund_comparison = INCONSISTENT` | R4 doesn't fire (PR-18) |
| Refund unavailable or not looked up | `refund_comparison = NOT_EVALUATED` | Doesn't block R4, which rests on the charges; R4's evidence says "refund comparison not evaluated", never "consistent" (PR-17) |
| Booking findings (`refund_paid_on_unfinished_booking`) | Ignored by R1, R3, R4 | They read the booking or the charges as recorded (D1) |
| Policies `unavailable` or `none_relevant` | Not read | Rules never use policies; evidence simply has no passage |
| Claims that differ | Not read | Claims never decide (D1); the warning stays for the agent |
| `subject` missing | Matcher reads the body only | — |

Interpretation failure isn't a case here: without a valid interpretation there is no analysis, so the engine never runs (existing behaviour).

## 6. Testing strategy

All tests are unit tests of pure functions, plus endpoint and integration tests with the replay provider. No real OpenAI calls. Test case IDs refer to the [taxonomy](../product/ticket-taxonomy.md#decision-table-test-cases).

1. **R6 matcher (`test_threats.py`):**
   - **The taxonomy cases:** R6-P01 to R6-P21 must fire, and R6-N01 to R6-N16 must not, parametrised straight from the taxonomy. They include conditional threats with and without a comma (P10–P12), hypotheticals (N13–N15) and modals (N16).
   - **Phrase coverage:** a test checks that every phrase of the original D1 list appears in at least one positive case (the coverage table in the taxonomy).
   - **Normalisation:**
     - curly apostrophes (`I’ll sue you`);
     - contractions (`we're going to`);
     - line breaks as sentence ends;
     - a question followed by a threat in the next sentence: fires on the second.
   - **The reported sentence** is the matched one, in the customer's original casing, capped at 200 characters with `…`. `subject` and `body` are both searched.
2. **Situation (`test_situation.py`):**
   - **TW-01 to TW-11:** exact boundaries, one second outside, mixed offsets, end before start, and the R3 window.
   - **Payment states:** each charge-consistency state and each refund-comparison state, from real `Fact` objects; an unavailable refund gives `NOT_EVALUATED`, never `CONSISTENT`.
   - **No offset:** a time without one raises an error instead of being guessed.
   - **Investigation's consistency checks:** each finding kind is produced only from verified records; for example, refunds aren't compared when the refund is unavailable.
3. **Priority rules (`test_escalation.py`):**
   - **Each rule, both ways:** for every rule, one case where it fires and one where each of its conditions fails.
   - **The AI bound,** and spam with every AI priority.
   - **PR-01 to PR-25**, including the payment split (PR-17 to PR-21) and R7 for unknown times (PR-22 to PR-25).
   - **The spam guard, SG-01 to SG-09:** one case per rule, building that rule's condition fully satisfied *and* spam, by constructing the situation directly even where the taxonomy makes the combination impossible. Plus one case with every condition at once and AI `urgent`.
4. **Next-action table (`test_next_action.py`):**
   - **NA-01 to NA-46,** asserting the row ID and the action.
   - **RR-01 to RR-04:** the unresolved-reference reasons, on both rows.
   - **The R6 note** appears exactly when R6 fired and the row comes before `legal_threat`.
   - **Every `NextAction` value** is returned by at least one row.
   - **The order:** the table's IDs, in order, equal the taxonomy's 16 rows.
5. **Whole decisions (`test_decide.py`):**
   - **All 19 review scenarios run end to end** (M3.8.3): a real interpretation and a real investigation (the committed fixtures; a fake booking service only for scenario 19, whose booking times are inconsistent), then `derive()` and `decide()`. No `Situation` is built by hand. Each asserts the rules fired, the final priority, the AI suggestion, the row and the action. Scenario 7 includes differing claim checks and shows they don't change the decision; scenario 19 runs through investigation's `booking_ends_before_start` finding.
   - R6-P01 to R6-P21 cover every phrase of the original D1 list (the coverage table in the taxonomy).
   - Fact statuses produced the way investigation produces them, for example a booking lookup that times out.
6. **Invariants (`test_invariants.py`):** exhaustive enumeration, which is fast because the domains are small:
   - **The inputs:** every subcategory (28) × intent (9) × booking situation (missing, down, verified × {pending, cancelled, completed, confirmed × {active, outside, unknown}}) × charge consistency (4) × refund comparison (3) × AI priority (4) × threat (yes, no).
   - **The checks:**
     - exactly one row matches;
     - `final ≥ ai_counted_as`;
     - `final == urgent` ⇒ R1 or R2 fired;
     - **spam guard:** spam ⇒ no rule in R1–R7 fired, `final == low`, row `spam`, for every combination of the other inputs;
     - R6 fired ⇒ the row is `legal_threat`, or the note is present;
     - a blocked customer with an unverified booking ⇒ never `contact_car_park_operator`;
     - `SERVICE_DOWN` ⇒ never `request_booking_reference`;
     - `window == UNKNOWN` ⇒ never `blocked_outside_window`, and R1 never fires;
     - blocking, not spam, not `get_information`, and `window == UNKNOWN` ⇒ R7 fired and `final == high`;
     - `urgent` ⇒ the window was provably active (R1) or R2 fired;
     - R4 fired ⇒ `charges == VERIFIED_CONSISTENT` and `refund_comparison != INCONSISTENT`;
     - `no_action_needed` ⇒ `final` is the AI's level, or `low` for spam, and R6 didn't fire;
     - sentiment changes nothing (vary it, same output).
7. **Contract and integration:**
   - **Enums match the documents:** `NextAction`, `RuleId` and `NextActionRuleId` match the contract and taxonomy tables, like the existing `tests/core/test_taxonomy.py`.
   - **Endpoint:** an endpoint test that `decision` and `meta.rules_version` appear, with replay.
   - **Example 3:** the taxonomy's integration test, a booking-service timeout giving Example 3 of the contract.
8. **Evaluation (Milestone 3 exit criteria, a later task):**
   - Add expected decisions to the development set's business scenarios.
   - The runner reports rules-fired accuracy, final-priority urgent recall and precision, next-action accuracy and spam precision.
   - The unverified-blocked scenario is reported separately.

## 7. Gaps between the D1 documents and the code

| # | Gap | Fix |
|---|---|---|
| G1 | **R4 can't tell which records disagree:** `find_inconsistencies` returned one joined string. **Implemented (M3.8.1):** `Investigation.inconsistencies` | **Structured findings** (section 3); R4 blocked by `charge_amount_mismatch` and `refunds_exceed_charges`; `booking_ends_before_start` is a new check. The warning text is built from the findings, so the API is unchanged |
| G2 | **No rule thresholds in code:** D9 says they're configuration | `DecisionThresholds` with the approved defaults (3 h, 3 h, 48 h), passed into `decide`; wired to settings when tuning needs it |
| G3 | **No `NextAction`, `RuleId` or row ID enums** | Add them in `decision/models.py`, tested against the documents |
| G4 | **`decision` and `meta.rules_version` are missing from the response schema** | Add `DecisionSection` and `rules_version`; regenerate the workspace types |
| G5 | **`AnalysisRecord` has no decision** | Add `decision: Decision`. In-memory store, so nothing to migrate |
| G6 | **The inbox sorts and shows the AI's suggestion** | Switch both to `decision.priority.final` with `source="rules"`, as the inbox contract plans |
| G7 | **The contract had no stable row ID** | Resolved: optional `decision.next_action.rule_id` added to the contract |
| G8 | **Window boundaries and time comparison were unspecified** | Resolved: inclusive windows, instants (taxonomy, ADR 0020) |
| G9 | **The matched sentence is customer text placed in `reason`** | Rendered as text by the workspace; capped at 200 characters; never logged |

## 8. Changes after the owner's review (2026-12-09)

1. **Feedback and R6.** There was no gap in the table: `legal_threat` comes before `feedback`, so a genuine threat in feedback is escalated with the sentence as its reason (NA-32, NA-46). It's now stated explicitly, and covered by the invariant "R6 fired ⇒ `legal_threat` or the note", which can't fail for feedback.
2. **Unknown booking times.** A verified booking can't lack its times: the model requires both, with offsets. Times can still be inconsistent (end before start), so investigation now reports `booking_ends_before_start`. The window becomes `UNKNOWN`, never "outside", and a blocked customer gets the new row `blocked_booking_times_unknown` (`contact_car_park_operator`, an existing action).
3. **Time windows.**
   - **R1:** inclusive, `starts_at − 3 h ≤ received_at ≤ ends_at + 3 h`.
   - **R3:** inclusive, `received_at ≤ starts_at ≤ received_at + 48 h`.
   - **Comparison:** between instants across offsets.
   - **Tests:** TW-01 to TW-11.
4. **Spam priority.** Spam is always `low`: the AI suggestion counts as `low` and no rule fires (R4 gains "not spam"). Tested by PR-11 to PR-16.
5. **Structured inconsistencies** with four payment states. An unavailable payment is never consistent. Exactly two findings block R4. (Refined in round 3: charge consistency and the refund comparison are separate states.)
6. **R6 conditions.** A condition ends at a comma, at `then`, or at a later first-person subject that starts a pattern. A threat in the main clause counts; an action inside the condition, or in a question, doesn't. Modals aren't intents. New cases: R6-P10 to P13 and R6-N13 to N16.
7. **Explainability and cleanup:**
   - stable row IDs, proposed for the API as `next_action.rule_id`;
   - `r6_noted` tracked internally;
   - the old Q7 is closed: cancelled, pending and completed bookings are handled by `blocked_booking_not_usable`, and R7 stays as D1 defined it;
   - the invariants now match the 16-row table.

## 9. Implementation order (after approval)

Small, separately reviewable tasks:
1. G1: structured inconsistencies in investigation, including `booking_ends_before_start` (the existing tests are kept green). **Done (M3.8.1).**
2. `decision/` models, situation and the R6 matcher, with their tests. **Done (M3.8.2).**
3. Priority rules and the next-action table, with NA, PR, TW and invariant tests. **Done (M3.8.3):** standalone `decide()`, not wired into the analysis.
4. Wiring:
   - `record_analysis`, `AnalysisRecord`, the response schema and `meta.rules_version`;
   - `decision.next_action.rule_id`;
   - the endpoint and Example 3 tests;
   - the regenerated workspace types.
   **Done (M3.8.5):** `record_analysis` calls `decide()` after `investigate()`; the router maps only the contract's fields; a decision failure is a `500` that stores nothing.
5. Inbox: final priority (G6). **Done (M3.8.5)**, together with task 4.
6. Workspace: the decision panel (a separate frontend task, after this contract is live).
7. Evaluation: expected decisions and metrics.

## Review round 3 (2026-12-09): final clarifications, approved

1. **The spam guard covers every rule, R3 included.** It's checked before each rule's own condition, so it doesn't depend on spam's category. It's tested per rule (SG-01 to SG-09) and as an explicit invariant.
2. **R7 covers unknown booking times:** a blocking ticket, not a question, whose booking is verified and `confirmed` with an unknown window gets `high`. R1 still needs a provably active window. Tested by PR-22 to PR-25, NA-42 and NA-43, scenario 19, and an invariant.
3. **Charge consistency and the refund comparison are separate states.** An unavailable refund gives `NOT_EVALUATED`, never `CONSISTENT`. R4's scope is the charge records: it needs verified, consistent charges and a refund comparison that isn't inconsistent, and its evidence says when the comparison wasn't evaluated. Tested by PR-17 to PR-21.
4. **R6 covers the complete original phrase list:** new positive cases P14 to P21 cover legal steps, attorney, small claims, court, consumer protection, the bank dispute, and both spellings of "charge back". The intentionally unsupported uses are documented in the taxonomy.

Owner decisions: Q1 (`rule_id` in the API), Q2 (ADR 0020) and Q3 (R7 for unknown times) are approved.

## Open questions

None. Implementation starts with task 1 in section 9.
