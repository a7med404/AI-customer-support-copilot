# SupportPilot: project review package (revision 3)

Prepared 2026-12-06. Summarises the repository on branch `docs/milestone-0` (not yet merged into `main`) after the final Milestone 0 updates. It adds no decisions of its own: every statement is traced to a source document.

**There is no application code.** The project is at the end of Milestone 0 (specification). Implementation starts only after the owner approves the specification.

## Status legend

| Label | Meaning |
|---|---|
| `DECIDED` | Settled by the project owner (in `CLAUDE.md`, explicit product answers, or decisions after the reviews), or recorded in an ADR with status *accepted* |
| `PROPOSED` | Written in a document or ADR with status *proposed*; awaiting the owner's approval |
| `OPEN` | Listed as open in the [decisions register](open-decisions.md) |
| `NOT IMPLEMENTED` | Applies to every runtime component: designed, not built |

## What changed in revision 3

| Area | Change | Where |
|---|---|---|
| Product scope | SupportPilot is full-stack: a **Nuxt.js + TypeScript + Tailwind CSS** agent workspace is a core requirement (no React); Swagger is a developer tool. D8 superseded | ADR 0010, `CLAUDE.md`, brief, MVP scope |
| Roadmap | Nine milestones (0–8); each capability milestone delivers its API and the workspace view; a separate human-approval milestone; next action moves to the Copilot milestone | Roadmap, `CLAUDE.md` §14 |
| Next-action table | Explicit rows for blocked customers by booking status, so an unverified booking never falls through to operator contact; new action `check_booking_manually` when the booking service is down; nine worked examples | Taxonomy |
| API | An index of contracts; a proposed health endpoint; the inbox endpoints outlined but not yet specified | `docs/api/README.md` |
| Decisions | D11–D17 added for the questions the workspace raises | Decisions register |
| ADRs | ADR 0010 added; ADR 0003 annotated as partly superseded; ADR 0009 milestone numbers updated (decision unchanged); ADR 0004's open question marked resolved | `docs/adr/` |

Earlier revisions resolved nine contradictions (C1–C9) and refined the escalation rules; those changes stand.

## Source documents

| Document | Role |
|---|---|
| `CLAUDE.md` | Owner's project instructions: stack (backend and frontend), principles, layers, milestones, scope |
| `docs/product/brief.md` | Problem, users, workflows, constraints, success metrics |
| `docs/product/mvp-scope.md` | User stories, analyze requirements, workspace requirements, non-functional requirements |
| `docs/product/ticket-taxonomy.md` | Labels, entities, priorities, escalation rules, next-action table with examples |
| `docs/product/data-and-privacy.md` | Synthetic-data boundaries |
| `docs/api/README.md` | Index of API contracts, health contract, inbox outline |
| `docs/api/tickets-analyze.md` | Contract for `POST /api/v1/tickets/analyze` |
| `docs/architecture/overview.md` | System context, repository layout, backend and frontend rules, request flow |
| `docs/architecture/grounding.md` | How verified facts, policies and the LLM interact; how the workspace shows trust levels |
| `docs/security.md` | Threats, prompt injection, validation, approval, deployment access control |
| `docs/evaluation.md` | Two-stage evaluation, datasets, metrics, limits |
| `docs/roadmap.md` | Milestones 0–8, exit criteria, first task |
| `docs/open-decisions.md` | Decisions register D1–D17 |
| `docs/adr/0001`–`0010` | Architecture decision records |
| `docs/glossary.md`, `README.md`, `CONTRIBUTING.md` | Terms, entry point, contribution rules |

---

## A. Project overview

### A.1 What SupportPilot is — `DECIDED`

A full-stack AI copilot for customer support agents at **ParkFly**, a fictional airport parking marketplace. Agents work in a Nuxt.js agent workspace backed by a FastAPI service. SupportPilot analyses tickets, looks up verified business information, retrieves policy, recommends a next action and drafts replies; a human agent approves every reply. An independent, publishable portfolio project: synthetic data only, fictional policies, no real systems.

