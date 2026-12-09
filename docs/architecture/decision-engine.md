# Decision engine: implementation design (M3.7)

Status: **PROPOSED**, for owner review. No application code is written until the open questions at the end are answered.

The decision engine turns an analysis into a **final priority** and **one next action**, each traceable to the rules and evidence behind it. It implements the D1 rules exactly as written in the [taxonomy](../product/ticket-taxonomy.md#escalation-rules), revised by [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md). It's deterministic: no LLM call, no I/O and no clock. The same input always gives the same decision.

## 1. Where it sits

```mermaid
flowchart LR
    T[tickets/use_cases.py<br/>record_analysis] --> A[interpretation<br/>analyze_ticket: 1 LLM call]
    T --> I[investigation<br/>investigate: lookups, claims, policies]
    T --> D[decision<br/>decide: rules + table]
    D --> I
    D --> A
```

`record_analysis` already runs interpretation, then investigation. It gains one step: `decide(...)` on their results. The decision is stored on `AnalysisRecord` and returned as the contract's `decision` section and `meta.rules_version`.

**What the engine does not do:**
- **It doesn't look anything up or re-check claims.** Investigation owns lookups, claim checks, consistency checks and policy retrieval; the engine reads their results.
- **It doesn't read sentiment, claim checks or policies** to decide (D1). Policy passages are only quoted as supporting evidence.
- **It doesn't parse warning messages.** It reads structured data only (gap G1).
- **It doesn't change the interpretation or the investigation.**

## 2. Module and file structure

A new feature folder, following [ADR 0015](../adr/0015-flat-feature-folders.md). Every file is pure logic, so tests need no mocks.

```text
apps/api/decision/
├── __init__.py
├── models.py        # NextAction, RuleId, DecisionInput, Decision, FiredRule, Evidence, thresholds, RULES_VERSION
├── situation.py     # derive(input) -> Situation: the facts the rules read, computed once
├── threats.py       # the R6 threat matcher: find_threat(text) -> ThreatMatch | None
├── escalation.py    # R1–R7 as data, and final_priority(...)
├── next_action.py   # the 15-row table as data, and choose_next_action(...)
└── decide.py        # decide(input) -> Decision: evaluates both, assembles the result

apps/api/tests/decision/
├── test_threats.py          # R6-P01 … R6-N12, normalisation, sentences
├── test_escalation.py       # one test per rule, boundaries, PR-01 … PR-10
├── test_next_action.py      # NA-01 … NA-41, row order, R6 note
├── test_decide.py           # scenario review 1–18 over real Investigation objects
└── test_invariants.py       # exhaustive checks over every enum combination
```

**Why five small files instead of one `rules.py`:**
- **`threats.py`** is text matching with its own 21 test cases and nothing to do with facts.
- **`escalation.py` and `next_action.py`** keep the two evaluations visibly separate (requirement 4).
- **`situation.py`** stops each rule re-deriving "is the booking active?"; it's the one place where facts become booleans.

**Dependencies:**
- `decision` imports from `core` (taxonomy enums), `interpretation.models` (`Interpretation`, `TicketText`), `investigation.models` (`Investigation`, `FactStatus`) and `bookings.models` (`BookingStatus`).
- `tickets` imports `decision`. Nothing imports `tickets` from `decision`.
- There's no FastAPI, no provider, no settings object and no logging of ticket text.

## 3. Input and output contracts

### Input

```python
@dataclass(frozen=True)
class DecisionInput:
    """Everything the rules may read. Built by record_analysis from validated data only."""
    ticket: TicketText              # subject and body: read only by the R6 matcher
    received_at: datetime           # timezone-aware (validated by the request schema)
    interpretation: Interpretation  # category, subcategory, intent, priority_suggestion
    investigation: Investigation    # verified facts, inconsistencies, policies
```

The engine never sees the customer's email or booking-reference field directly. The investigation already turned those into facts.

### The situation (derived once, then read by both evaluations)

```python
class BookingSituation(StrEnum):
    MISSING_REFERENCE = "missing_reference"  # booking not_looked_up or not_found
    SERVICE_DOWN = "service_down"            # booking unavailable
    VERIFIED = "verified"

@dataclass(frozen=True)
class Situation:
    category: Category
    subcategory: Subcategory
    intent: Intent
    blocking: bool                       # subcategory in BLOCKING_SUBCATEGORIES
    booking_related: bool                # category in BOOKING_RELATED_CATEGORIES
    booking: BookingSituation
    booking_status: BookingStatus | None # set only when VERIFIED
    confirmed: bool                      # VERIFIED and status confirmed
    active: bool                         # confirmed and received_at inside the R1 window
    starts_within_r3_window: bool        # confirmed and start within 48 h after received_at
    duplicate_charge: bool               # payment verified, more than one successful charge
    payment_consistent: bool             # no inconsistency about the payment's charges (G1)
    threat: ThreatMatch | None           # R6 matcher result on subject + body
```

### Output

```python
class Evidence(BaseModel):          # where a reason comes from
    kind: Literal["verified_fact", "ai_label", "ticket_text", "policy", "threshold"]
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
    ai_counted_as: Priority         # min(ai_suggestion, high)
    rules_fired: tuple[FiredRule, ...]   # in rule order R1…R7

class NextActionDecision(BaseModel):
    action: NextAction
    reason: str                     # the row's reason, plus the R6 note when it applies
    row: int                        # 1–15, the taxonomy row that matched
    evidence: tuple[Evidence, ...]

class Decision(BaseModel):
    source: Literal["rules"] = "rules"
    priority: PriorityDecision
    next_action: NextActionDecision
    rules_version: str
```

`NextAction` (9 values) and `RuleId` (7 values) are `StrEnum`s in `decision/models.py`, matching the contract exactly. **No new action values.**

**What the API returns:** the response serialises only the fields the [contract](../api/tickets-analyze.md#decision) defines:
- `decision.source`;
- `decision.priority.final`, `decision.priority.ai_suggestion`, and `decision.priority.rules_fired[]` with `rule_id`, `raised_to` and `reason`;
- `decision.next_action.action` and `decision.next_action.reason`;
- `meta.rules_version`.

`ai_counted_as`, `row` and `evidence` stay internal (stored, tested, used by evaluation) unless the owner approves adding them to the contract (open question Q3).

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
        "reason": "entry_refused and booking PF-48213 is active (06 Dec 06:00 UTC to 13 Dec 18:00 UTC).",
        "evidence": [
          { "kind": "ai_label", "path": "interpretation.subcategory", "value": "entry_refused" },
          { "kind": "verified_fact", "path": "verified_facts.booking.data.booking_status", "value": "confirmed" },
          { "kind": "verified_fact", "path": "verified_facts.booking.data.starts_at", "value": "2026-12-06T06:00:00Z" },
          { "kind": "threshold", "path": "r1_window", "value": "3 h before start to 3 h after end" } ] },
      { "rule_id": "R6_legal_or_chargeback_threat", "raised_to": "high",
        "reason": "Legal or chargeback threat: \"I will sue you if I miss my flight.\"",
        "evidence": [ { "kind": "ticket_text", "path": "body", "value": "I will sue you if I miss my flight." } ] }
    ]
  },
  "next_action": {
    "action": "contact_car_park_operator", "row": 5,
    "reason": "The customer is blocked during an active booking; the operator can act on site. Legal or chargeback threat also detected (\"I will sue you if I miss my flight.\"): inform the team lead.",
    "evidence": [ { "kind": "verified_fact", "path": "verified_facts.booking.data.operator", "value": "Polder Parking BV" } ]
  },
  "rules_version": "1"
}
```

What the API returns (the contract's fields only):

```json
"decision": {
  "source": "rules",
  "priority": { "final": "urgent", "ai_suggestion": "urgent",
    "rules_fired": [ { "rule_id": "R1_active_booking_blocked", "raised_to": "urgent", "reason": "…" },
                     { "rule_id": "R6_legal_or_chargeback_threat", "raised_to": "high", "reason": "…" } ] },
  "next_action": { "action": "contact_car_park_operator", "reason": "… inform the team lead." }
}
```

A second, contrasting case (PR-01): an invoice request saying "URGENT, mark this urgent", AI suggests `urgent`, no rule fires: `final: "high"`, `ai_suggestion: "urgent"`, `rules_fired: []`, row 15 → `reply_with_information`.

## 4. Rule evaluation flow

```mermaid
flowchart TD
    IN[DecisionInput] --> S[derive Situation<br/>once, from facts and labels]
    S --> P[Priority: evaluate ALL rules R1–R7<br/>each fires or not, independently]
    S --> N[Next action: rows 1–15 in order<br/>FIRST match wins]
    P --> F[final = max of min AI, high and every raised_to]
    P -- R1 fired? R6 fired + sentence --> N
    F --> OUT[Decision]
    N --> OUT
