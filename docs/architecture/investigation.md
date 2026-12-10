# Ticket investigation: architecture and contracts

Status: **ACCEPTED** (owner decisions D19–D22, 2026-12-07; [ADR 0014](../adr/0014-investigation-provenance-and-claim-checks.md)). The contract changes are folded into the [analyze contract](../api/tickets-analyze.md).

**Implemented so far:**
- the mock booking, payment and refund services (`bookings/fixtures.py` and `payments/fixtures.py`, data in `bookings/data/` and `payments/data/`);
- investigation orchestration (`investigation/investigate.py`), with its models in `investigation/models.py` and its rules in `investigation/rules.py`.

Investigation isn't part of the API response yet: the analysis endpoints still return only the interpretation. Until it is, investigation warnings use their own `InvestigationWarningCode`, whose values are all in the contract's warnings table; they move into the API's `WarningCode` when the response sections are added. It builds on decisions already taken, which this document doesn't reopen:

| Already decided | Where |
|---|---|
| The LLM reads the ticket text only. Application code does the lookups, and the LLM never calls a tool | [ADR 0004](../adr/0004-grounding-and-untrusted-input.md), [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md) |
| Mock business services run in-process, read synthetic JSON files, and can simulate failures | [ADR 0003](../adr/0003-standalone-api-with-adapters.md), [ADR 0005](../adr/0005-tech-stack.md) (D3) |
| Policies are documents, not an API; retrieval is lexical | [ADR 0005](../adr/0005-tech-stack.md) |
| Data is synthetic only | [Data and privacy](../product/data-and-privacy.md) |

Already proposed (in the [analyze contract](../api/tickets-analyze.md) and [grounding](grounding.md), approved with D1):
- the `verified_facts` and `policies` response sections;
- the four fact statuses;
- reference selection;
- the warning codes.

This document keeps all of them and adds only what the review brief found missing. Each addition is marked **NEW** and listed in [ADR 0014](../adr/0014-investigation-provenance-and-claim-checks.md) for review.

**Investigation** here means the part of an analysis that collects trusted information: verified facts from booking, payment and refund lookups, plus relevant policies. It produces no business decision. Final priority and the next action come later in Milestone 3, from the escalation rules and the decision table, decided with **D1** (2026-12-08).

## 1. Where investigation fits

```mermaid
flowchart LR
    req[Validated ticket<br/>request fields] --> interp[Interpretation<br/>LLM, ticket text only]
    interp --> inv
    req --> inv[Investigation<br/>application code]
    inv --> facts[Verified facts<br/>booking, payment, refund]
    inv --> checks[Claim checks<br/>NEW]
    inv --> pol[Policies]
    facts --> dec[Decision<br/>rules + table, D1 decided]
    interp --> dec
    facts & checks & pol & dec --> resp[Analysis response]
```

There is still **one analysis per ticket and one LLM call per analysis** (ADR 0007). Investigation runs after the interpretation, inside the same request. It doesn't get its own HTTP endpoint (see [§9, decision A](#a-investigation-inside-the-analysis-not-a-separate-endpoint)).

### What changes in the code (M3.2 onward)

Folders as in [ADR 0015](../adr/0015-flat-feature-folders.md).