### A.2 Users — `DECIDED`

Primary: support agent (accountable for every reply). Secondary: support team lead, support operations manager. A simulated in-house team of 10–20 agents, English only for the MVP. The MVP serves the individual agent's workflow.

### A.3 Problems — `DECIDED`

Slow ticket investigation; repetitive response writing; inconsistent prioritisation. Goal: reduce handling time while keeping factual accuracy and human control.

### A.4 MVP scope — `DECIDED` (`CLAUDE.md` §12); details `PROPOSED`

Ticket ingestion, classification, sentiment, priority, entity extraction, summarisation, mock booking and payment lookup, policy retrieval, next-action recommendation, response drafts, human approval, AI observability, and the **agent workspace** (inbox, ticket view, analysis, verified facts, policies, next action, draft editing and approval).

### A.5 Non-goals — `DECIDED`

Real helpdesk integrations (adapters kept for later); autonomous communication, refunds, cancellations or booking changes; languages other than English; team-lead dashboards and admin tools; real data or systems; multi-agent orchestration, fine-tuning, distributed architecture; React or React-based frameworks; authentication for local use (required before public deployment). Multi-message threads are out of scope if D14 confirms one message per ticket.

### A.6 Success metrics — targets `DECIDED` as hypotheses; none measured

Handling time −20%; category macro-F1 ≥ 0.85; urgent recall ≥ 0.95; drafts accepted as-is or with minor edits ≥ 70%; 0 unsupported business facts; 100% human approval before sending.

---

## B. Product specification

### B.1 Workflows — shape `DECIDED`, detail `PROPOSED`

| Workflow | Trigger | Outcome |
|---|---|---|
| W1 Investigate | Agent opens a ticket from the inbox | Analysis with AI interpretation, verified facts, unknowns, policies, final priority and next action, each in a labelled area |
| W2 Draft | Agent asks for a draft | Cited draft from verified facts and policies only; agent edits, approves or rejects |
| W3 Prioritise | Ticket analysed | Rules driven by verified facts raise priority; sentiment doesn't change it |

### B.2 Agent workspace — `DECIDED` (ADR 0010); details `PROPOSED`

| Requirement | Milestone |
|---|---|
| Layout shell; backend status with replay-mode banner | 1 |
| Inbox with status and priority; ticket view with the customer's message | 2 |
| Interpretation panel labelled AI-generated | 2 |
| Verified facts with unknowns and reasons; policies; final priority with fired rules; warnings | 3 |
| Next action; draft with citations and fact-check flags; editing | 4 |
| Approve (as is or edited) and reject with confirmation; acknowledge fact-check flags; no send action | 5 |
| Audit history | 7 |
| Accessibility (proposed WCAG 2.2 AA), end-to-end tests, polish | 8 |

Rules: the workspace computes no business rule; customer, LLM and policy text is rendered as text, never HTML; no view before its API contract is approved.

### B.3 Ticket taxonomy — `PROPOSED` (D1)

9 categories, 27 subcategories, 9 intents, 4 sentiments, 4 priorities.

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

Blocking subcategories: `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`.

Canonical entities (AI interpretation, never facts): `booking_reference` (`PF-\d{5}`), `airport`, `car_park`, `flight_time`, `flight_number`, `licence_plate`, `dates[]`, `amounts[]`.

### B.4 Priority and escalation rules — `PROPOSED` (D1)

| Rule | Condition | Raises to |
|---|---|---|
| R1 | Blocking subcategory; booking verified and confirmed; `received_at` within 3 h before start to 3 h after end | `urgent` |
| R2 | `vehicle_theft` | `urgent` |
| R3 | `booking`/`cancellation`; confirmed booking starting within 48 h | `high` |
| R4 | More than one successful charge in verified payments | `high` |
| R5 | `vehicle_damage` or `vehicle_break_in` | `high` |
| R6 | Legal or chargeback threat phrase | `high` |
| R7 | Blocking subcategory and booking not verified | `high` |