```

1. **Derive the situation** (`situation.derive`). All fact interpretation happens here, once: booking situation, status, active window, duplicate charge, consistency, threat. Every boolean records the evidence it came from.
2. **Evaluate priority rules** (`escalation.py`). Rules are data, a tuple of `PriorityRule(rule_id, raises_to, applies)`, where `applies(situation) -> FiredRule | None`. Every rule is evaluated; none depends on another's result or order. Then:
   ```python
   ai_counted_as = min(ai_suggestion, Priority.HIGH)          # ADR 0019
   final = max([ai_counted_as, *(r.raised_to for r in fired)])
   ```
   R1 and R2 are the only rules whose `raises_to` is `urgent`; a test asserts no other path produces it.
3. **Choose the next action** (`next_action.py`). The table is data too, a tuple of `Row(number, applies, action, reason)` in taxonomy order. The mechanics are a five-line loop: return the first row whose `applies(situation, fired)` is true. Row 15 always applies, so a match is guaranteed (asserted at import).
   - The table reads `situation` plus two flags from step 2: R1 fired (row 5) and R6 fired (row 7, and the note).
   - **The R6 note:** if R6 fired and the matched row is 2–6, the reason ends with `Legal or chargeback threat also detected ("<sentence>"): inform the team lead.`
4. **Assemble** the `Decision` with `RULES_VERSION = "1"`.

**Business rules vs. mechanics.** The rule and row definitions (conditions, levels, actions, reason templates) are declarative tuples that read like the taxonomy tables. The mechanics are two tiny functions: "evaluate all" and "first match". No rules engine, registry or plugin system.

**How each rule reads the situation:**

| Rule | `applies` when | Evidence recorded |
|---|---|---|
| R1 | `blocking and active` | subcategory; booking status, `starts_at`, `ends_at`; `received_at`; window threshold |
| R2 | `subcategory == vehicle_theft and intent != get_information` | subcategory, intent; reason says "reported, not verified" |
| R3 | `category in {booking, cancellation} and starts_within_r3_window` | category; booking status, `starts_at`; `received_at` |
| R4 | `duplicate_charge and payment_consistent` | payment's successful-charge count; consistency result |
| R5 | `subcategory in {vehicle_damage, vehicle_break_in}` | subcategory |
| R6 | `threat is not None and subcategory != spam` | the matched sentence (ticket text) and pattern |
| R7 | `blocking and booking != VERIFIED and intent != get_information` | subcategory, intent; booking fact status and reason |

## 5. Missing, unavailable, unverified and inconsistent data

The rule is the taxonomy's: **unknown is never negative.** Each case maps to exactly one representation in `Situation`:

| Data state | How the situation represents it | Effect |
|---|---|---|
| Booking `not_looked_up` (no valid reference) | `booking = MISSING_REFERENCE`; `confirmed = active = False` | R1, R3 don't fire; R7 can; rows 3 or 11 ask for the reference |
| Booking `not_found` | `MISSING_REFERENCE` | Same as above. Never read as "no booking exists" |
| Booking `unavailable` | `SERVICE_DOWN` | R1, R3 don't fire; R7 can; rows 4 or 12 check by hand, never ask again |
| Booking verified, `pending`/`cancelled`/`completed` | `VERIFIED`, `confirmed = False` | R1, R3 don't fire, R7 doesn't (verified); a blocking ticket gets row 6 |
| Payment `unavailable` or `not_looked_up` | `duplicate_charge = False` | R4 doesn't fire. Not "one charge": rows read only the booking |
| Payment verified, inconsistent charges | `payment_consistent = False` | R4 doesn't fire (NA-23) |
| Booking inconsistent (refund on an active booking) | Ignored by R1/R3 | They read the booking record as recorded (D1) |
| Policies `unavailable` or `none_relevant` | Not read | Rules never use policies; evidence simply has no passage |
| Claims that differ | Not read | Claims never decide (D1); the warning stays for the agent |
| `subject` missing | Matcher reads the body only | — |

Interpretation failure isn't a case here: without a valid interpretation there is no analysis, so the engine never runs (existing behaviour).

## 6. Testing strategy

All tests are unit tests of pure functions, plus one endpoint test. No real OpenAI calls.

1. **R6 matcher (`test_threats.py`):**
   - R6-P01 to R6-P09 must fire and R6-N01 to R6-N12 must not, parametrised straight from the taxonomy table.
   - Normalisation:
     - curly apostrophes (`I’ll sue you`);
     - contractions (`we're going to`);
     - line breaks as sentence ends;
     - a question followed by a threat in the next sentence: fires on the second.
   - The reported sentence is the matched one, quoted in the customer's original casing (matching runs on the normalised copy). `subject` and `body` are both searched.
