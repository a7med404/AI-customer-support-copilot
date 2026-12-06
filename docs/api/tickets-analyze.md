# `POST /api/v1/tickets/analyze`

Status: PROPOSED contract, awaiting approval with the taxonomy (D1). Labels and the entity fields come from the [ticket taxonomy](../product/ticket-taxonomy.md) (see [entities](../product/ticket-taxonomy.md#entities-canonical-list)); the rules for which data is trusted are in [Grounding](../architecture/grounding.md).

Analyses one support ticket and returns an advisory analysis for a human agent. It doesn't send anything, change any booking, or store the ticket. Clients are the Nuxt agent workspace, the evaluation runner and developers using Swagger; other endpoints are listed in [API contracts](README.md).

## Request

```http
POST /api/v1/tickets/analyze
Content-Type: application/json
```

```json
{
  "ticket": {
    "external_id": "T-10293",
    "channel": "email",
    "subject": "Shuttle not here!!",
    "body": "Hi, I'm at the P3 car park at Amsterdam airport and the shuttle hasn't come for 40 minutes. My flight leaves at 10:15. Booking PF-48213. Please help!",
    "customer_email": "sam.devries@example.com",
    "received_at": "2026-12-06T07:42:00Z",
    "booking_reference": null
  }
}
```

| Field | Type | Required | Validation |
|---|---|---|---|
| `external_id` | string | no | 1–64 chars, `[A-Za-z0-9_-]`. Echoed back for correlation |
| `channel` | enum | yes | `email`, `web_form`, `chat` |
| `subject` | string | no | ≤ 200 chars |
| `body` | string | yes | 1–5,000 chars after trimming. Longer bodies are rejected, not truncated, so nothing is silently lost |
| `customer_email` | string | yes | Valid email format. Compared with the booking's email, never trusted as identity |
| `received_at` | datetime | yes | ISO 8601 with time zone. Used for time-based escalation rules |
| `booking_reference` | string | no | `PF-` followed by 5 digits. A structured form field; preferred over a reference extracted from the text |

Unknown fields are rejected (`extra = "forbid"`), so typos surface as errors instead of being ignored.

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
    "prompt_version": "analyze-v1",
    "taxonomy_version": "1",
    "rules_version": "1",
    "latency_ms": { "total": 2140, "llm": 2050 },
    "usage": { "input_tokens": 912, "output_tokens": 236 },
    "estimated_cost_usd": "0.0011"
  }
}
```

### Example 2: no booking reference, facts unknown

Request body: `"Where is my refund?? I cancelled two weeks ago and still nothing."`, no `booking_reference`.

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

### Fact status values

| `status` | Meaning | `data` present? |
|---|---|---|
| `verified` | The lookup succeeded | Yes |
| `not_found` | No record for this reference | No |
| `not_looked_up` | No valid reference to look up with (`reason` says why) | No |
| `unavailable` | The business service failed or timed out | No |

Anything other than `verified` is listed in `unknowns`.

### Warnings

Warnings never change labels or facts; they tell the agent what to double-check.

| Code | When |
|---|---|
| `booking_customer_mismatch` | The booking's email differs from `customer_email`. The booking may belong to someone else, so details must not be disclosed without checking |
| `booking_reference_conflict` | The request field and the text contain different references. The request field is used |
| `invalid_entity_dropped` | The LLM extracted a value that failed validation (for example a malformed booking reference). It was set to `null` |
| `possible_prompt_injection` | The ticket contains text that looks like instructions to the AI. Informational; handling is described in [Security](../security.md) |
| `business_service_unavailable` | A lookup failed; the affected fact is `unavailable` |
| `low_retrieval_relevance` | No policy passage scored above the relevance threshold |

## Errors

Errors use one body shape:

```json
{ "error": { "code": "llm_unavailable", "message": "The analysis model did not respond after 2 attempts.", "request_id": "6f1c2a9e-…" } }
```

| Status | `code` | When |
|---|---|---|
| `422` | `validation_error` | The request breaks the rules above. FastAPI's field-level details are included |
| `503` | `llm_unavailable` | The LLM call failed or timed out after bounded retries |
| `502` | `llm_invalid_output` | The LLM output failed schema validation after one corrective retry |
| `422` | `no_replay_recording` | Replay mode only ([ADR 0008](../adr/0008-replay-llm-provider.md)): no recorded response exists for this ticket and prompt version |
| `500` | `internal_error` | Anything unexpected. No stack traces or internal details in the body |

In replay mode, successful responses carry `meta.model = "replay:<original model>"`.

Business-service failures don't fail the request: they show up as `unavailable` facts plus a warning, because a partial, honest analysis is more useful than none.

## Delivery by milestone

The contract above is the MVP target. Sections are filled in as milestones land; until then they're absent from the response, so clients can rely on the shape.

| Section | Milestone |
|---|---|
| Request validation, `analysis_id`, `meta` (without LLM fields) | 1 |
| `interpretation`, LLM fields in `meta` | 2 |
| `verified_facts`, `policies`, `decision.priority`, `warnings` | 3 |
| `decision.next_action` | 3 (deterministic decision table, [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md)) |