Rules only raise priority; sentiment never sets it; only R1 and R2 reach `urgent`.

### B.5 Next-action decision table — mechanism `DECIDED` (D2), rows `PROPOSED` (D1)

First match wins. "Missing reference" = `not_looked_up` or `not_found`; "service down" = `unavailable`.

| # | Condition | Action |
|---|---|---|
| 1 | `spam` or `feedback` | `no_action_needed` |
| 2 | R6 fired | `escalate_to_team_lead` |
| 3 | `vehicle_damage`, `vehicle_break_in`, `vehicle_theft` | `forward_to_claims` |
| 4 | Blocking subcategory, missing reference | `request_booking_reference` |
| 5 | Blocking subcategory, service down | `check_booking_manually` |
| 6 | Blocking subcategory, verified | `contact_car_park_operator` |
| 7 | `lost_property` | `contact_car_park_operator` |
| 8 | Booking-related category, missing reference | `request_booking_reference` |
| 9 | Booking-related category, service down | `check_booking_manually` |
| 10 | `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute`, `extra_charge_on_return` | `forward_to_finance` |
| 11 | `unclassifiable` | `request_more_details` |
| 12 | Anything else | `reply_with_information` |

A blocked customer reaches operator contact only with a verified booking (row 6).

| Example | Result |
|---|---|
| Unverified booking (reference not found) + blocked at the gate | Row 4 → `request_booking_reference`; R7 → `high` |
| Booking service down + blocked at the gate | Row 5 → `check_booking_manually`; R7 → `high` |
| Verified, active booking + blocked at the gate | Row 6 → `contact_car_park_operator`; R1 → `urgent` |
| Lost property | Row 7 → `contact_car_park_operator`; no rule |
| Vehicle theft | Row 3 → `forward_to_claims`; R2 → `urgent` |
| Payment dispute (double charge, verified) | Row 10 → `forward_to_finance`; R4 → `high` |
| Booking question without a valid reference | Row 8 → `request_booking_reference` |

---

## C. Technical architecture — `NOT IMPLEMENTED`

### C.1 Diagram — shape `DECIDED`, names `PROPOSED`

```mermaid
flowchart LR
    agent([Support agent])
    subgraph fe[Agent workspace: Nuxt.js + TypeScript]
        ui[Pages and components]
        server[Nuxt server routes<br/>API proxy, proposed D12]
    end
    subgraph be[Backend: one FastAPI process]
        api[REST API /api/v1 + Swagger]
        app[Application: analyze_ticket, drafts, approvals]
        dom[Domain: models, taxonomy, rules,<br/>next-action table, ports]
        ai[AI: OpenAI provider, replay provider,<br/>prompts, telemetry]
        int[Integrations: mock services, policy search,<br/>in-memory stores]
        eval[Evaluation: keyword baseline, runner]
    end
    openai[(OpenAI API)]
    files[(Backend data folder)]

    agent --> ui --> server --> api --> app --> dom
    app -. ports .-> ai
    app -. ports .-> int
    ai --> openai
    ai --> files
    int --> files
    eval --> app
```

### C.2 Components

| Component | Responsibility | Status |
|---|---|---|
| Agent workspace | Inbox, ticket view, panels, draft editing, approval; displays only | `DECIDED` (ADR 0010) |
| Frontend–backend integration | Nuxt server proxy + generated types | `OPEN` (D12) |
| API layer | HTTP, validation, Swagger, errors | `DECIDED` (ADR 0003) |
| `analyze_ticket` | Fixed pipeline, one LLM call on ticket text only | `DECIDED` (ADR 0004, 0007) |
| Rules and next-action table | Pure functions in the domain | Mechanism `DECIDED`; content `PROPOSED` (D1) |
| OpenAI and replay providers | Behind one interface; replay refused by evaluation | `DECIDED` (ADR 0004, 0005, 0008) |
| Mock business services | In-process, read-only | `DECIDED` (D3) |
| Policy retrieval | Documents in memory; lexical ranking | Source `DECIDED`; ranking `PROPOSED` |
| Ticket store (inbox) | Before persistence | `OPEN` (D11) |
| Draft store | In memory until Milestone 7 | `DECIDED` (ADR 0009) |