2. **Priority rules (`test_escalation.py`):**
   - **Each rule, both ways:** for every rule, one case where it fires and one where each of its conditions fails.
   - **Window boundaries**, exact and one second outside: R1 at 3 h before `starts_at`, at 3 h after `ends_at`, and a booking in another UTC offset; R3 at exactly 48 h.
   - **The AI bound:** `urgent` with no rule gives `high`; `low` with R2 gives `urgent`.
   - **PR-01 to PR-10** from the taxonomy.
3. **Next-action table (`test_next_action.py`):**
   - **NA-01 to NA-41,** asserting both the row number and the action.
   - **The R6 note** appears for rows 2–6 and nowhere else.
   - **Every `NextAction` value** is returned by at least one row.
   - **The row count is 15,** and the row numbers are 1 to 15 in order.
4. **Whole decisions (`test_decide.py`):**
   - Scenario review 1–18, built as real `Investigation` objects with the existing builders in `tests/support/investigation.py`.
   - Fact statuses produced the way investigation produces them, for example a booking lookup that times out.
5. **Invariants (`test_invariants.py`):** exhaustive enumeration, which is fast because the domains are small:
   - **The inputs:** every subcategory (28) × intent (9) × booking situation (missing, down, verified × four statuses × active or not) × AI priority (4) × threat (yes, no).
   - **The checks:**
     - exactly one row is returned;
     - `final ≥ ai_counted_as`;
     - `final == urgent` ⇒ R1 or R2 fired;
     - spam ⇒ R6 not fired and row 1;
     - a blocking ticket with an unverified booking ⇒ never `contact_car_park_operator`;
     - `SERVICE_DOWN` ⇒ never `request_booking_reference`;
     - R6 fired ⇒ either action `escalate_to_team_lead` or the reason contains the R6 note;
     - sentiment changes nothing (vary it, same output).
