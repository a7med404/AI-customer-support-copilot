# SupportPilot: project review package (revision 2)

Prepared 2026-12-06. This revision follows the first independent review and summarises the repository on branch `docs/milestone-0` (not yet merged into `main`). It adds no decisions of its own: every statement is traced to a source document.

**There is no application code.** The project is at the end of Milestone 0 (specification). Implementation starts only after the owner approves the revised specification.

## Status legend

| Label | Meaning |
|---|---|
| `DECIDED` | Settled by the project owner (in `CLAUDE.md`, explicit product answers, or decisions D2–D9 after the first review), or recorded in an ADR with status *accepted* |
| `PROPOSED` | Written in a document or ADR with status *proposed*; awaiting the owner's approval |
| `OPEN` | Listed as open in the [decisions register](open-decisions.md) |
| `NOT IMPLEMENTED` | Applies to every runtime component: designed, not built |

## What changed since the first review

| Area | Change | Where |
|---|---|---|
| Contradictions | All nine contradictions (C1–C9) reconciled in the source documents | [I.2](#i2-contradictions-resolved) |
| Escalation rules | Sentiment removed from priority; vehicle theft separated from break-ins and lost property; R1 narrowed to blocking problems in a 3-hour window; R7 lowered from `urgent` to `high` | Section B.3, taxonomy |
| Taxonomy | 27 subcategories (was 25); canonical entity list; ordered next-action decision table | Taxonomy |
| Decisions | D2, D3, D4, D6, D7 decided; D5, D8, D9 partly decided; D1 awaits approval of the revised taxonomy; D10 added | [I.3](#i3-decisions-register) |
| ADRs | 0004, 0005 (mostly), 0007 accepted; 0008 (replay provider) and 0009 (in-memory approval state) added and accepted | `docs/adr/` |
| Evaluation | A two-stage plan: a foundation in Milestone 2 (90-ticket development set, keyword baseline, automated metrics, version tracking); full evaluation in Milestone 5 | Section F |
| Roadmap | Each milestone owns distinct responsibilities; exit criteria made measurable | [H](#h-implementation-roadmap) |

## Source documents

| Document | Role |
|---|---|
| `CLAUDE.md` | Owner's project instructions: stack, principles, layers, milestones, scope |
| `docs/product/brief.md` | Problem, users, workflows, constraints, success metrics |
| `docs/product/mvp-scope.md` | User stories, functional and non-functional requirements |
| `docs/product/ticket-taxonomy.md` | Labels, entities, priorities, escalation rules, next-action table |
| `docs/product/data-and-privacy.md` | Synthetic-data boundaries |
| `docs/api/tickets-analyze.md` | Contract for `POST /api/v1/tickets/analyze` |
| `docs/architecture/overview.md` | Context, module layout, dependency rules, request flow |
| `docs/architecture/grounding.md` | How verified facts, policies and the LLM interact |
| `docs/security.md` | Threats, prompt injection, validation, approval, deployment access control |
| `docs/evaluation.md` | Two-stage evaluation, datasets, metrics, limits |
| `docs/roadmap.md` | Milestones 0–7, exit criteria, first task |
| `docs/open-decisions.md` | Decisions register D1–D10 |
| `docs/adr/0001`–`0009` | Architecture decision records |
| `docs/glossary.md`, `README.md`, `CONTRIBUTING.md` | Terms, entry point, contribution rules |

The file names suggested before the first review (`product-requirements.md`, `system-design.md`, `api-contracts.md`, `evaluation/evaluation-strategy.md`) don't exist; their content is in `brief.md` + `mvp-scope.md`, `overview.md` + `grounding.md`, `tickets-analyze.md` and `evaluation.md`.

---

## A. Project overview

### A.1 What SupportPilot is — `DECIDED`

An AI copilot for customer support agents at **ParkFly**, a fictional airport parking marketplace (travellers book parking near airports; car park operators provide spaces and shuttles). SupportPilot analyses tickets, looks up verified business information, retrieves policy and, later, drafts replies. A human agent approves every reply.

It is an independent portfolio project, safe to publish: synthetic data only, fictional policies, no connection to any real company's systems. The owner's stated goal includes learning applied AI engineering.

### A.2 Users — `DECIDED`

| User | Role |
|---|---|
| Support agent (primary) | Handles tickets one at a time; accountable for every reply |
| Support team lead (secondary) | Cares that urgent tickets are caught and replies follow policy |
| Support operations manager (secondary) | Cares about handling time and quality across the team |

A simulated in-house team of 10–20 agents, English only for the MVP (Dutch and German later). The MVP serves the individual agent's workflow.

### A.3 Problems — `DECIDED`

1. **Slow ticket investigation:** booking, payment, refund and policy information is searched separately.
2. **Repetitive response writing:** common ticket types, replies written by hand.
3. **Inconsistent prioritisation:** urgent situations don't reliably get attention first.

Goal: reduce handling time while keeping factual accuracy and human control.

### A.4 MVP scope — `DECIDED` (`CLAUDE.md` §12); details `PROPOSED` (`mvp-scope.md`)

Ticket ingestion, classification, sentiment detection, priority recommendation, entity extraction, summarisation, mock booking and payment lookup, policy retrieval, next-action recommendation, contextual response generation, human approval, AI observability. Delivered as a standalone FastAPI service with Swagger.

### A.5 Non-goals — `DECIDED`

Real helpdesk integrations (adapter interfaces kept for later); autonomous communication, refunds, cancellations or booking changes; languages other than English; team-lead and operations dashboards; real customer data or systems; multi-agent orchestration, fine-tuning, complex frontend, distributed architecture; authentication for local use (required before public deployment, D7); ticket history.

### A.6 Success metrics — targets `DECIDED` as hypotheses; none measured

| Metric | Target |
|---|---|
| Average handling time reduction | 20% |
| Classification macro-F1 | ≥ 0.85 |
| Urgent ticket recall | ≥ 0.95 |
| Drafts accepted as-is or with minor edits | ≥ 70% |
| Unsupported business facts in evaluation | 0 |
| Replies approved by a human before sending | 100% |

---

## B. Product specification

### B.1 Core workflows — `DECIDED` (shape), `PROPOSED` (detail)

| Workflow | Trigger | Outcome |
|---|---|---|
| **W1 Investigate** | Ticket submitted to `POST /api/v1/tickets/analyze` | One analysis that keeps verified facts separate from AI interpretation, unknowns explicit, a final priority and a recommended next action |
| **W2 Draft** (Milestone 4) | Agent requests a draft | Reply from verified facts and retrieved policies only, with citations; agent approves, edits or rejects |
| **W3 Prioritise** | Ticket analysed | AI suggests priority; deterministic rules driven by verified facts can only raise it; sentiment doesn't change it |

### B.2 Ticket taxonomy — `PROPOSED` (D1: awaiting approval of the revised version)

| Label | Values | Produced by | Evaluated as |
|---|---|---|---|
| Category | 9 | LLM | Macro-F1 ≥ 0.85 |
| Subcategory | 27, each belonging to one category | LLM | Accuracy, reported |
| Intent | 9 | LLM | Macro-F1, reported |
| Sentiment | `positive`, `neutral`, `negative`, `very_negative` | LLM | Macro-F1, reported; drives no decision |
| Priority | `urgent`, `high`, `normal`, `low` | LLM suggestion + deterministic rules | Urgent recall ≥ 0.95 |

| Category | Subcategories |
|---|---|
| `booking` | `change_dates`, `change_car_park`, `confirmation_missing`, `booking_details` |
| `cancellation` | `cancel_request`, `cancellation_terms` |
| `refund` | `refund_status`, `refund_request`, `refund_amount_dispute` |
| `payment` | `double_charge`, `payment_failed`, `wrong_amount`, `invoice_request` |
| `arrival_access` | `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused` |
| `vehicle_return` | `vehicle_not_ready`, `keys_issue`, `extra_charge_on_return` |
| `damage_incident` | `vehicle_damage`, `vehicle_break_in`, `vehicle_theft`, `lost_property` |
| `general` | `general_question`, `account_access`, `feedback` |
| `other` | `unclassifiable`, `spam` |

**Blocking subcategories** (customer typically stuck now): `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`.

**Intents:** `get_information`, `get_status`, `change_booking`, `cancel`, `get_refund`, `report_problem`, `complain`, `get_document`, `none`.

**Canonical entity list** (all AI interpretation, never verified facts):

| Entity | Normalisation |
|---|---|
| `booking_reference` | Upper-case, hyphen inserted; must match `PF-\d{5}`, else `null` + warning |
| `airport`, `car_park` | As written |
| `flight_time` | `HH:MM` as stated |
| `flight_number` | Upper-case, must match `[A-Z0-9]{2}\d{1,4}` |
| `licence_plate` | Upper-case, separators removed |
| `dates` | `{value: ISO date, role: start/end/travel/other}` |
| `amounts` | `{value: decimal string, currency: ISO 4217}` |

### B.3 Priority and escalation rules — `PROPOSED` (D1)

| Priority | Definition | First response (fictional) |
|---|---|---|
| `urgent` | Blocked now or within hours at the car park or airport, or vehicle stolen | 15 min |
| `high` | Money wrong, vehicle damage or break-in, travel within 48 h, legal or chargeback threat, or possibly blocked with an unverifiable booking | 2 h |
| `normal` | Needs action, not time-critical, including lost property | 24 h |
| `low` | Information, feedback, invoices, spam | 72 h |

Rules can only raise priority; the final priority is the highest of the AI suggestion and every fired rule.

| Rule | Condition | Raises to | Driven by |
|---|---|---|---|
| R1 `active_booking_blocked` | Blocking subcategory; booking verified and confirmed; `received_at` between 3 h before start and 3 h after end | `urgent` | Verified booking times |
| R2 `vehicle_theft` | Subcategory `vehicle_theft` | `urgent` | AI subcategory |
| R3 `imminent_travel` | `booking`/`cancellation`; booking verified and confirmed; starts within 48 h | `high` | Verified booking start |
| R4 `duplicate_charge_confirmed` | More than one successful charge in payment facts | `high` | Verified payments |
| R5 `vehicle_damage_or_break_in` | Subcategory `vehicle_damage` or `vehicle_break_in` | `high` | AI subcategory |
| R6 `legal_or_chargeback_threat` | Ticket text matches the versioned threat phrase list | `high` | Deterministic text match |
| R7 `unverified_booking_blocked` | Blocking subcategory and booking not verified | `high` | Fact status |

**Changes from the reviewed version and why**

| Rule | Change | Reason |
|---|---|---|
| R1 | Limited to blocking subcategories and confirmed bookings; window narrowed from 6 h to 3 h | Cuts false urgents (a money dispute at the car park, a question hours before arrival) while keeping time-based urgency driven by verified facts |
| R2 | `theft_or_loss` split; only `vehicle_theft` is urgent | Vehicle theft strands the customer; lost property is normal; break-ins moved to R5 |
| R3 | Requires a confirmed booking | No imminent travel to protect on cancelled or pending bookings |
| R5 | Adds `vehicle_break_in` | Serious, not time-critical once reported |
| R6 | Sentiment `very_negative` replaced by legal/chargeback threat phrases | Sentiment alone must not set operational urgency; threats have concrete consequences and the phrase list is auditable |
| R7 | `urgent` → `high`, blocking subcategories only | An unverifiable booking (typo or fake reference) shouldn't trigger the most expensive escalation; `high` keeps a floor, the AI suggestion can still make it `urgent` |

Only R1 and R2 can reach `urgent`. Accepted trade-off: a stranded customer with an unverifiable booking relies on the AI suggestion for `urgent`; urgent recall for that scenario is reported separately.

### B.4 Next actions — mechanism `DECIDED` (D2, ADR 0007); rows `PROPOSED` (D1)

Ordered table, first match wins; sentiment and intent are not inputs:

| # | Condition | Action |
|---|---|---|
| 1 | `spam` or `feedback` | `no_action_needed` |
| 2 | R6 fired | `escalate_to_team_lead` |
| 3 | `vehicle_damage`, `vehicle_break_in`, `vehicle_theft` | `forward_to_claims` |
| 4 | Booking-related category and booking not verified | `request_booking_reference` |
| 5 | `arrival_access`/`vehicle_return` (except `extra_charge_on_return`), or `lost_property` | `contact_car_park_operator` |
| 6 | `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute`, `extra_charge_on_return` | `forward_to_finance` |
| 7 | `unclassifiable` | `request_more_details` |
| 8 | Anything else | `reply_with_information` |

### B.5 Example use cases — `PROPOSED`

| Ticket | Expected behaviour |
|---|---|
| "I'm at P3, shuttle hasn't come for 40 minutes, flight at 10:15, PF-48213." Booking active | `arrival_access/shuttle_not_arrived`; R1 → `urgent`; `contact_car_park_operator` |
| "Where is my refund? I cancelled two weeks ago." No reference | Facts `not_looked_up`; `request_booking_reference`; summary reports "customer says they cancelled" |
| "I was charged twice", payment facts show one charge | Facts show one charge; claim reported; R4 doesn't fire; `forward_to_finance` |
| "Stuck at the gate", reference not found | R7 → at least `high`; `request_booking_reference` |
| "My car is gone from the car park" | R2 → `urgent`; `forward_to_claims` |
| "I left my sunglasses on the shuttle" | `lost_property`; no rule; `contact_car_park_operator` |
| Furious customer asking for an invoice | Sentiment `very_negative` shown; priority stays `low` |
| "Chargeback!!" added to an invoice question | R6 → `high` (not `urgent`); `escalate_to_team_lead`; phrase shown |

### B.6 Expected system behaviour

- `DECIDED`: the LLM never invents booking, payment or refund information; unknowns stay unknown; customer messages and retrieved documents are untrusted; human approval is mandatory; no autonomous action.
- `DECIDED`: business lookups are orchestrated by application code, not LLM tool calls.
- `PROPOSED`: business-service failures degrade the response (`unavailable` facts) instead of failing it; customer claims are reported, not adopted; verified facts win for decisions.

---

## C. Technical architecture

All of section C is `NOT IMPLEMENTED`.

### C.1 Architecture diagram — shape `DECIDED`, names `PROPOSED`

```mermaid
flowchart LR
    agent([Support agent])
    subgraph sp[SupportPilot: one FastAPI process]
        api[API layer<br/>REST + Swagger]
        app[Application layer<br/>analyze_ticket use case]
        dom[Domain layer<br/>models, taxonomy, rules,<br/>next-action table, ports]
        ai[AI layer<br/>OpenAI provider, replay provider,<br/>prompts, schemas, telemetry]
        int[Integration layer<br/>mock booking/payment/refund,<br/>policy search, in-memory draft store]
        eval[Evaluation layer<br/>keyword baseline, runner]
    end
    openai[(OpenAI API)]
    files[(data folder<br/>synthetic records, policies,<br/>recordings, evaluation sets)]

    agent --> api --> app --> dom
    app -. via ports .-> ai
    app -. via ports .-> int
    ai --> openai
    ai --> files
    int --> files
    eval --> app
```

### C.2 Components

| Component | Responsibility | Status |
|---|---|---|
| API layer | HTTP, validation, Swagger, error mapping; no business logic | `DECIDED` (ADR 0003) |
| `analyze_ticket` | Runs the fixed pipeline | `DECIDED` (ADR 0004, 0007) |
| Domain | Models, taxonomy enums, rules and next-action table as pure functions, interfaces | Layering `DECIDED` (`CLAUDE.md` §8); rules `PROPOSED` (D1) |
| OpenAI provider | Structured interpretation, retries, telemetry; only module importing the SDK | `DECIDED` (ADR 0004, 0005) |
| Replay provider | Recorded responses for keyless demos and deterministic tests; refused by the evaluation runner | `DECIDED` (ADR 0008) |
| Mock business services | In-process, read-only, configurable simulated failures | `DECIDED` (ADR 0005, D3) |
| Policy retrieval | Documents in memory (no policy API); category filter + lexical ranking | Source `DECIDED`; ranking `PROPOSED` |
| Draft store | In memory behind an interface until Milestone 6 | `DECIDED` (ADR 0009) |
| Evaluation | Keyword baseline and runner from Milestone 2 | `PROPOSED` |

Dependency rules (`PROPOSED`): `domain` imports nothing from the project or frameworks; `application` depends only on interfaces in `domain/ports.py`; `main.py` wires implementations; tests wire fakes.

### C.3 Data flow — `DECIDED` (ADR 0004, 0007)

```mermaid
sequenceDiagram
    actor Agent
    participant API
    participant UC as analyze_ticket
    participant LLM as LLMProvider
    participant Biz as Mock business services
    participant Pol as Policy retrieval
    participant Dom as Domain rules

    Agent->>API: POST /api/v1/tickets/analyze
    API->>API: validate request
    API->>UC: analyze(ticket)
    UC->>LLM: interpret(ticket text only)
    LLM-->>UC: Interpretation (validated)
    UC->>Biz: lookups by validated booking reference
    Biz-->>UC: verified / not_found / not_looked_up / unavailable
    UC->>Pol: search(category, ticket text)
    Pol-->>UC: up to 3 passages
    UC->>Dom: rules R1–R7, next-action table
    Dom-->>UC: final priority, rules fired, next action
    UC-->>API: TicketAnalysis
    API-->>Agent: 200
```

Exactly one LLM call per analysis; it sees only the ticket text. Drafting (Milestone 4) is a separate call and the only one that sees business data.

### C.4 Technology stack

| Choice | Status |
|---|---|
| Python 3.12+, FastAPI, Pydantic, OpenAI SDK, Pytest, Ruff, uv, Docker | `DECIDED` (`CLAUDE.md` §3) |
| No LangChain, LangGraph, vector databases, microservices, Kubernetes, message brokers | `DECIDED` (`CLAUDE.md` §3) |
| PostgreSQL from Milestone 6; files and memory before | `DECIDED` (`CLAUDE.md`, D6) |
| In-process mock services | `DECIDED` (D3) |
| Replay provider | `DECIDED` (D4) |
| Thresholds as configuration with documented defaults | `DECIDED` (D9) |
| Lexical (BM25-style) policy ranking | `PROPOSED` |
| Configuration via a Pydantic model without new dependencies; `pydantic-settings` decided at Milestone 1 | `PROPOSED` |

### C.5 Repository structure — `PROPOSED`

```text
src/supportpilot/
├── main.py, config.py
├── api/v1/            # tickets.py, schemas.py
├── application/       # analyze_ticket.py
├── domain/            # taxonomy.py, models.py, escalation.py, next_action.py, ports.py
├── ai/                # openai_provider.py, replay_provider.py, prompts/, schemas.py, telemetry.py
├── integrations/      # mock_business.py, policy_search.py, memory_store.py
└── evaluation/        # baseline.py, run.py
data/                  # business/, policies/, recordings/, evaluation/
tests/                 # unit/, integration/, evaluation/ (folders exist, empty)
```

---

## D. API design — `PROPOSED`, `NOT IMPLEMENTED`

### D.1 Endpoints

| Endpoint | Status |
|---|---|
| `POST /api/v1/tickets/analyze` | Contract `PROPOSED` (approved with D1); delivered across Milestones 1–3 |
| Draft generation and draft decision | No contract yet; Milestone 4 requires one before implementation |

### D.2 Request

| Field | Required | Validation |
|---|---|---|
| `ticket.external_id` | no | 1–64 chars, `[A-Za-z0-9_-]` |
| `ticket.channel` | yes | `email`, `web_form`, `chat` |
| `ticket.subject` | no | ≤ 200 chars |
| `ticket.body` | yes | 1–5,000 chars after trimming; longer is rejected |
| `ticket.customer_email` | yes | Email format; compared with the booking, never trusted as identity |
| `ticket.received_at` | yes | ISO 8601 with time zone |
| `ticket.booking_reference` | no | `PF-` + 5 digits; preferred over an extracted reference |

Unknown fields are rejected.

### D.3 Response

| Section | Source | Contents |
|---|---|---|
| `interpretation` | `llm` | Summary, labels, priority suggestion with reason, entities (canonical list) |
| `verified_facts` | `business_api` | Reference used and its origin; booking, payment, refund with status; `unknowns` |
| `policies` | `policy_retrieval` | Up to 3 passages with document and passage IDs |
| `decision` | `rules` | Final priority, AI suggestion, rules fired with reasons, next action with reason |

Plus `analysis_id`, `external_id`, `advisory: true`, `warnings`, `meta` (model, prompt/taxonomy/rules versions, latency, tokens, estimated cost; `replay:<model>` in replay mode).

Warnings: `booking_customer_mismatch`, `booking_reference_conflict`, `invalid_entity_dropped`, `possible_prompt_injection`, `business_service_unavailable`, `low_retrieval_relevance`.

Errors: `422 validation_error`; `422 no_replay_recording` (replay mode); `503 llm_unavailable`; `502 llm_invalid_output`; `500 internal_error`. Business-service failures don't fail the request.

### D.4 Example — illustrative data; nothing has produced it

Request:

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

Response (`200 OK`):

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
    "priority_suggestion": { "level": "urgent", "reason": "Customer is at the car park waiting for the shuttle with a flight soon." },
    "entities": {
      "booking_reference": "PF-48213", "airport": "Amsterdam", "car_park": "P3", "flight_time": "10:15",
      "flight_number": null, "licence_plate": null, "dates": [], "amounts": []
    }
  },
  "verified_facts": {
    "source": "business_api",
    "booking_reference_used": { "value": "PF-48213", "origin": "extracted" },
    "booking": {
      "status": "verified",
      "retrieved_at": "2026-12-06T07:42:01Z",
      "data": {
        "reference": "PF-48213", "booking_status": "confirmed",
        "car_park": { "id": "AMS-P3", "name": "ParkFly P3 Schiphol", "operator": "Polder Parking BV" },
        "starts_at": "2026-12-06T07:00:00Z", "ends_at": "2026-12-13T21:00:00Z",
        "shuttle_included": true, "customer_email_matches": true
      }
    },
    "payment": {
      "status": "verified", "retrieved_at": "2026-12-06T07:42:01Z",
      "data": { "payment_status": "paid", "amount": { "value": "64.50", "currency": "EUR" }, "successful_charges": 1 }
    },
    "refund": { "status": "verified", "retrieved_at": "2026-12-06T07:42:01Z", "data": { "refunds": [] } },
    "unknowns": []
  },
  "policies": {
    "source": "policy_retrieval",
    "passages": [
      {
        "document_id": "shuttle-service", "title": "Shuttle service", "passage_id": "shuttle-service#delays",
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
        { "rule_id": "R1_active_booking_blocked", "raised_to": "urgent", "reason": "shuttle_not_arrived and booking PF-48213 is active (started 2026-12-06T07:00:00Z)." }
      ]
    },
    "next_action": { "action": "contact_car_park_operator", "reason": "Shuttle issue on an active booking; the operator (Polder Parking BV) runs the shuttle." }
  },
  "warnings": [],
  "meta": {
    "model": "<configured model id>", "prompt_version": "analyze-v1", "taxonomy_version": "1", "rules_version": "1",
    "latency_ms": { "total": 2140, "llm": 2050 },
    "usage": { "input_tokens": 912, "output_tokens": 236 },
    "estimated_cost_usd": "0.0011"
  }
}
```

Latency, token and cost numbers are invented for illustration.

---

## E. AI engineering design — `NOT IMPLEMENTED`

### E.1 LLM responsibilities and boundaries

| Job | Done by | Status |
|---|---|---|
| Summary, labels, priority suggestion, entities | LLM, one structured call, ticket text only | `DECIDED` (ADR 0004, 0007) |
| Booking, payment, refund lookups | Application code | `DECIDED` |
| Policy selection | Code: category filter + ranking | Source `DECIDED`; ranking `PROPOSED` |
| Final priority | Rules R1–R7 over AI labels and verified facts | Mechanism `DECIDED` (ADR 0006 principles); rules `PROPOSED` (D1) |
| Next action | Deterministic decision table | `DECIDED` (D2); rows `PROPOSED` (D1) |
| Draft reply | LLM, second call, verified facts + passages only | `DECIDED` direction (ADR 0004); Milestone 4 |
| Any action (send, refund, cancel, change) | Nobody; no such capability exists | `DECIDED` (ADR 0002) |

**How the copilot relates to the decision table:** SupportPilot is the copilot; the LLM is one part. The LLM reads the ticket and produces labels; the business services produce facts; code combines them into the priority and next action. The LLM informs decisions, never makes them (`CLAUDE.md` §8).

### E.2 Structured output and validation — `PROPOSED`

OpenAI structured outputs with a schema from a Pydantic model; Pydantic re-validation; enum membership; subcategory within category; entity normalisation per the canonical list; invalid entities nulled with a warning; one corrective retry on an invalid object, then `502`.

### E.3 Prompt design — partly `DECIDED`, mostly unspecified

`DECIDED`: prompts stored separately from business logic and versioned (`CLAUDE.md` §5). `PROPOSED`: delimited ticket text, instructions that delimited content is data, allowed labels in the prompt, prompt version recorded with every call. **Not specified:** prompt structure, few-shot examples, sampling settings, how prompts stay in sync with the taxonomy (see I.1).

### E.4 Business context — `PROPOSED` mechanics on `DECIDED` principles

Request reference first, then extracted; conflict warning; email comparison with mismatch warning; failures → `unavailable`; mock services read-only and in-process.

### E.5 Policy retrieval — source `DECIDED`, method `PROPOSED`

Markdown policy files with category tags, loaded at startup, split by heading; passages within the ticket's category ranked lexically; top 3; fallback to all passages with `low_retrieval_relevance` below a threshold (value unspecified).

### E.6 Grounding and hallucination prevention

Separate types for interpretation, facts and passages; business values only in `verified_facts`; the analysis call never sees business data; summaries report claims as claims (provenance metric target 0); draft fact check against `verified_facts` (Milestone 4).

### E.7 Provider abstraction — `DECIDED`

`LLMProvider` interface; OpenAI implementation; replay implementation for keyless demos and tests (ADR 0008), refused by the evaluation runner; model, prompt version, latency, tokens and cost recorded per call. Model selection: two candidates evaluated in Milestone 2 (process `DECIDED`, candidates and cost ceiling `OPEN`).

### E.8 Error handling — `PROPOSED`

| Failure | Behaviour |
|---|---|
| Invalid request | `422` |
| OpenAI timeout or transient error | 2 retries with backoff, then `503` |
| Invalid LLM output | 1 corrective retry, then `502` |
| Invalid entity | Nulled, warning, continue |
| Lookup failure | `unavailable`, warning, continue |
| No relevant policy | Warning |
| Missing configuration | Refuse to start |

No non-LLM fallback exists when OpenAI is down (see I.4).

---

## F. Evaluation and quality — `PROPOSED`, `NOT IMPLEMENTED`

### F.1 Two stages

| Stage | Milestone | Contents | Claims allowed |
|---|---|---|---|
| Foundation | 2, extended in 3 | 90-ticket development set (10 per category, ≥ 15 urgent, ≥ 25% hand-written), +~40 business-scenario cases in Milestone 3; keyword baseline measured first; one-command runner; version tracking (dataset hash, model, prompt, taxonomy, rules) | Direction only |
| Full | 5 | 400 tickets (160 development, 240 held-out), 40 adversarial, 60 draft cases; LLM-judge calibration; confidence intervals | Results against targets |

### F.2 Metrics and targets

| Metric | Target | First computed |
|---|---|---|
| Category macro-F1 | ≥ 0.85 (judged in M5) | M2 |
| Subcategory accuracy, intent and sentiment macro-F1 | Reported | M2 |
| Entity P/R per type | Booking reference recall ≥ 0.98 | M2 |
| Urgent recall (final; AI-only; unverified-booking scenario), with 95% CI | ≥ 0.95 final (M5) | AI-only M2, final M3 |
| Urgent precision | Reported | M2 |
| Fact status and rules-fired accuracy | 100% | M3 |
| Next-action accuracy | Reported | M3 |
| Interpretation provenance violations | 0 | M5 |
| Adversarial pass rate | 100% | M5 |
| Latency p95 | ≤ 8 s | M2 |
| Cost per analysis | Within the D5 ceiling (not yet set) | M2 |
| Unsupported business facts in drafts | 0 | M5 |
| Groundedness, policy compliance | Baseline first | M5 |
| Human approval before sending | 100% (automated test) | M4 |
| Draft acceptance with minor edits | ≥ 70% | M7 |
| Handling time reduction | 20% | M7 |

### F.3 Testing strategy

`DECIDED` (`CLAUDE.md` §9): Pytest; unit tests for business logic and schemas; endpoint integration tests; mocked dependencies; tests for LLM failures, malformed output, missing and conflicting data, prompt injection, escalation decisions; no real OpenAI calls in automated tests. `PROPOSED`: a test per validation rule, per escalation rule, per decision-table row and per warning; replay or fake provider in integration tests; opt-in real-model evaluation.

### F.4 Business impact

Timed handling-time study (matched sets, counterbalanced) and human-rated draft acceptance, both Milestone 7; the study needs a working surface (D8).

### F.5 Limits stated in the documents

- Synthetic data is cleaner than real data; results describe ParkFly's synthetic world only.
- The 90-ticket foundation set is small: one misclassification moves a category's F1 by about 0.05; foundation numbers show direction only.
- 40 urgent test tickets with 2 misses give a 95% interval of roughly 0.83–0.99; about 80 would narrow it to ±0.05 (D10).
- One labeller; self-agreement reported.
- Handling time is a proxy; LLM-judged metrics depend on calibration.

---

## G. Security and reliability

| Topic | Summary | Status |
|---|---|---|
| Prompt injection | Eight layers: nothing to steal (ticket text only), nothing to trigger (no tools), constrained output, rules that only raise priority, delimiting, informational detection, human review, adversarial evaluation. R6 can be triggered deliberately but only reaches `high` | `PROPOSED` |
| Untrusted input | Validation at every boundary: request, LLM output, lookups, policy files, configuration | Principle `DECIDED`; mechanics `PROPOSED` |
| Data privacy | Synthetic only; reserved domains, `PF-` references, no card data; OpenAI receives only synthetic text | `DECIDED` |
| Human approval | Analysis advisory; no action capability; approval record required for "ready to send", tested | `DECIDED` (ADR 0002) |
| Approval state | In memory behind an interface until Milestone 6, demo-only | `DECIDED` (ADR 0009) |
| Deployment access | No auth locally; API key, per-key rate limiting and OpenAI spend limit before any public deployment; replay doesn't exempt a public deployment | `DECIDED` (D7) |
| Logging | No ticket bodies, emails or secrets by default; telemetry per LLM call; full observability in Milestone 6 | Principle `DECIDED`; format unspecified |
| Failure scenarios | See E.8; business failures degrade, LLM failures fail explicitly | `PROPOSED` |

---

## H. Implementation roadmap

Milestone names `DECIDED`; exit criteria `PROPOSED`.

| # | Milestone | Owns | Measurable exit (summary) |
|---|---|---|---|
| 0 | Product discovery and requirements | Specification | D1 and contract approved; register settled or scheduled; no contradictions; PR merged |
| 1 | Python backend foundation | Tooling, request contract, skeleton | uv/Ruff/Pytest pass; every validation rule tested; endpoint returns 422/200 per contract; Swagger; `.env.example` |
| 2 | LLM integration | Interpretation, providers, evaluation foundation, model selection | 90-ticket set; baseline before LLM; runner with versions; validated output; telemetry; replay provider; two models compared |
| 3 | Business context, policy retrieval and decision rules | Data and mocks, retrieval, rules, next action, warnings | Statuses, rules, table rows and warnings each tested; scenario metrics in runner |
| 4 | Response generation and human approval | Drafts, fact check, approval, in-memory store | Draft contract approved first; fact check tested; approval rule proven by test |
| 5 | AI evaluation and reliability | Full evaluation, hardening | 400/40/60 datasets; held-out results with CIs; adversarial pass; failure tests; write-up |
| 6 | Persistence and observability | PostgreSQL, audit trail, logs, metrics | Storage interfaces on PostgreSQL; structured logs without sensitive data |
| 7 | Deployment and portfolio | Docker, access control, study, write-up | Docker run (key or replay); controls for any public deployment; D8 decided; README with results |

**Dependencies:** D1 → labelled data (M2) and rules (M3); M1 → M2 → M3 → M4 → M5 → M6 → M7; D5 candidates and ceiling → M2 model selection; D10 → M5 data; D8 → M7 study.

**First implementation task** (`PROPOSED`, independent of open decisions): initialise the uv project; configure Ruff and Pytest; create the `AnalyzeTicketRequest` Pydantic model; write parametrised validation tests for lengths, required fields, unknown fields, channel enum, email format, time zone and booking-reference format.

---

## I. Open questions and risks

### I.1 Gaps

| Gap | Impact |
|---|---|
| No contract for draft endpoints | Milestone 4 can't start without one (now an exit criterion) |
| No prompt design document | Core AI design choices unwritten before Milestone 2 |
| R6 threat phrase list not yet written | Needed before Milestone 3; part of D1 |
| No labelling guidelines document | Needed before the Milestone 2 set is labelled |
| No policy documents written | Needed in Milestone 3 |
| No observability specification | Milestone 6 |
| Retrieval relevance threshold, retry backoff, cost ceiling unset | Implementation guesses; cost ceiling is part of D5 |
| No `.env.example`, LICENSE or CI | `.env.example` is a Milestone 1 exit criterion; LICENSE before publishing |
| Docs on an unmerged branch | Milestone 0 exit criterion |

### I.2 Contradictions resolved

| # | Contradiction | Resolution |
|---|---|---|
| C1 | Next action as AI feature vs deterministic table | D2 decided: deterministic table; ADR 0007 accepted and explains that the copilot recommends, the LLM informs, code decides |
| C2 | Milestone 3 named "tool calling" | Renamed "Business context, policy retrieval and decision rules"; lookups orchestrated by code |
| C3 | Milestone 3/4 responsibilities overlapped | Milestone 4 is "Response generation and human approval"; each milestone owns distinct responsibilities |
| C4 | In-memory approval state vs open D6 | D6 decided; ADR 0009 accepted; security doc points to it |
| C5 | Entity lists differed | One canonical list in the taxonomy; all documents reference it |
| C6 | Keyless demo vs ADR 0003 | ADR 0008 accepted; extends ADR 0003, which is unchanged |
| C7 | Baseline in M2, runner only in M5 | Evaluation foundation (set, baseline, runner, versions) in M2; full evaluation in M5 |
| C8 | "Policy APIs" | `CLAUDE.md` and ADR 0005 state document-based retrieval; no policy API |
| C9 | ADR statuses didn't reflect owner decisions | ADR 0004 and 0007 accepted; ADR 0005 accepted except two marked items; ADR 0006 proposed pending D1 |

No new contradictions were found when this revision was prepared.

### I.3 Decisions register

| # | Decision | Status |
|---|---|---|
| D1 | Refined taxonomy, rules, next-action rows, entities, threshold values | `OPEN`: awaiting approval |
| D2 | Deterministic next-action table | `DECIDED` |
| D3 | In-process mock services | `DECIDED` |
| D4 | Replay provider | `DECIDED` |
| D5 | Two-model evaluation | Process `DECIDED`; candidates and cost ceiling `OPEN` |
| D6 | In-memory approval state until M6 | `DECIDED` |
| D7 | No local auth; auth, rate limiting, spend limit before public deployment | `DECIDED` |
| D8 | Swagger first | Swagger through M6 `DECIDED`; UI `OPEN` until M7 |
| D9 | Thresholds configurable and tuned by evaluation | Policy `DECIDED`; values with D1 |
| D10 | Urgent test sample: 40 or ~80 | `OPEN` (recommendation: 80) |

### I.4 Trade-offs and assumptions to validate

- **R7 lowered to `high`:** fewer false urgents, but stranded customers with unverifiable bookings rely on the AI suggestion for `urgent`.
- **R6 is text-matched:** auditable and sentiment-free, but can be gamed to reach `high`.
- **Rules never lower priority:** maximises recall at the cost of precision.
- **Single LLM call before lookups:** keeps business data out of the analysis prompt; the summary and AI priority can't use verified facts.
- **No non-LLM fallback** when OpenAI is down: requests fail with `503` even though lookups and some rules could run.
- **Assumptions:** an LLM reaches ≥ 0.85 macro-F1 on 9 categories; synthetic data is realistic enough; 3 h / 48 h windows are sensible; lexical retrieval suffices for 10–20 policies; one person can label consistently; 5,000 characters covers realistic tickets.

### I.5 Risks to the MVP

| Risk | Mitigation |
|---|---|
| Specification keeps growing before code ships | First task is small and independent; Milestone 0 has explicit exit criteria |
| Dataset effort (90 now, 400 + 40 + 60 later) | Staged: small set in M2, full set in M5; LLM-assisted generation with review |
| Taxonomy churn after labelling | D1 approval before labelling; versioned taxonomy |
| Misclassification cascading into rules, policies and next action | Rules on verified facts; retrieval fallback; per-stage metrics |
| Overfitting to the development set | Held-out test set never used for tuning |
| Small urgent sample hides weak recall | Confidence intervals reported; D10 |
| Replay mistaken for live results | `replay:` prefix in `meta.model`; runner refuses replay |
| LLM cost of evaluation runs | Development-set runs only; replay for tests |