### C.3 Data flow — `DECIDED`

Agent opens ticket → workspace requests analysis → FastAPI validates → one LLM call (ticket text only) → validated interpretation → code looks up booking, payment, refund → policy retrieval → rules R1–R7 and next-action table → response with four labelled sections → workspace shows each in its own area.

### C.4 Technology stack

| Choice | Status |
|---|---|
| Backend: Python 3.12+, FastAPI, Pydantic, OpenAI SDK, Pytest, Ruff, uv, Docker | `DECIDED` (`CLAUDE.md` §3) |
| Frontend: Nuxt.js, TypeScript, Tailwind CSS | `DECIDED` (owner, ADR 0010) |
| Nuxt UI | `OPEN` (D13, proposed by owner) |
| Excluded: LangChain, LangGraph, vector DBs, microservices, Kubernetes, message brokers, React | `DECIDED` |
| PostgreSQL from Milestone 7; files and memory before | `DECIDED` |
| Frontend tooling (pnpm, Vitest + `@nuxt/test-utils`, Playwright, ESLint) and WCAG 2.2 AA | `OPEN` (D15) |

### C.5 Repository layout — `OPEN` (D17), recommended

```text
backend/    pyproject.toml, src/supportpilot/{api/v1, application, domain, ai, integrations, evaluation},
            data/{business, policies, recordings, evaluation}, tests/{unit, integration, evaluation}
frontend/   nuxt.config.ts, app.vue, pages/, components/, composables/, server/api/, types/, tests/
docs/       specification
docker-compose.yml (Milestone 8)
```

The empty root `data/` and `tests/` folders would move into `backend/`.

---

## D. API design — `PROPOSED`, `NOT IMPLEMENTED`

| Endpoint | Contract | Milestone |
|---|---|---|
| `GET /api/v1/health` | `PROPOSED`: `{status, version, llm_provider}` | 1 |
| `POST /api/v1/tickets/analyze` | `PROPOSED` | 1 → 4 |
| Inbox endpoints (create, list, get, analyse stored ticket) | Outline only; needs D11, D14 | 2 |
| Draft endpoints | Not written | 4 |
| Draft decision endpoint | Not written; needs D16 | 5 |

**Analyze request:** `external_id` (optional), `channel` (`email`/`web_form`/`chat`), `subject` (≤ 200), `body` (1–5,000, rejected if longer), `customer_email`, `received_at` (with time zone), `booking_reference` (optional, `PF-\d{5}`); unknown fields rejected.

**Analyze response:** `interpretation` (`llm`), `verified_facts` (`business_api`, with statuses `verified`/`not_found`/`not_looked_up`/`unavailable` and `unknowns`), `policies` (`policy_retrieval`), `decision` (`rules`: final priority, AI suggestion, rules fired, next action), plus `analysis_id`, `advisory: true`, `warnings`, `meta` (versions, latency, tokens, cost; `replay:<model>` in replay mode).

**Errors:** `422 validation_error`, `422 no_replay_recording`, `503 llm_unavailable`, `502 llm_invalid_output`, `500 internal_error`.

**Example request:**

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

**Example response** (illustrative; nothing has produced it):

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

---

## E. AI engineering design — `NOT IMPLEMENTED`