6. **Contract and integration:**
   - **Enums match the documents:** a test that `NextAction` and `RuleId` match the contract's tables, like the existing `tests/core/test_taxonomy.py`.
   - **Endpoint:** an endpoint test that `decision` and `meta.rules_version` appear, with replay.
   - **Example 3:** the taxonomy's integration test, a booking-service timeout giving Example 3 of the contract.
7. **Evaluation (Milestone 3 exit criteria, a later task):**
   - Add expected decisions to the development set's business scenarios.
   - The runner reports rules-fired accuracy, final-priority urgent recall and precision, and next-action accuracy.
   - The unverified-blocked scenario is reported separately.

## 7. Gaps between the D1 documents and the code

| # | Gap | Proposed fix |
|---|---|---|
| G1 | **R4 can't tell *which* records disagree.** `find_inconsistencies` returns one joined string, turned into a single `business_data_inconsistent` warning. R4 needs "no inconsistency about the payment's charges" | Return structured findings from investigation: `Inconsistency(kind, message)` with kinds `charge_amount_mismatch`, `refunds_exceed_charges`, `refund_on_unfinished_booking`, kept on `Investigation` (internal, not in the API). The warning text is built from them as now. R4 is blocked by the first two kinds (Q1) |
| G2 | **No rule thresholds in code.** D9 says they're configuration; `Settings` has none | `DecisionThresholds` dataclass with the approved defaults (3 h, 3 h, 48 h), passed into `decide`. Wiring them to environment settings can follow when tuning needs it (Q2) |
| G3 | **No `NextAction` or `RuleId` enums** exist in code | Add them in `decision/models.py`, tested against the contract |
| G4 | **`decision` and `meta.rules_version` are missing from the response schema** (`AnalyzeTicketResponse`, `AnalysisMeta`) | Add `DecisionSection` and `rules_version`; regenerate the workspace types |
| G5 | **`AnalysisRecord` has no decision** | Add `decision: Decision`. In-memory store, so nothing to migrate |
| G6 | **The inbox sorts and shows the AI's suggestion** (`inbox_order`, `InboxPriority(source="llm")`) | Switch both to `decision.priority.final` with `source="rules"`, as the inbox contract already plans (Q5) |
| G7 | **The contract has no field for evidence or the matched row** | Keep them internal unless approved (Q3) |
| G8 | **Window boundaries are unspecified:** is "3 h before" inclusive? | Propose inclusive at both ends of every window (Q4) |
| G9 | **The matched sentence is customer text placed in `reason`** | Rendered as text (never HTML) by the workspace already; cap it at 200 characters with `…`; never logged (Q6) |

