# `POST /api/v1/tickets/analyze`

Status: PROPOSED contract, awaiting approval with the taxonomy (D1). Labels and the entity fields come from the [ticket taxonomy](../product/ticket-taxonomy.md) (see [entities](../product/ticket-taxonomy.md#entities-canonical-list)); the rules for which data is trusted are in [Grounding](../architecture/grounding.md).

Analyses one support ticket and returns an advisory analysis for a human agent. It doesn't send anything, change any booking, or store the ticket. Clients are the Nuxt agent workspace (through its server proxy, see [API contracts](README.md#frontend-integration)), the evaluation runner and developers using Swagger.

## Request

The request body is a **flat JSON object**: the ticket's fields at the top level, with no wrapper. The same structure is used everywhere: this contract, the Pydantic model, the workspace's submission form, the evaluation test cases, and (later) the inbox's create endpoint.

```http
POST /api/v1/tickets/analyze
Content-Type: application/json
```

```json
{
  "external_id": "T-10293",
  "channel": "email",
  "subject": "Shuttle not here!!",
  "body": "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for 40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!",
  "customer_email": "sam.devries@example.com",
  "received_at": "2026-12-06T07:42:00Z",
  "booking_reference": null
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| `external_id` | string or null | no | 1–64 chars, `[A-Za-z0-9_-]`. Echoed back for correlation |
| `channel` | enum | yes | `email`, `web_form`, `chat` |
| `subject` | string or null | no | ≤ 200 chars |
| `body` | string | yes | 1–5,000 chars after trimming. Longer bodies are rejected, not truncated, so nothing is silently lost |
| `customer_email` | string | yes | Valid email format. Compared with the booking's email, never trusted as identity |
| `received_at` | datetime | yes | ISO 8601 with a time zone offset; values without one are rejected. Used for time-based escalation rules |
| `booking_reference` | string or null | no | `PF-` followed by 5 digits. A structured form field; preferred over a reference extracted from the text |

**Pydantic model:** `AnalyzeTicketRequest`, with exactly these seven fields at the top level and unknown fields rejected (`extra="forbid"`), so typos surface as errors instead of being ignored. Enumerated fields are declared as enums so they appear in the OpenAPI schema and in the workspace's generated TypeScript types.

## Response: `200 OK`

The response has four sections with different trust levels. Every section states its `source`.

| Section | Source | Trust |
|---|---|---|
| `interpretation` | `llm` | AI-generated. Useful, but never treated as fact |
| `verified_facts` | `business_api` | Trusted. The only place booking, payment and refund information appears |
| `policies` | `policy_retrieval` | Trusted wording, selected by search. Relevance may be imperfect |
| `decision` | `rules` | Deterministic: final priority, rules fired, next action |

### Example 1: verified booking, urgent

```json
{
  "analysis_id": "6f1c2a9e-3b7d-4c51-9a8e-2d4f0b7c1e55",
  "external_id": "T-10293",
  "advisory": true,

  "interpretation": {
    "source": "llm",
    "summary": "Customer reports waiting 40 minutes for the shuttle at the P3 car park, with a flight at 10:15, and asks for help.",
    "category": "arrival_access",
    "subcategory": "shuttle_not_arrived",
    "intent": "report_problem",
    "sentiment": "negative",
    "priority_suggestion": {
      "level": "urgent",
      "reason": "Customer is at the car park waiting for the shuttle with a flight soon."
    },
    "entities": {
      "booking_reference": "PF-48213",
      "airport": "Amsterdam",
      "car_park": "P3",
      "flight_time": "10:15",
      "flight_number": null,
      "licence_plate": null,
      "dates": [],
      "amounts": []
    }
  },

  "verified_facts": {
    "source": "business_api",
    "booking_reference_used": { "value": "PF-48213", "origin": "extracted" },
    "booking": {
      "status": "verified",
      "retrieved_at": "2026-12-06T07:42:01Z",
      "data": {
        "reference": "PF-48213",
        "booking_status": "confirmed",
        "car_park": { "id": "AMS-P3", "name": "ParkFly P3 Schiphol", "operator": "Polder Parking BV" },
        "starts_at": "2026-12-06T07:00:00Z",
        "ends_at": "2026-12-13T21:00:00Z",
        "shuttle_included": true,
        "customer_email_matches": true
      }
    },
    "payment": {
      "status": "verified",
      "retrieved_at": "2026-12-06T07:42:01Z",
      "data": {
        "payment_status": "paid",
        "amount": { "value": "64.50", "currency": "EUR" },
        "successful_charges": 1
      }
    },
    "refund": {
      "status": "verified",
      "retrieved_at": "2026-12-06T07:42:01Z",
      "data": { "refunds": [] }
    },
    "unknowns": []
  },

  "policies": {
    "source": "policy_retrieval",
    "passages": [
      {
        "document_id": "shuttle-service",
        "title": "Shuttle service",
        "passage_id": "shuttle-service#delays",
        "text": "If the shuttle has not arrived within 20 minutes of the scheduled pick-up, agents contact the car park operator and offer to reimburse a taxi up to €30 on receipt.",
        "score": 7.42
      }
    ]
  },

  "decision": {
    "source": "rules",
    "priority": {
      "final": "urgent",
      "ai_suggestion": "urgent",
      "rules_fired": [
        {
          "rule_id": "R1_active_booking_blocked",
          "raised_to": "urgent",
          "reason": "shuttle_not_arrived and booking PF-48213 is active (started 2026-12-06T07:00:00Z)."
        }
      ]
    },
    "next_action": {
      "action": "contact_car_park_operator",
      "reason": "Shuttle issue on an active booking; the operator (Polder Parking BV) runs the shuttle."
    }
  },

  "warnings": [],

  "meta": {
    "model": "<configured model id>",
    "prompt_version": "analyze-v2",
    "taxonomy_version": "1",
    "rules_version": "1",
    "latency_ms": { "total": 2140, "llm": 2050 },
    "usage": { "input_tokens": 912, "output_tokens": 236 },
    "estimated_cost_usd": "0.0011"
  }
}
```

### Example 2: no booking reference, facts unknown

Request `body`: `"Where is my refund?? I cancelled two weeks ago and still nothing."`, no `booking_reference`.

```json
{
  "analysis_id": "b2e7…",
  "external_id": null,
  "advisory": true,
  "interpretation": {
    "source": "llm",
    "summary": "Customer says they cancelled a booking two weeks ago and asks where their refund is. No booking reference given.",
    "category": "refund",
    "subcategory": "refund_status",
    "intent": "get_status",
    "sentiment": "negative",
    "priority_suggestion": { "level": "normal", "reason": "Refund delay, not time-critical." },
    "entities": { "booking_reference": null, "airport": null, "car_park": null, "flight_time": null, "flight_number": null, "licence_plate": null, "dates": [], "amounts": [] }
  },
  "verified_facts": {
    "source": "business_api",
    "booking_reference_used": null,
    "booking": { "status": "not_looked_up", "reason": "no_booking_reference" },
    "payment": { "status": "not_looked_up", "reason": "no_booking_reference" },
    "refund":  { "status": "not_looked_up", "reason": "no_booking_reference" },
    "unknowns": ["booking", "payment", "refund"]
  },
  "policies": {
    "source": "policy_retrieval",
    "passages": [
      { "document_id": "refunds", "title": "Refunds", "passage_id": "refunds#timelines", "text": "Approved refunds are paid to the original payment method within 10 working days.", "score": 6.10 }
    ]
  },
  "decision": {
    "source": "rules",
    "priority": { "final": "normal", "ai_suggestion": "normal", "rules_fired": [] },
    "next_action": { "action": "request_booking_reference", "reason": "Refund status can't be checked without a verified booking." }
  },
  "warnings": [],
  "meta": { "...": "as above" }
}
```

The summary says "customer says they cancelled". It reports the customer's claim and doesn't assert that a cancellation happened. Only `verified_facts` can say that, and here it says `unknown`.

### Example 3: blocked customer while the booking service is unavailable

Request `body`: `"The gate won't open and nobody answers. Booking PF-48213."`; the booking service times out.

```json
{
  "analysis_id": "c91d…",
  "external_id": null,
  "advisory": true,
  "interpretation": {
    "source": "llm",
    "summary": "Customer reports the car park gate won't open and nobody answers the intercom; gives booking PF-48213.",
    "category": "arrival_access",
    "subcategory": "entry_refused",
    "intent": "report_problem",
    "sentiment": "negative",
    "priority_suggestion": { "level": "high", "reason": "Customer can't enter the car park." },
    "entities": { "booking_reference": "PF-48213", "airport": null, "car_park": null, "flight_time": null, "flight_number": null, "licence_plate": null, "dates": [], "amounts": [] }
  },
  "verified_facts": {
    "source": "business_api",
    "booking_reference_used": { "value": "PF-48213", "origin": "extracted" },
    "booking": { "status": "unavailable", "reason": "booking_service_timeout" },
    "payment": { "status": "unavailable", "reason": "booking_service_timeout" },
    "refund":  { "status": "unavailable", "reason": "booking_service_timeout" },
    "unknowns": ["booking", "payment", "refund"]
  },
  "policies": {
    "source": "policy_retrieval",
    "passages": [
      { "document_id": "arrival-and-access", "title": "Arrival and access", "passage_id": "arrival-and-access#gate-problems", "text": "If a customer can't enter the car park, agents confirm the booking and contact the operator.", "score": 6.84 }
    ]
  },
  "decision": {
    "source": "rules",
    "priority": {
      "final": "high",
      "ai_suggestion": "high",
      "rules_fired": [
        { "rule_id": "R7_unverified_booking_blocked", "raised_to": "high", "reason": "entry_refused and the booking couldn't be verified (booking service unavailable)." }
      ]
    },
    "next_action": { "action": "check_booking_manually", "reason": "The booking service is unavailable; the customer has already given a reference, so check the booking by hand before contacting the operator." }
  },
  "warnings": [ { "code": "business_service_unavailable", "message": "Booking, payment and refund lookups failed (timeout)." } ],
  "meta": { "...": "as above" }
}
```

### Fact status values

| `status` | Meaning | `data` present? |
|---|---|---|
| `verified` | The lookup succeeded | Yes |
| `not_found` | No record for this reference | No |
| `not_looked_up` | No valid reference to look up with (`reason` says why) | No |
| `unavailable` | The business service failed or timed out (`reason` says why) | No |

Anything other than `verified` is listed in `unknowns`.

### Warnings

Warnings never change labels or facts; they tell the agent what to double-check. Each warning is `{ "code": "...", "message": "..." }`.

| Code | When |
|---|---|
| `booking_customer_mismatch` | The booking's email differs from `customer_email`. The booking may belong to someone else, so details must not be disclosed without checking |
| `booking_reference_conflict` | The request field and the text contain different references. The request field is used |
| `invalid_entity_dropped` | The LLM extracted a value that failed validation (for example a malformed booking reference). It was set to `null` |
| `possible_prompt_injection` | The ticket contains text that looks like instructions to the AI. Informational; handling is described in [Security](../security.md) |
| `business_service_unavailable` | A lookup failed; the affected fact is `unavailable` |
| `low_retrieval_relevance` | No policy passage scored above the relevance threshold |

## Enumerations

All enumerated values are declared as enums in the backend, so they appear in the OpenAPI schema and in the workspace's generated TypeScript types ([frontend integration](README.md#frontend-integration)). Label values for category, subcategory, intent, sentiment and priority are defined in the [taxonomy](../product/ticket-taxonomy.md).

### `decision.next_action.action`

Every action the [decision table](../product/ticket-taxonomy.md#next-action-decision-table) can return, with the text the workspace shows. The display mapping lives in the workspace; the backend sends only the enum value and a `reason`. A value with no mapping is a bug, caught by a workspace test that iterates over the generated enum.

| Value | Workspace label | Workspace hint |
|---|---|---|
| `no_action_needed` | No action needed | Acknowledge or close |
| `escalate_to_team_lead` | Escalate to team lead | Legal or chargeback threat |
| `forward_to_claims` | Forward to claims | Damage, break-in or theft |
| `request_booking_reference` | Ask for booking reference | No reference, or the one given doesn't exist |
| `check_booking_manually` | Check booking manually | Booking service unavailable; don't ask the customer again |
| `contact_car_park_operator` | Contact car park operator | Operator runs the car park or shuttle |
| `forward_to_finance` | Forward to finance | Payment or refund problem |
| `request_more_details` | Ask for more details | The request is unclear |
| `reply_with_information` | Reply with information | Facts and policy are enough to answer |

### Other enums

| Field | Values |
|---|---|
| `channel` (request) | `email`, `web_form`, `chat` |
| `interpretation.priority_suggestion.level`, `decision.priority.final`, `rules_fired[].raised_to` | `urgent`, `high`, `normal`, `low` |
| `verified_facts.*.status` | `verified`, `not_found`, `not_looked_up`, `unavailable` |
| `verified_facts.booking_reference_used.origin` | `request_field`, `extracted` |
| `rules_fired[].rule_id` | `R1_active_booking_blocked` … `R7_unverified_booking_blocked` (taxonomy) |
| `warnings[].code` | As listed above |

## Errors

All errors use one body shape:

```json
{ "error": { "code": "llm_unavailable", "message": "The analysis model did not respond after 2 attempts.", "request_id": "6f1c2a9e-…" } }
```

Validation errors add a `fields` list with one entry per invalid field, using the request's flat field names, so the workspace can show each message next to its form field:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request has 2 invalid fields.",
    "request_id": "0a7c…",
    "fields": [
      { "field": "received_at", "message": "Must include a time zone offset." },
      { "field": "booking_reference", "message": "Must be PF- followed by 5 digits." }
    ]
  }
}
```

| Status | `code` | When |
|---|---|---|
| `422` | `validation_error` | The request breaks the rules above; `fields` lists each problem. FastAPI's default validation response is replaced by this shape |
| `422` | `no_replay_recording` | Replay mode only ([ADR 0008](../adr/0008-replay-llm-provider.md)): no recorded response exists for this ticket and prompt version |
| `503` | `llm_unavailable` | The LLM call failed or timed out after bounded retries |
| `502` | `llm_invalid_output` | The LLM output failed schema validation after one corrective retry |
| `500` | `internal_error` | Anything unexpected. No stack traces or internal details in the body |

**Read `error.code`, not just the status.** HTTP `422` carries two different errors: `validation_error` (the request is wrong; fix the input) and `no_replay_recording` (the request is valid, but replay mode has no recording for it). Clients must branch on `error.code`. Only `validation_error` includes a `fields` list.

### Bodies that aren't a JSON object

When the body can't be read as a JSON object, no single field is at fault. The response is still `422 validation_error`, with an **empty** `fields` list and a fixed message:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request body must be a JSON object matching the API contract.",
    "request_id": "…",
    "fields": []
  }
}
```

This applies to:

- valid JSON that isn't an object: an array, string, number, boolean or `null`;
- an empty or missing body;
- malformed JSON;
- a body not sent as `application/json`.

An empty object `{}` *is* an object, so it gets a normal field-level response listing each missing required field.

In replay mode, successful responses carry `meta.model = "replay:<original model>"`.

Business-service failures don't fail the request: they show up as `unavailable` facts plus a warning, because a partial, honest analysis is more useful than none.

## Delivery by milestone

The contract above is the MVP target. Sections are filled in as milestones land; until then they're **absent** from the response (not `null`), and the generated TypeScript types mark them optional, so the workspace handles both.

| Section | Milestone |
|---|---|
| Request validation, `analysis_id`, `external_id`, `advisory`, `meta.latency_ms.total` | 1 |
| `interpretation`, LLM fields in `meta` (`model`, `prompt_version`, `taxonomy_version`, `latency_ms.llm`, `usage`, `estimated_cost_usd`), `warnings` (only `invalid_entity_dropped` until Milestone 3) | 2 |
| `verified_facts`, `policies`, `decision` (priority and next action), the other warning codes, `meta.rules_version` | 3 |

Owner decisions for Milestone 2:
- `warnings` is delivered from Milestone 2, because entity normalisation already produces `invalid_entity_dropped`; an empty list means no warnings.
- In replay mode, `meta.usage` and `meta.estimated_cost_usd` are `null` (not applicable: no tokens are used). `meta.model` starts with `replay:` to make this visible.
- With the OpenAI provider, `meta.usage` adds up the tokens of every model call made for the analysis, retries included, as OpenAI reported them. `meta.estimated_cost_usd` is computed from the model's price configured in the backend's settings (USD per million input and output tokens, rounded half up to 6 decimal places), and is `null` when no price is configured: a cost is never guessed.

### What Milestone 1 returns

Before any AI analysis exists, a valid request returns:

```json
{
  "analysis_id": "6f1c2a9e-3b7d-4c51-9a8e-2d4f0b7c1e55",
  "external_id": "T-10293",
  "advisory": true,
  "meta": { "latency_ms": { "total": 4 } }
}
```

The workspace's ticket submission page shows, on success: a confirmation that the ticket passed validation, the `analysis_id`, the submitted ticket (from the form it sent), and a notice that AI analysis isn't available yet. On a `422`, it shows each `fields[]` message next to its form field. On any other error or if the backend is unreachable, it shows the error message and keeps the form contents.