| Topic | Design | Status |
|---|---|---|
| LLM role | One structured call on ticket text only: summary, labels, priority suggestion, entities. No tools, no business data | `DECIDED` |
| Decisions | Final priority and next action computed by code from AI labels and verified facts; the LLM informs, never decides | `DECIDED` |
| Structured output | Schema from a Pydantic model; re-validation; enum and subcategory checks; entity normalisation; invalid entities nulled with a warning; one corrective retry, then `502` | `PROPOSED` |
| Prompts | Stored separately and versioned (`DECIDED`); delimiting and label lists `PROPOSED`; structure, examples and sampling unspecified | Partly `DECIDED` |
| Business context | Request reference first, then extracted; email comparison; failures → `unavailable` | `PROPOSED` on `DECIDED` principles |
| Policy retrieval | Markdown documents, category filter, lexical ranking, top 3, fallback | Source `DECIDED`; method `PROPOSED` |
| Grounding | Separate types; facts only in `verified_facts`; claims reported as claims; draft fact check | `DECIDED` principles |
| Provider abstraction | Interface with OpenAI and replay implementations; telemetry per call; two-model selection | `DECIDED`; candidates and cost ceiling `OPEN` (D5) |
| Errors | 2 retries then `503`; business failures degrade; config fails fast; workspace shows errors without presenting partial analysis as complete | `PROPOSED` |

---

## F. Evaluation and quality — `PROPOSED`

| Stage | Milestone | Contents | Claims |
|---|---|---|---|
| Foundation | 2 (extended in 3–4) | 90-ticket development set; keyword baseline first; one-command runner; version tracking | Direction only |
| Full | 6 | 400 tickets (240 held out), 40 adversarial, 60 draft cases; LLM-judge calibration; confidence intervals | Against targets |

Key targets: category macro-F1 ≥ 0.85; urgent recall ≥ 0.95 (final, with CI; also AI-only and the unverified-booking scenario); booking reference recall ≥ 0.98; fact status and rules-fired accuracy 100%; adversarial pass 100%; p95 latency ≤ 8 s; 0 unsupported facts in drafts; 100% approval before ready-to-send; draft acceptance ≥ 70% and handling time −20%, both measured in the workspace in Milestone 8.

Testing: Pytest for the backend (`DECIDED`); component and end-to-end tests for the workspace (tools `OPEN`, D15); no real OpenAI calls in automated tests.

Limits: synthetic data is cleaner than real data; the foundation set is small (direction only); 40 urgent test tickets give a ~0.83–0.99 interval at 0.95 (D10); one labeller; handling time is a proxy.

---

## G. Security and reliability

| Topic | Summary | Status |
|---|---|---|
| Prompt injection | Ticket text only, no tools, constrained output, rules that only raise priority, delimiting, informational detection, human review, adversarial evaluation | `PROPOSED` |
| Unsafe rendering | Customer, LLM and policy text rendered as text in the workspace; `v-html` not allowed; component test with script-containing tickets | `DECIDED` rule (ADR 0010) |
| Backend exposure | Browser talks only to Nuxt server routes; backend key server-side | `OPEN` (D12) |
| Data privacy | Synthetic only | `DECIDED` |
| Human approval | Advisory analysis; no send action anywhere; approval record required; flagged drafts need explicit acknowledgement | `DECIDED` (ADR 0002); workspace details `PROPOSED` |
| Approval state | In memory until Milestone 7; approver identity without auth `OPEN` (D16) | `DECIDED` (ADR 0009) |
| Deployment access | No auth locally; API key, rate limiting, spend limit before public deployment | `DECIDED` (D7) |
| Logging | No ticket bodies, emails or secrets by default | `DECIDED` principle |

---

## H. Implementation roadmap

| # | Milestone | Backend | Workspace |
|---|---|---|---|
| 0 | Product discovery and requirements | Specification | Specification |
| 1 | Foundation | uv, request model, analyze validation, health | Nuxt + TS + Tailwind, layout shell, API integration |
| 2 | Ticket analysis | LLM interpretation, inbox endpoints, providers, evaluation foundation, model selection | Inbox, ticket view, interpretation panel |
| 3 | Business context | Mocks, facts, policies, rules R1–R7, warnings | Facts, unknowns, policies, final priority, warnings |
| 4 | Copilot | Next-action table, drafts, fact check | Next action, draft editing |
| 5 | Human approval | Approve/reject, approval rule, approver identity | Approval workflow |
| 6 | AI evaluation and reliability | Full evaluation, failure hardening | Error and degraded states |
| 7 | Persistence and observability | PostgreSQL, audit trail, logs, metrics | Audit history |
| 8 | Finalization | Docker, access controls | Accessibility, end-to-end tests, polish, study |