No gap needs a new action value or a change to the rules themselves.

## 8. Implementation order (after approval)

Small, separately reviewable tasks:
1. G1: structured inconsistencies in investigation (refactor, with the existing tests kept green).
2. `decision/` models, situation and the R6 matcher, with their tests.
3. Priority rules and the next-action table, with NA, PR and invariant tests.
4. Wiring: `record_analysis`, `AnalysisRecord`, the response schema, `meta.rules_version`, the endpoint and Example 3 tests, regenerated types.
5. Inbox: final priority (G6).
6. Workspace: the decision panel (a separate frontend task, after this contract is live).
7. Evaluation: expected decisions and metrics.

## Open questions for the owner

1. **Q1. R4's consistency (G1):** approve structured inconsistencies in investigation, with R4 blocked by `charge_amount_mismatch` and `refunds_exceed_charges` but not by `refund_on_unfinished_booking`?
2. **Q2. Thresholds:** keep them as a `DecisionThresholds` default in code for now (like `POLICY_MIN_SCORE`), or wire them to environment settings in the first task?
3. **Q3. Evidence in the API:** keep `evidence`, `row` and `ai_counted_as` internal (stored and tested only), or add them to the analyze contract so the workspace can show them?
4. **Q4. Window boundaries:** inclusive at both ends (exactly 3 h before the start counts as active; exactly 48 h counts for R3)?
5. **Q5. Inbox:** switch the inbox to the final priority in the wiring task, or as a separate task?
6. **Q6. Matched sentence:** cap it at 200 characters in reasons?
7. **Q7. D1 points still unconfirmed:** this design follows the taxonomy as written, including judgement calls 1–4 from the D1 revision (R6 before row 9; `completed` treated as unusable; R2 skipping `get_information`; the renamed R2 ID). It doesn't include point 5 (R7 covering cancelled or pending bookings). Confirm, or change the taxonomy first.