| Folder | Before investigation | With investigation |
|---|---|---|
| `investigation/` | — | Fact and claim-check models (`models.py`); reference selection, claim checks and consistency checks (`rules.py`); `investigate()` (`investigate.py`) |
| `bookings/`, `payments/` | — | Records, lookup interfaces (`lookup.py`, `lookups.py`) and JSON-backed mocks (`fixtures.py`) |
| `policies/` | — | Policy models, ranking, and the policy library loaded from Markdown |
| `tickets/` | `analyze_ticket(text)`, then `record_analysis(text)`; interpretation, warnings and meta in the response | `record_analysis` takes the **whole submission** (it needs the request's booking reference, email and `received_at`) and calls `investigate(...)` after `analyze_ticket`. The response also has `verified_facts`, `claim_checks` and `policies`, built from the record |

Verified in the code: `record_analysis(text: TicketText, provider)` receives only the subject and body today. That's correct for Milestone 2, but it means the stateless endpoint and the stored-ticket endpoint must pass the submission through once investigation exists. It's an internal change; the request contracts don't change.

## 2. The investigation sequence

```mermaid
sequenceDiagram
    participant UC as record_analysis
    participant LLM as InterpretationProvider
    participant Inv as investigate()
    participant Ref as select_reference (domain)
    participant B as BookingLookup
    participant P as PaymentLookup
    participant R as RefundLookup
    participant C as claim / consistency checks (domain)
    participant L as PolicyLibrary

    UC->>LLM: interpret(ticket text only)
    LLM-->>UC: validated Interpretation
    UC->>Inv: InvestigationInput (submission + interpretation)
    Inv->>Ref: request reference, extracted reference, ticket text
    Ref-->>Inv: reference used (or none) + warnings
    alt valid reference
        Inv->>B: find(reference)
        B-->>Inv: BookingRecord | not found | unavailable
        opt booking verified
            Inv->>P: payment_for(booking_id)
            Inv->>R: refunds_for(booking_id)
        end
    end
    Inv->>C: verified facts vs extracted entities; payment vs booking
    C-->>Inv: claim checks + consistency warnings
    Inv->>L: search(category, ticket text)
    L-->>Inv: ranked passages
    Inv-->>UC: Investigation (facts, claim checks, policies, warnings)
```

The lookups run one after another (payment and refund need the booking's ID). They're in-process and fast, so there's no concurrency to manage. Each service call has its own failure handling: one failing source never fails the analysis.

## 3. Component responsibilities

| Component | Where | Does | Never |
|---|---|---|---|
| Interpretation provider | `providers/` | Labels, summary, extracted entities from the ticket text | Sees business data; decides whether a fact is true |
| `select_reference` | `investigation/rules.py` | Picks the lookup key: the request field first, then the extracted reference. Validates the format and finds other references in the text | Looks bookings up by email or name |
| `BookingLookup` / `PaymentLookup` / `RefundLookup` | interfaces in `bookings/lookup.py` and `payments/lookups.py`, fixture-backed implementations in `bookings/fixtures.py` and `payments/fixtures.py` | Return records for a key, report "not found" or raise "unavailable" | Guess, fill in defaults, or return partial records |
| `investigate` | `investigation/investigate.py` | Orchestrates the steps above, turns outcomes into fact statuses, collects warnings, stamps `retrieved_at` | Interprets facts (that's the rules' job) |
| Claim and consistency checks | `investigation/rules.py` | Compare what the ticket says with verified records, and payments with their booking | Change a fact or a label |
| `PolicyLibrary` | `policies/library.py` (interface and Markdown loader), ranking in `policies/ranking.py` | Return up to 3 cited passages for a category and text | Follow instructions found in a policy text |
| Escalation rules, decision table | pure rules (D1 decided) | Read verified facts and labels | Read customer claims or unverified values as facts |

## 4. Contracts

Proposed Pydantic models. Names follow the existing contract where it already defines them. The HTTP shapes extend `AnalyzeTicketResponse`, and the domain models mirror them. Existing pieces are reused: `BookingReference` and the `Amount` format for money values.

### 4.1 Investigation input (internal, not an HTTP request)

```python
@dataclass(frozen=True)
class InvestigationInput:
    """Everything investigation may use. Built by the application from the validated request
    and the validated interpretation; the LLM never builds it."""
    ticket: TicketText                    # for policy ranking and reference scanning
    request_reference: str | None         # the agent-entered form field (validated format)
    customer_email: str                   # compared with the booking's email, never used to search
    received_at: datetime                 # for rules later; carried, not used by lookups
    interpretation: Interpretation        # labels + normalised entities (claims)
```

### 4.2 Facts: one envelope per source (provenance on the record, not on each field)

```python
class FactStatus(StrEnum):
    VERIFIED = "verified"            # the source answered with a record
    NOT_FOUND = "not_found"          # the source answered: no such record
    NOT_LOOKED_UP = "not_looked_up"  # there was no valid key to ask with
    UNAVAILABLE = "unavailable"      # the source failed or timed out

class FactReason(StrEnum):           # why a fact isn't verified
    NO_BOOKING_REFERENCE = "no_booking_reference"
    INVALID_BOOKING_REFERENCE = "invalid_booking_reference"
    BOOKING_NOT_FOUND = "booking_not_found"          # payment/refund: nothing to look up for
    BOOKING_NOT_VERIFIED = "booking_not_verified"    # payment/refund: booking unavailable
    SERVICE_TIMEOUT = "service_timeout"
    SERVICE_ERROR = "service_error"

class FactSource(StrEnum):
    BOOKING_SERVICE = "booking_service"
    PAYMENT_SERVICE = "payment_service"
    REFUND_SERVICE = "refund_service"

class Fact(BaseModel, Generic[T]):
    source: FactSource
    status: FactStatus
    reason: FactReason | None = None      # exactly when not_looked_up or unavailable (contract)
    retrieved_at: datetime | None = None  # set whenever the source answered (verified, not_found)
    data: T | None = None                 # present if and only if verified
    # model_validator: data iff verified; retrieved_at iff verified or not_found;
    # reason iff not_looked_up or unavailable (not_found needs none: the source answered)
```

```python
class CarPark(BaseModel):
    id: str
    name: str
    operator: str                          # the parking provider

class BookingData(BaseModel):
    reference: BookingReference
    booking_id: str
    booking_status: Literal["pending", "confirmed", "cancelled", "completed"]
    airport: str
    car_park: CarPark
    starts_at: datetime                    # arrival at the car park
    ends_at: datetime                      # collection
    shuttle_included: bool
    vehicle_registration: str              # the agent needs it for "car not returned"
    customer_email_matches: bool           # the booking's email itself is never returned

class Charge(BaseModel):
    transaction_reference: str
    amount: Money                          # {"value": "64.50", "currency": "EUR"}
    status: Literal["succeeded", "failed", "pending"]
    method: Literal["card", "ideal", "paypal"]
    created_at: datetime

class PaymentData(BaseModel):
    payment_status: Literal["paid", "failed", "pending"]   # derived by the service from charges
    booking_price: Money
    successful_charges: int
    charges: list[Charge]

class Refund(BaseModel):
    refund_reference: str
    amount: Money
    status: Literal["requested", "approved", "paid", "rejected"]
    requested_at: datetime
    paid_at: datetime | None

class RefundData(BaseModel):
    refunds: list[Refund]                  # [] is a verified fact: no refunds exist

class VerifiedFactsSection(BaseModel):
    source: Literal["business_api"] = "business_api"
    booking_reference_used: BookingReferenceUsed | None   # {value, origin: request_field | extracted}
    booking: Fact[BookingData]
    payment: Fact[PaymentData]
    refund: Fact[RefundData]
    unknowns: list[Literal["booking", "payment", "refund"]]  # every fact not verified
```

**Why one envelope per source, not per field:** the brief suggested field, value, source, timestamp and status on every fact. Every field of a booking comes from the same lookup at the same moment, so repeating that envelope on each field adds five levels of nesting and nothing a reader can use. Provenance sits on the record (`source`, `status`, `retrieved_at`), and the type keeps verified values in exactly one place: `verified_facts.*.data`.

### 4.3 Claims and claim checks (NEW)

The customer's claims are already in the response: they're the entities the AI extracted (`interpretation.entities`, always labelled AI-generated) and the agent-entered request fields. Nothing about them is re-labelled as fact. What's new is a deterministic comparison, so the agent can see where the ticket and the records agree or not:

```python
class ClaimField(StrEnum):
    BOOKING_REFERENCE = "booking_reference"
    AMOUNT = "amount"                  # extracted amounts vs booking price / charges / refunds
    DATE = "date"                      # extracted dates vs booking start and end
    CAR_PARK = "car_park"
    LICENCE_PLATE = "licence_plate"

class ClaimCheck(BaseModel):
    field: ClaimField
    claimed: str                       # as normalised; the raw text stays in interpretation
    claimed_from: Literal["request_field", "extracted"]
    verified: str | None               # the record's value it was compared with
    outcome: Literal["matches", "differs", "not_checkable"]
    reason: str                        # e.g. "no verified booking", "no amount on record matches"

class ClaimChecksSection(BaseModel):
    source: Literal["rules"] = "rules" # deterministic comparison, not AI, not a business record
    checks: list[ClaimCheck]
```

- **`not_checkable`** means there was nothing verified to compare with. It's never treated as `differs` and never as `matches`, which keeps the unknown from being converted into a negative.
- **No probability or similarity scores:** comparisons are exact after normalisation. Dates use the booking's date range, amounts compare `Decimal` values in the same currency, and car parks and plates compare normalised strings.
- **Decisions don't read claim checks.** They're context for the agent. Rules read verified facts only (grounding, unchanged).

### 4.4 Policies

```python
class PolicyPassage(BaseModel):
    document_id: str           # "refunds"
    title: str                 # "Refunds"
    passage_id: str            # "refunds#timelines": a stable citation
    text: str                  # the passage, verbatim
    score: float               # ranking score; only comparable within one response

class PoliciesSection(BaseModel):
    source: Literal["policy_retrieval"] = "policy_retrieval"
    status: Literal["retrieved", "none_relevant", "unavailable"]   # NEW
    passages: list[PolicyPassage]       # up to 3, best first; [] unless status is "retrieved"
```

`status` is new. Without it, an empty list could mean "nothing relevant" or "retrieval broke", and the agent should treat those differently.

### 4.5 Warnings

The existing codes stay. Four are **NEW**:

| Code | When | Existing? |
|---|---|---|
| `booking_reference_conflict` | The request field and the text name different references; the request field is used | Yes |
| `booking_customer_mismatch` | The booking's email differs from the ticket's sender | Yes |
| `business_service_unavailable` | A lookup failed; the message names the source | Yes |
| `low_retrieval_relevance` | No passage scored above the threshold | Yes |
| `multiple_booking_references` | The ticket text contains more than one valid reference; one was used, and the others are named | **NEW** |
| `claim_differs_from_records` | At least one claim check is `differs` | **NEW** |
| `business_data_inconsistent` | Records disagree with each other, for example a charge that doesn't match the booking price, or a refund on a booking that isn't cancelled. Built ([ADR 0020](../adr/0020-decision-engine-refinements.md)) from structured findings (`charge_amount_mismatch`, `refunds_exceed_charges`, `refund_paid_on_unfinished_booking`, `booking_ends_before_start`) that the decision rules read | **NEW** |
| `policy_retrieval_unavailable` | The policy library failed; `policies.status` is `unavailable` | **NEW** |

### 4.6 The complete response (sections added to `AnalyzeTicketResponse`)

```json
{
  "analysis_id": "…", "external_id": "T-10304", "advisory": true,
  "interpretation": { "source": "llm", "category": "payment", "subcategory": "double_charge",
    "entities": { "booking_reference": "PF-27741", "amounts": [{ "value": "89.00", "currency": "EUR" }], "dates": [], "…": null } },

  "verified_facts": {
    "source": "business_api",
    "booking_reference_used": { "value": "PF-27741", "origin": "request_field" },
    "booking": { "source": "booking_service", "status": "verified", "retrieved_at": "2026-12-07T09:30:01Z",
      "data": { "reference": "PF-27741", "booking_id": "bk_27741", "booking_status": "confirmed",
        "airport": "Amsterdam Schiphol", "car_park": { "id": "AMS-P3", "name": "ParkFly P3 Schiphol", "operator": "Polder Parking BV" },
        "starts_at": "2026-12-12T06:00:00Z", "ends_at": "2026-12-19T20:00:00Z", "shuttle_included": true,
        "vehicle_registration": "XK123B", "customer_email_matches": true } },
    "payment": { "source": "payment_service", "status": "verified", "retrieved_at": "2026-12-07T09:30:01Z",
      "data": { "payment_status": "paid", "booking_price": { "value": "89.00", "currency": "EUR" }, "successful_charges": 2,
        "charges": [
          { "transaction_reference": "tx_9f1", "amount": { "value": "89.00", "currency": "EUR" }, "status": "succeeded", "method": "card", "created_at": "2026-12-03T14:02:11Z" },
          { "transaction_reference": "tx_9f2", "amount": { "value": "89.00", "currency": "EUR" }, "status": "succeeded", "method": "card", "created_at": "2026-12-03T14:02:19Z" } ] } },
    "refund": { "source": "refund_service", "status": "verified", "retrieved_at": "2026-12-07T09:30:01Z", "data": { "refunds": [] } },
    "unknowns": []
  },

  "claim_checks": {
    "source": "rules",
    "checks": [
      { "field": "booking_reference", "claimed": "PF-27741", "claimed_from": "request_field", "verified": "PF-27741", "outcome": "matches", "reason": "Booking found." },
      { "field": "amount", "claimed": "89.00 EUR", "claimed_from": "extracted", "verified": "89.00 EUR", "outcome": "matches", "reason": "Equals the booking price and both charges." }
    ]
  },

  "policies": { "source": "policy_retrieval", "status": "retrieved",
    "passages": [ { "document_id": "payments", "title": "Payments", "passage_id": "payments#duplicate-charges",
      "text": "If a booking was charged more than once, finance refunds the extra charge within 5 working days.", "score": 7.1 } ] },

  "warnings": [],
  "meta": { "…": "as today", "policy_version": "a41c09e2b7d3" }
}
```

A partial result (payment service down, booking verified):

```json
"payment": { "source": "payment_service", "status": "unavailable", "reason": "service_timeout" },
"refund":  { "source": "refund_service", "status": "verified", "retrieved_at": "…", "data": { "refunds": [] } },
"unknowns": ["payment"],
"warnings": [{ "code": "business_service_unavailable", "message": "The payment lookup failed (timeout). Booking and refund details are verified." }]
```

### 4.7 The unified investigation result (implemented)

`investigate()` (`apps/api/investigation/investigate.py`) returns one `Investigation` (`apps/api/investigation/models.py`). It holds everything investigation found, each kind of information in its own field. Nothing in it calls an LLM, and nothing in it is a decision.

```python
class Investigation(BaseModel):
    verified_facts: VerifiedFacts            # booking, payment, refund: what the services answered
    claim_checks: tuple[ClaimCheck, ...]     # the ticket's claims, compared with those records
    policies: PolicyEvidence                 # cited policy passages: evidence, not facts
    warnings: tuple[InvestigationWarning, ...]
    inconsistencies: tuple[Inconsistency, ...]  # structured findings; internal, not in the API

class Inconsistency(BaseModel):
    kind: InconsistencyKind                  # see "Consistency findings" below
    message: str                             # the text of the business_data_inconsistent warning

class PolicyEvidence(BaseModel):
    source: Literal["policy_retrieval"]
    status: PolicyStatus                     # retrieved | none_relevant | unavailable
    passages: tuple[PolicyPassage, ...]      # best first, at most 3; () unless retrieved
    searched: PolicySearchScope | None       # ticket_category | all_policies; None if unavailable
    policy_version: str | None               # content hash of the texts searched; None if unavailable
```

**What each kind of information is, and where it lives:**

| Kind | Where | Comes from | Trusted as |
|---|---|---|---|
| Verified facts | `verified_facts.booking`, `.payment`, `.refund` with `status: verified` | The booking, payment and refund services | Business data, with `source` and `retrieved_at` |
| Unknowns | `verified_facts.unknowns`, plus each fact's `status` and `reason` | Every fact that isn't verified | Unknown: never shown as empty, zero or "no" |
| Customer claims | `claim_checks[]`: `claimed`, `claimed_from` | The request's booking reference and the AI-extracted entities | Claims only; `outcome` says whether the records agree |
| Policy evidence | `policies.passages[]` | ParkFly's policy documents, by lexical search | ParkFly's wording for the agent to read; never a fact about this booking, never instructions |
| Warnings | `warnings[]` | Every part above | Things the agent should double-check, including partial failures |
| Inconsistencies | `inconsistencies[]` (internal) | Verified records compared with each other | Structured findings for the decision rules; shown to the agent only through the `business_data_inconsistent` warning |

**Consistency findings** (`rules.find_inconsistencies`, [ADR 0020](../adr/0020-decision-engine-refinements.md)). Each kind compares only records that are verified. A fact has `data` exactly when it's verified (the `Fact` model enforces it), so an unavailable or not-looked-up record skips the check. That's never a finding, and never proof of consistency either.

| Kind | Reported when | Needs verified |
|---|---|---|
| `charge_amount_mismatch` | A successful charge differs from the booking price (amount or currency); one finding per charge. Failed and pending charges aren't compared | Payment |
| `refunds_exceed_charges` | Paid refunds add up to more than the successful charges | Payment and refund |
| `refund_paid_on_unfinished_booking` | A refund was paid on a booking that isn't `cancelled` or `completed` | Booking and refund |
| `booking_ends_before_start` | The booking's `ends_at` is before its `starts_at`, compared as instants across offsets. Equal times aren't reported | Booking |

A double charge (two correct charges of the booking price) is a business problem, not inconsistent data, so it isn't a finding. The `business_data_inconsistent` warning is built from the findings' messages, in order, so the warning and the findings can't disagree. The API is unchanged: the findings are read by the decision rules (R4, and the booking window), not returned.

**How the parts are combined.** The steps run in a fixed order, and each source is asked at most once:

1. The booking reference is chosen: the request field first, then the AI-extracted one (`rules.select_reference`).
2. The booking is looked up, if there's a valid reference.
3. Payment and refunds are looked up, only for a verified booking, because they're keyed by its booking ID.
4. Claims are checked against what was verified, and the records against each other (`rules.check_claims`, `rules.find_inconsistencies`). Inconsistencies are kept as structured findings, and their warning is built from them.
5. Policies are searched with the ticket text (subject and body):
   - first among the policies tagged with the AI's category;
   - if none of those match, among all policies.

   The AI's category only decides where to look first. A wrong category therefore falls back to all policies instead of hiding them. At most 3 passages are kept (D9).

Warnings follow the same order (booking and claim warnings, then the policy warning), so the same ticket always gives the same result.

**Provenance:**
- Every fact carries its `source` and, when the source answered, `retrieved_at`.
- Every claim check carries `claimed_from`: `request_field` or `extracted`.
- Every passage carries its `policy_id`, `policy_title`, `policy_version`, `section_id`, `passage_id` citation, verbatim `text`, `score` and the `matched_terms` that earned the score.
- `policies.policy_version` records which policy texts were searched, and `searched` says whether the passage came from the ticket's category or the fallback.

**Partial failures.** No single failure discards the rest:

| Situation | Result |
|---|---|
| No booking reference | Booking `not_looked_up` (`no_booking_reference`); payment and refund `not_looked_up`; policies are still searched |
| Booking doesn't exist | Booking `not_found`; payment and refund `not_looked_up` (`booking_not_found`); `claim_differs_from_records` |
| No payment record | Payment `not_found`, which means the service answered, not "unpaid"; listed in `unknowns` |
| A business service is down | That fact is `unavailable` with `service_timeout` or `service_error`; `business_service_unavailable`; the other facts and the policies are kept |
| No policy matches the ticket's words | `policies.status: none_relevant`, `searched: all_policies`; `low_retrieval_relevance` |
| The policy library fails (`PolicyRetrievalUnavailable`) | `policies.status: unavailable`; `policy_retrieval_unavailable`; all facts and claim checks are kept |

**Relevance threshold.** A passage counts as relevant when its score is above `POLICY_MIN_SCORE`. D9 makes this a setting tuned by evaluation; it isn't one of the initial values approved with D1. Until then it's `0.0`, so any passage sharing a word with the ticket counts. The limits of word matching are described in [Policy retrieval](policy-retrieval.md#limitations).

**In the API.** Both analysis endpoints return the investigation in the same response as the interpretation (D19). `tickets/use_cases.record_analysis` runs it after the AI call, with the backend's own validated interpretation; the request can't carry an interpretation or facts, because unknown fields are rejected. A stored ticket keeps the investigation in its `AnalysisRecord` and returns it unchanged until it's analysed again. The mapping to the [contract](../api/tickets-analyze.md):
- `verified_facts` and `claim_checks.checks` are these models as they are;
- `policies.passages[]` carry `document_id` (`policy_id`), `title` (`policy_title`), `passage_id`, `text` and `score`. The passage's own `policy_version`, `section_title` and `matched_terms`, and the evidence's `searched` scope, aren't exposed yet;
- `meta.policy_version` comes from `policies.policy_version`;
- warnings use the analysis's single `WarningCode` list, the interpretation's first, then the investigation's.

## 5. Failures and edge cases

The rule throughout: **an analysis fails only when the interpretation fails** (502 or 503, as today). Every investigation problem becomes a fact status, a policy status or a warning, and the rest of the result is still returned.

| Situation | Booking | Payment, refund | Claim checks | Warning | HTTP |
|---|---|---|---|---|---|
| No reference in the request or the text | `not_looked_up` (`no_booking_reference`) | `not_looked_up` (`booking_not_verified`) | Reference: none to check | none | 200 |
| Reference present but malformed (for example `PF-4821`) | `not_looked_up` (`invalid_booking_reference`) | `not_looked_up` | none | `invalid_entity_dropped` (exists) | 200 |
| Reference valid, booking doesn't exist | `not_found` (with `retrieved_at`) | `not_looked_up` (`booking_not_found`) | `booking_reference`: `differs`, "no booking with this reference" | `claim_differs_from_records` | 200 |
| Request field and text name different references | Looked up with the **request field** | follows the booking | Both references listed | `booking_reference_conflict` (exists) | 200 |
| Text names several valid references | Looked up with the **extracted** one (request field if present) | follows the booking | Each named | `multiple_booking_references` | 200 |
| Booking verified, payment service down | `verified` | Payment `unavailable` (`service_timeout`); refund as answered | Amounts: `not_checkable` | `business_service_unavailable` | 200 |
| Booking service down | `unavailable` | `not_looked_up` (`booking_not_verified`) | All `not_checkable` | `business_service_unavailable` | 200 |
| Payment disagrees with the booking (charge ≠ price, or a refund on a confirmed booking) | `verified` | `verified`, values as recorded | as computed | `business_data_inconsistent` | 200 |
| Ticket says €40, records say €35 | `verified` | `verified` | `amount`: `differs` | `claim_differs_from_records` | 200 |
| Booking email ≠ sender | `verified`, `customer_email_matches: false` | `verified` | as computed | `booking_customer_mismatch` (exists) | 200 |
| No policy passage relevant | | | | `low_retrieval_relevance` (exists); `policies.status: none_relevant` | 200 |
| Several relevant documents | | | | none: up to 3 passages from any documents, best first, each cited | 200 |
| Policy library fails | | | | `policy_retrieval_unavailable`; `policies.status: unavailable` | 200 |
| LLM fails (no interpretation) | not run | not run | not run | | 502 or 503 (unchanged) |

Further rules:
- **Multiple possible bookings by email or name can't happen**, by design: SupportPilot never searches bookings by customer email or name. A ticket's sender is untrusted, and searching by it would let anyone list another person's bookings. Lookups are by reference only. The only "multiple bookings" case is several references in one ticket (above).
- **A record found but inconsistent is still shown as recorded.** Investigation reports the disagreement; it doesn't pick a winner. D1 decided how rules treat it: R1 and R3 still use the booking, while R4 (duplicate charge) needs consistent payment data ([taxonomy](../product/ticket-taxonomy.md#escalation-rules)).
- **Never a negative from an unknown:** `refund.data.refunds: []` (verified) means "no refunds exist", while `refund.status: unavailable` means "we don't know". The type keeps them apart, and `unknowns` lists the second.

## 6. Synthetic data and mock services

**Recommendation: small, hand-written scenario fixtures first**, now in `apps/api/bookings/data/` and `apps/api/payments/data/` ([ADR 0016](../adr/0016-data-lives-with-its-owner.md)):

```
bookings/data/
├── bookings.json      # ~25 bookings: each with id, reference, status, car park, times, plate, email
├── car-parks.json     # id, name, airport, operator, shuttle
└── simulations.json   # reference -> "timeout" | "error", per service, for demos and examples
payments/data/
├── payments.json      # charges per booking_id
└── refunds.json       # refunds per booking_id
```

- **Scenarios, not volume:**
  - every booking reference in the inbox seed tickets gets a booking that tells its story (PF-48213 active and confirmed, PF-27741 charged twice, PF-19374 partly refunded, PF-58210 starting tomorrow, PF-51230 with a booking email that differs from the sender, and so on);
  - a few references are deliberately missing, to exercise `not_found`.
- **Determinism:** the same reference always gives the same answer. Timestamps (`retrieved_at`) come from an injected clock, so tests compare exact payloads.
- **Failures:**
  - `simulations.json` lets a demo show the "service down" states for chosen references, for example reproducing the analyze contract's Example 3;
  - tests don't use it: they use fakes that raise.
- **Validation at startup:** the files are loaded and checked with Pydantic, like the seed tickets. Broken fixtures stop the app instead of failing one lookup later.
- **Interfaces** (`bookings/lookup.py`, `payments/lookups.py`):
  - `BookingLookup.find(reference) -> BookingRecord | None`: by booking reference only. A malformed reference raises `InvalidLookupKey`, distinct from "not found".
  - `PaymentLookup.payment_for(booking_id) -> PaymentRecord | None`: the booking's whole payment record with all its charges. `None` (no payment record at all) becomes `not_found`.
  - `RefundLookup.refunds_for(booking_id) -> tuple[RefundRecord, ...]`.
  - Each raises `BusinessServiceUnavailable(service, kind)` for a timeout or error.
- **Records and contract data:** records are frozen Pydantic models in `bookings/models.py` and `payments/models.py`, so they're validated when the fixtures load and are immutable. They're separate from the contract's `BookingData`, `PaymentData` and `RefundData`, which pure functions build from them, keeping the booking's email inside the backend.
- **Path to real integrations:** a real implementation is another class behind the same port, for example an HTTP client with its own timeout and retry. The application and the contract don't change. Only `main.py` chooses a different implementation (ADR 0003).
- **Evaluation volume** (the roughly 300 bookings in the [evaluation plan](../evaluation.md)) needs a generator script in `scripts/`, but only when the development set is extended with business scenarios. The roadmap says "generated by a script"; I recommend hand-written fixtures first (see D21).

### Policy library

Implemented; see [Policy retrieval](policy-retrieval.md) for storage, ranking, limitations and how it evolves. In short:
- 9 Markdown documents in `apps/api/policies/data/`, each with an `id`, `title`, `categories`, `version` and `effective_date` header (read by hand, no YAML), split into sections by `##` heading;
- passages cited as `document-id#heading-slug`;
- BM25 written in-house over normalised word terms, optionally narrowed to the ticket's categories;
- a content hash of the files, which becomes `meta.policy_version`.

The category-first search with its fallback to all documents, the relevance threshold (D9) and the `low_retrieval_relevance` warning are applied by the investigation step that calls the library, when policies join the analysis.

## 7. Frontend implications (not built in M3.1)

Built in the workspace (FE-4): `apps/web/app/components/investigation/`, laid out by `ticket/TicketWorkspace.vue`. One change from the table below: warnings are listed once, above the workspace, not inside the AI analysis, because they cover the investigation too.

The workspace's sign plates already assign a colour to each information source ([workspace design](../../apps/web/README.md#design)). Investigation fills the sections that are placeholders today:

| Section | Plate | Shows |
|---|---|---|
| Customer & booking → **Verified booking** | Green (`business_api`) | Booking fields, a `retrieved_at` line, and the booking reference with where it came from (request field or the customer's text) |
| **Verified payment and refunds** | Green | Charges and refunds as a short list; the successful-charge count stays visible |
| **Unknowns** | Grey, inside each verified section | "Not looked up: no booking reference", "Payment service unavailable", always with the reason; never blank, never zero |
| **Claim checks** | Small inline markers next to the fact they concern | "Customer says 40.00 EUR · records show 35.00 EUR" as two separate labelled values, not a merged one |
| **Policies** | Blue (`policy_retrieval`) | Up to 3 passages with title and citation. "No relevant policy found" and "Policy library unavailable" are distinct empty states |
| **Warnings** | Orange alert at the top of the AI analysis, as today | Every code has a workspace message, with a test that fails on a missing one |

- **Display mappings:** enum labels for fact statuses, reasons, claim outcomes and the new warning codes live in `utils/labels.ts`, each covered by a test that fails when the backend adds a value without a label (the existing rule).
- **No business rules in the frontend:** the workspace never derives "verified" from anything but `status`, and never compares claims itself.

## 8. Testing strategy

| Level | What | How |
|---|---|---|
| Domain (pure) | Reference selection, claim checks, consistency checks, passage parsing and ranking, `Fact` invariants (`data` only when verified) | Unit tests, no fakes needed |
| Integrations | Loading and validating fixtures and policies; `simulations.json` failure triggers | Unit tests over small temporary files |
| Application | `investigate()` with fake ports: every row of the table in §5, including one source failing while the others succeed | Fakes that return records, return nothing, or raise |
| API | Stateless and stored-ticket analysis return the new sections; contract examples as golden payloads (fixed clock); the OpenAPI schema includes the new enums | Integration tests with the replay provider and fixture services |
| Security | A policy passage containing instructions is returned as text; no lookup by email; booking email never in a response | Explicit tests |
| Workspace | Verified, unknown and unavailable states; claim markers; policy empty states; a label for every new enum value | Component tests (Vitest); end-to-end with Playwright later in Milestone 5 |
| Evaluation | Fact-status accuracy and claim-check accuracy on cases extended with expected facts | Extends the existing runner. Needs the dataset extension (roadmap) |

No test calls OpenAI. Interpretation comes from the replay provider or fakes.

## 9. Decisions and their reasoning

### A. Investigation inside the analysis, not a separate endpoint

- **Problem:** the agent needs facts and the AI's reading together, consistent with each other.
- **Why:** one analysis is one consistent picture, built from one interpretation, and the contract already plans it this way. Rules (D1) need both in the same place.
- **Alternatives:**
  - a separate `POST /tickets/{id}/investigation` that re-runs lookups without the LLM;
  - the frontend calling lookups itself, which is rejected because it moves trust decisions into the browser.
- **Trade-off:** refreshing facts, for example when a service comes back, needs a new analysis, which means a new paid LLM call.
- **How it evolves:** a re-investigation endpoint can be added later without changing this design (**D19**).

### B. Provenance on each record, not on each field

- **Problem:** every value must be traceable to its source.
- **Why:** all fields of one record share one source and one moment, and the type already confines verified values to `verified_facts.*.data`.
- **Alternatives:** a per-field envelope (`{value, source, retrieved_at, status}`).
- **Trade-off:** a record mixing sources in a real integration would need splitting into two facts.
- **How it evolves:** a real service maps onto the same envelope. Field-level provenance can come later for merged sources only.

### C. Claim checks as their own deterministic section

- **Problem:** "the customer says X, the records say Y" was only implicit, in the summary text.
- **Why:** comparing is mechanical, so code should do it. Putting both values side by side, without merging them, gives the agent the conflict explicitly.
- **Alternatives:**
  - leave claims in the summary only (today);
  - ask the LLM to compare, which is rejected because the LLM never sees business data (ADR 0004).
- **Trade-off:** only five fields are comparable, and free-text claims ("I paid twice") still live in the summary only.
- **How it evolves:** add fields as the records grow.

### D. Payment and refund lookups depend on a verified booking

- **Problem:** what payment status to show when the booking isn't verified.
- **Why:** payments are found by booking ID. Without a verified booking there's no key, so the honest status is `not_looked_up`, with the reason why.
- **Alternatives:** look payments up by reference directly, as the current contract's Example 3 implies with `payment: unavailable`.
- **Trade-off:** it changes Example 3 of the analyze contract (**D20**).
- **How it evolves:** a real payment API keyed by reference could be queried independently. The statuses stay the same.

### E. Hand-written scenario fixtures before a generator

- **Problem:** deterministic, explainable data for demos and tests.
- **Why:** every fixture tells one story that a reviewer can read, and it matches the inbox seed tickets.
- **Alternatives:** a seeded generator script, as the roadmap says.
- **Trade-off:** low volume. The generator is still needed for the evaluation set (**D21**).
- **How it evolves:** the generator writes the same files and formats.

### F. Lexical ranking, written in-house

- **Problem:** find the right passages without new infrastructure.
- **Why:** there are about 40 passages, the words are domain-specific, and the matched passage is easy to explain.
- **Alternatives:** the `rank-bm25` package, which is ruled out by "no new dependencies"; embeddings or a vector database, which are ruled out until lexical retrieval is shown to fail.
- **Trade-off:** synonyms are missed.
- **How it evolves:** the `PolicyLibrary` port can be backed by embeddings later, once evaluation shows a need.

## 10. Conflicts with the existing design

All resolved by the owner's decisions D20–D22; the analyze contract and its Example 3 are updated. The decision section still waits for D1.

| Conflict | Resolution |
|---|---|
| Example 3 of the analyze contract shows payment and refund as `unavailable` with `booking_service_timeout` when the booking service is down | With dependent lookups (decision D), they are `not_looked_up` (`booking_not_verified`). Update the example after review (D20) |
| The roadmap says fixtures are "generated by a script" | Hand-written scenario fixtures first, a generator for evaluation volume (D21) |
| The contract's fact objects have no `source` field per record | Add `source` per record (`booking_service`, …); the section-level `source: business_api` stays |
| The contract's `policies` has no status | Add `status` (`retrieved`, `none_relevant`, `unavailable`) |
| The decision section (rules, next action) is part of Milestone 3 | It stays in Milestone 3. The investigation sections shipped first; D1 was decided on 2026-12-08 |

## 11. Recommended implementation order (M3.2 onward)

Built so far:
- domain contracts and pure logic;
- synthetic business data and mock services;
- investigation orchestration;
- the policy library ([Policy retrieval](policy-retrieval.md));
- the unified investigation result ([§4.7](#47-the-unified-investigation-result-implemented));
- investigation in both analysis endpoints, with stored tickets keeping it (D19).

Next:
1. ~~**Investigation in the API.**~~ Done. The investigation and policies on both analysis endpoints, with `record_analysis` taking the submission. Also: the new response sections, the warning-code merge, the category-first policy search with its threshold and fallback, `meta.policy_version`, regenerated types, and the contract examples as golden tests.
2. ~~**Workspace.**~~ Done (FE-4): verified booking and payment panels, unknowns, claim checks, the policies panel, warnings, display mappings and component tests.
3. **Decision layer (D1 decided 2026-12-08; next).** Rules R1 to R7, the next-action table, the `decision` section and `meta.rules_version`.
4. **Evaluation extension.** Business scenarios in the development set; fact-status, claim-check, rules-fired and next-action accuracy; policy recall at 3.

Steps 1 and 2 are done; step 3 can start now that D1 is decided.