Milestone names `DECIDED`; exit criteria `PROPOSED`. Each milestone's contracts are approved before its views are built.

**First implementation task** (`PROPOSED`; depends only on D17): in `backend/`, initialise the uv project; configure Ruff and Pytest; create the `AnalyzeTicketRequest` Pydantic model; write parametrised validation tests. Done when `uv run ruff check` and `uv run pytest` pass. The Nuxt project follows once D12, D13 and D15 are decided.

---

## I. Open questions and risks

### I.1 Decisions register

| # | Decision | Status |
|---|---|---|
| D1 | Refined taxonomy, rules, next-action table, entities, thresholds | `OPEN` |
| D2 | Deterministic next-action table | `DECIDED` |
| D3 | In-process mocks | `DECIDED` |
| D4 | Replay provider | `DECIDED` |
| D5 | Two-model selection | Process `DECIDED`; candidates and cost ceiling `OPEN` |
| D6 | In-memory approval state until Milestone 7 | `DECIDED` |
| D7 | Deployment access controls | `DECIDED` |
| D8 | Agent UI | `DECIDED`, superseded by ADR 0010 |
| D9 | Configurable thresholds | Policy `DECIDED`; values with D1 |
| D10 | Urgent test sample size | `OPEN` (recommend 80) |
| D11 | Inbox ticket storage before persistence | `OPEN` (recommend in-memory, seeded) |
| D12 | Frontend–backend integration | `OPEN` (recommend Nuxt proxy + generated types) |
| D13 | Nuxt UI | `OPEN` (recommend confirm) |
| D14 | One message or thread per ticket | `OPEN` (recommend one message) |
| D15 | Frontend tooling and accessibility target | `OPEN` (recommend pnpm, Vitest, Playwright, WCAG 2.2 AA) |
| D16 | Approver identity without auth | `OPEN` (recommend fixed synthetic agent list) |
| D17 | Repository layout | `OPEN` (recommend `backend/` + `frontend/`) |

### I.2 Gaps

| Gap | Needed by |
|---|---|
| Inbox endpoint contract | Milestone 2 |
| Draft and draft-decision contracts | Milestones 4 and 5 |
| Prompt design document | Milestone 2 |
| Labelling guidelines | Milestone 2 |
| R6 threat phrase list | Milestone 3 (part of D1) |
| Policy documents | Milestone 3 |
| Workspace visual design (wireframes) | Milestone 2 |
| Observability specification | Milestone 7 |
| `.env.example`, LICENSE, CI | Milestone 1 / before publishing |

### I.3 Contradictions

No contradictions were found between the source documents for this revision. Earlier contradictions C1–C9 remain resolved. The frontend decision changed three earlier positions, each recorded explicitly rather than silently: ADR 0003's "no agent UI" consequence (superseded by ADR 0010), D8 (superseded), and `CLAUDE.md`'s "complex frontend" non-goal (now "frontend features beyond the agent workspace").

### I.4 Ambiguities

- **"Customer conversation"** in the workspace brief vs one message per ticket in every contract (D14).
- **Inbox** needs stored tickets; the persistence milestone is 7 (D11).
- **Approver identity** is required by the audit trail but there's no login locally (D16).
- **Nuxt UI** is "proposed" by the owner, not confirmed (D13).

### I.5 Risks

| Risk | Mitigation |
|---|---|
| Building two applications slows every milestone | Views follow contracts; each milestone's workspace scope is small |
| Frontend drifts from the API | Generated types (D12); contract-first rule |
| Business logic creeps into the workspace | Rule in `CLAUDE.md` and ADR 0010; review |
| XSS from ticket text | Text-only rendering; component test |
| R7 trade-off for stranded customers with unverifiable bookings | Separate recall reporting; `high` floor |
| Small evaluation samples | Two stages; confidence intervals; D10 |
| Specification keeps growing before code ships | Small first task, independent of all but D17 |
