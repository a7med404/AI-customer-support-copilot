# SupportPilot: project review package (revision 5)

Prepared 2026-12-06. Summarises the repository on branch `docs/milestone-0` (not yet merged into `main`). It adds no decisions of its own: every statement is traced to a source document.

> **Snapshot.** The escalation rules and next-action table below are the pre-D1 review versions. The current rules are in the [taxonomy](product/ticket-taxonomy.md), revised on 2026-12-09 ([ADR 0019](adr/0019-bounded-ai-priority-and-rule-precedence.md)).

**There is no application code.** The project is at the end of Milestone 0 (specification). Implementation starts only after the owner approves the specification.

## Status legend

| Label | Meaning |
|---|---|
| `DECIDED` | Settled by the project owner (in `CLAUDE.md`, explicit instructions, or decisions after the reviews), or recorded in an ADR with status *accepted* |
| `PROPOSED` | Written in a document or ADR with status *proposed*; awaiting the owner's approval |
| `OPEN` | Listed as open in the [decisions register](open-decisions.md) |
| `NOT IMPLEMENTED` | Applies to every runtime component: designed, not built |

## What changed in revision 5

| Area | Change | Where |
|---|---|---|
| Milestone 1 | D12 (Nuxt server proxy + generated types) and D15 (pnpm, ESLint, Vitest, Playwright, WCAG 2.2 AA) decided; the Nuxt foundation no longer waits for D13 (Tailwind only until Nuxt UI is confirmed); the submission page's display before AI analysis is defined; an ordered Milestone 1 task list starts with the first implementation task | Roadmap, decisions register, ADR 0010, `CLAUDE.md` |
| API contract | One **flat** request body everywhere (contract, Pydantic model, form, evaluation cases, inbox create); a defined `validation_error` body with per-field messages; a defined Milestone 1 response; an example for the service-unavailable case | `tickets-analyze.md`, `api/README.md`, evaluation |
| Next-action enum | All nine actions, including `check_booking_manually`, listed in the contract with workspace labels; a test fails on a missing label; service-unavailable test cases NA-17 to NA-20 plus integration and workspace tests | Contract, taxonomy, roadmap |
| Draft terminology | "Ready to send" removed. Approved means approved inside SupportPilot; no send endpoint, field, status or button | Draft lifecycle, ADRs 0002, 0009, 0011 (terminology notes), security, glossary, `CLAUDE.md` |

## Source documents

| Document | Role |
|---|---|
| `CLAUDE.md` | Owner's project instructions: stack, principles, layers and ownership, milestones, scope |
| `docs/product/brief.md` | Problem, users, workflows, constraints, success metrics |
| `docs/product/mvp-scope.md` | User stories, analyze requirements, workspace requirements, non-functional requirements |
| `docs/product/ticket-taxonomy.md` | Labels, entities, priorities, escalation rules, next-action enum and table, test cases |
| `docs/product/data-and-privacy.md` | Synthetic-data boundaries |
| `docs/api/README.md` | Contract index, health contract, frontend integration, inbox and draft outlines |
| `docs/api/tickets-analyze.md` | Contract for `POST /api/v1/tickets/analyze`, enums and display labels |
| `docs/architecture/overview.md` | System context, repository layout, backend and frontend rules, request flow |
| `docs/architecture/grounding.md` | How verified facts, policies and the LLM interact |
| `docs/architecture/draft-lifecycle.md` | Draft states, versions and decisions |
| `docs/security.md` | Threats, prompt injection, validation, approval, deployment access control |
| `docs/evaluation.md` | Two-stage evaluation, datasets, metrics, limits |
| `docs/roadmap.md` | Milestones 0–7, exit criteria, Milestone 1 task order, first task |
| `docs/open-decisions.md` | Decisions register D1–D18 |
| `docs/adr/0001`–`0011` | Architecture decision records |
| `docs/glossary.md`, `README.md`, `CONTRIBUTING.md` | Terms, entry point, contribution rules |

---

## A. Project overview

### A.1 What SupportPilot is — `DECIDED`

A full-stack AI copilot for customer support agents at **ParkFly**, a fictional airport parking marketplace. Agents work in a focused Nuxt.js + TypeScript workspace backed by a FastAPI service; Swagger is a developer tool. SupportPilot analyses tickets, looks up verified business information, retrieves policy, recommends a next action and drafts replies; a human agent approves every reply inside SupportPilot. It has no sending capability. Synthetic data only; publishable portfolio project.

### A.2 Users — `DECIDED`

Primary: support agent. Secondary: team lead, operations manager. A simulated team of 10–20 agents, English only for the MVP.

### A.3 Problems — `DECIDED`

Slow ticket investigation; repetitive response writing; inconsistent prioritisation.

### A.4 MVP scope — `DECIDED`

Ticket ingestion, classification, sentiment, priority, entity extraction, summarisation, mock booking and payment lookup, policy retrieval, next-action recommendation, response drafts, human approval, AI observability, and a usable agent workspace: ticket submission, inbox and list, ticket details and conversation, AI analysis, verified facts, policies, next action, suggested response with editing, approval and rejection.

### A.5 Non-goals — `DECIDED`

Dashboards, complex administration, unnecessary functionality; any sending capability; real helpdesk integrations; autonomous refunds, cancellations or booking changes; languages other than English; real data or systems; multi-agent orchestration, fine-tuning, distributed architecture; React; authentication for local use (required before public deployment).

### A.6 Success metrics — targets `DECIDED` as hypotheses; none measured

Handling time −20%; category macro-F1 ≥ 0.85; urgent recall ≥ 0.95; drafts accepted as-is or with minor edits ≥ 70%; 0 unsupported business facts; 100% of approved drafts approved by a human.

---

## B. Product specification

### B.1 Workflows

| Workflow | Trigger | Outcome |
|---|---|---|
| W1 Investigate | Agent submits a ticket or opens one from the inbox | Analysis with AI interpretation, verified facts, unknowns, policies, final priority and next action, each in a labelled area |
| W2 Draft | Agent asks for a draft | Cited draft; agent optionally edits, then approves or rejects inside SupportPilot |
| W3 Prioritise | Ticket analysed | Rules driven by verified facts raise priority; sentiment doesn't change it |

### B.2 Agent workspace — scope `DECIDED`; details `PROPOSED`

| Requirement | Milestone |
|---|---|
| Layout with backend status and replay-mode banner; submission page (see B.7) | 1 |
| Inbox, ticket view, AI analysis panel | 2 |
| Verified facts with unknowns, policies, final priority with rules, next action (labelled), warnings | 3 |
| Draft with citations and flags, editing as versions, approve and reject with confirmation; no send action | 4 |
| Version and approval history | 6 |
| Accessibility (WCAG 2.2 AA), UX polish | 7 |

Rules: no business rules in the workspace; text-only rendering of customer, LLM and policy text; contract before view; approval enforced by the backend; generated API types; enum display mappings tested for completeness.

### B.3 Ticket taxonomy — `PROPOSED` (D1)

9 categories, 28 subcategories, 9 intents, 4 sentiments, 4 priorities.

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

Blocking subcategories: `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. Canonical entities (AI interpretation): `booking_reference`, `airport`, `car_park`, `flight_time`, `flight_number`, `licence_plate`, `dates[]`, `amounts[]`.

### B.4 Escalation rules — `PROPOSED` (D1)

| Rule | Condition | Raises to |
|---|---|---|
| R1 | Blocking subcategory; booking verified and confirmed; within 3 h before start to 3 h after end | `urgent` |
| R2 | `vehicle_theft` | `urgent` |
| R3 | `booking`/`cancellation`; confirmed booking starting within 48 h | `high` |
| R4 | More than one successful charge in verified payments | `high` |
| R5 | `vehicle_damage` or `vehicle_break_in` | `high` |
| R6 | Legal or chargeback threat phrase | `high` |
| R7 | Blocking subcategory and booking not verified | `high` |

### B.5 Next actions — mechanism `DECIDED` (D2); rows and labels `PROPOSED` (D1)

**Canonical enum (9 values), with workspace labels from the API contract:**

| Value | Workspace label |
|---|---|
| `no_action_needed` | No action needed |
| `escalate_to_team_lead` | Escalate to team lead |
| `forward_to_claims` | Forward to claims |
| `request_booking_reference` | Ask for booking reference |
| `check_booking_manually` | Check booking manually |
| `contact_car_park_operator` | Contact car park operator |
| `forward_to_finance` | Forward to finance |
| `request_more_details` | Ask for more details |
| `reply_with_information` | Reply with information |

**Ordered table** (first match wins; missing reference = `not_looked_up`/`not_found`; service down = `unavailable`):

| # | Condition | Action |
|---|---|---|
| 1 | `spam` or `feedback` | `no_action_needed` |
| 2 | R6 fired | `escalate_to_team_lead` |
| 3 | `vehicle_damage`, `vehicle_break_in`, `vehicle_theft` | `forward_to_claims` |
| 4 | Blocking subcategory, missing reference | `request_booking_reference` |
| 5 | Blocking subcategory, service down | `check_booking_manually` (refinement awaiting D1) |
| 6 | Blocking subcategory, verified | `contact_car_park_operator` |
| 7 | `lost_property` | `contact_car_park_operator` |
| 8 | Booking-related category, missing reference | `request_booking_reference` |
| 9 | Booking-related category, service down | `check_booking_manually` |
| 10 | `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute`, `extra_charge_on_return` | `forward_to_finance` |
| 11 | `unclassifiable` | `request_more_details` |
| 12 | Anything else | `reply_with_information` |

Every action the table returns is in the enum, and every enum value is returned by some row. The owner's rule (blocked + unverified booking → `request_booking_reference` before operator contact) is row 4.

**Service-unavailable tests:** NA-04 (`entry_refused`), NA-13 (`refund_status`), NA-17 (`vehicle_not_ready`), NA-18 (`double_charge`), NA-19 (`cancel_request`) → `check_booking_manually`; NA-20 (`lost_property`) → `contact_car_park_operator`. Plus a backend integration test with the booking service timing out (expects Example 3 of the contract) and a workspace component test rendering it.

### B.6 Draft lifecycle — `PROPOSED` (D18, ADR 0011)

`generated → edited (optional, repeatable) → approved | rejected`; terminal decisions.

| Element | Representation |
|---|---|
| Original draft | Version 1, `origin: generated`, with citations, fact check, model and prompt version |
| Edited version | Version n > 1, `origin: agent_edit`; fact check re-run |
| Decision | `outcome`, `version`, `decided_by`, `decided_at`, `acknowledged_flags` (required to approve a flagged version), `rejection_reason` (fixed list + note) |
| Approved | Approved inside SupportPilot. No send endpoint, field, status or button |

### B.7 Ticket submission page (Milestone 1) — `PROPOSED`

Form fields map 1:1 to the flat analyze request. On success: confirmation that the ticket passed validation, the `analysis_id`, the submitted ticket, and a notice that AI analysis isn't available yet. On `422`: each `fields[]` message next to its field. On other errors or an unreachable backend: the error, with the form contents kept.

---

## C. Technical architecture — `NOT IMPLEMENTED`

### C.1 Diagram — shape `DECIDED`, names `PROPOSED`

```mermaid
flowchart LR
    agent([Support agent])
    subgraph web[apps/web: Nuxt.js + TypeScript]
        ui[Pages and components]
        server[Server routes: proxy to /api/v1, D12]
    end
    subgraph api[apps/api: one FastAPI process]
        routes[REST API /api/v1 + Swagger]
        app[Application: analyze_ticket, drafts, approvals]
        dom[Domain: models, taxonomy, rules,<br/>next-action table, ports]
        ai[AI: OpenAI and replay providers,<br/>prompts, telemetry]
        int[Integrations: mock services, policy search,<br/>in-memory stores]
        eval[Evaluation: baseline, runner]
    end
    openai[(OpenAI API)]
    data[(data/: synthetic records, policies,<br/>recordings, evaluation sets)]

    agent --> ui --> server --> routes --> app --> dom
    app -. ports .-> ai
    app -. ports .-> int
    ai --> openai
    ai --> data
    int --> data
    eval --> app
```

### C.2 Ownership — `DECIDED`

| Application | Owns |
|---|---|
| `apps/api` | Business rules, AI orchestration, verified facts, approval validation |
| `apps/web` | Presentation, user interactions, API communication. No business rules, none duplicated in TypeScript |

### C.3 Frontend integration — `DECIDED` (D12)

The browser calls the Nuxt app at `/api/v1/...`; a Nuxt server route forwards to the backend unchanged. Backend URL and any key are server-only configuration. TypeScript types for requests, responses, errors and enums are generated from the backend's OpenAPI schema with `openapi-typescript`; a script regenerates them and a check fails when they're stale.

### C.4 Components

| Component | Status |
|---|---|
| Agent workspace | `DECIDED` (ADR 0010) |
| API layer, fixed pipeline with one LLM call on ticket text only | `DECIDED` (ADR 0003, 0004, 0007) |
| Rules and next-action table as pure functions | Mechanism `DECIDED`; content `PROPOSED` (D1) |
| OpenAI and replay providers | `DECIDED` (ADR 0004, 0005, 0008) |
| In-process mock services; document-based policy retrieval | `DECIDED`; ranking `PROPOSED` |
| Ticket store for the inbox before persistence | `OPEN` (D11) |
| Draft store in memory until Milestone 6 | `DECIDED` (ADR 0009); lifecycle `PROPOSED` (ADR 0011) |

### C.5 Technology stack

| Choice | Status |
|---|---|
| Backend: Python 3.12+, FastAPI, Pydantic, OpenAI SDK behind a provider abstraction, Pytest, Ruff, uv | `DECIDED` |
| Frontend: Nuxt.js, TypeScript, Tailwind CSS | `DECIDED` |
| Frontend tooling: pnpm, ESLint (Nuxt module), Vitest + `@nuxt/test-utils`, Playwright; WCAG 2.2 AA | `DECIDED` (D15) |
| Nuxt UI | `OPEN` (D13); not needed for Milestone 1 |
| Excluded: LangChain, LangGraph, vector databases, microservices, Kubernetes, message brokers, React | `DECIDED` |
| PostgreSQL from Milestone 6 | `DECIDED` |

### C.6 Repository layout — top level `DECIDED` (D17), inside the apps `PROPOSED`

```text
apps/api/    pyproject.toml, main.py, {core, tickets, interpretation, providers, investigation, bookings,
             payments, policies, evaluation}/,
             tests/ (one folder per feature, plus api/ for endpoint tests)
apps/web/    nuxt.config.ts, app/{app.vue, pages, components, composables, layouts, utils, assets}, server/,
             types/, tests/
evaluation/  datasets/, results/, reports/ (runtime data lives in its apps/api module)
scripts/     synthetic-data generation, recording refresh, API type generation
docs/        specification
docker-compose.yml (Milestone 7)
```

---

## D. API design — `PROPOSED`, `NOT IMPLEMENTED`

| Endpoint | Contract | Milestone |
|---|---|---|
| `GET /api/v1/health` | `PROPOSED`: `{status, version, llm_provider}` | 1 |
| `POST /api/v1/tickets/analyze` | `PROPOSED` | 1 → 3 |
| Inbox endpoints (create uses the same flat body) | Outline; needs D11, D14 | 2 |
| Draft endpoints (generate, get, save version) | Outline; needs D18 | 4 |
| Draft decision endpoint (approve a version / reject) | Outline; needs D16, D18 | 4 |

No send endpoint exists.

### D.1 Request — one flat structure everywhere

Fields at the top level, no wrapper: `external_id` (optional), `channel` (`email`/`web_form`/`chat`), `subject` (optional, ≤ 200), `body` (1–5,000, rejected if longer), `customer_email`, `received_at` (ISO 8601 with offset), `booking_reference` (optional, `PF-\d{5}`). Pydantic model `AnalyzeTicketRequest`, `extra="forbid"`, enums declared so they appear in OpenAPI and the generated types.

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

### D.2 Response sections

`interpretation` (`llm`), `verified_facts` (`business_api`; statuses `verified`/`not_found`/`not_looked_up`/`unavailable`; `unknowns`), `policies` (`policy_retrieval`), `decision` (`rules`: final priority, AI suggestion, rules fired, next action from the 9-value enum), plus `analysis_id`, `external_id`, `advisory: true`, `warnings` (`{code, message}`), `meta`. Sections not yet delivered are absent, not `null`.

| Section | Milestone |
|---|---|
| Validation, `analysis_id`, `external_id`, `advisory`, `meta.latency_ms.total` | 1 |
| `interpretation`, LLM `meta` fields | 2 |
| `verified_facts`, `policies`, `decision`, `warnings`, `meta.rules_version` | 3 |

Milestone 1 response:

```json
{
  "analysis_id": "6f1c2a9e-3b7d-4c51-9a8e-2d4f0b7c1e55",
  "external_id": "T-10293",
  "advisory": true,
  "meta": { "latency_ms": { "total": 4 } }
}
```

### D.3 Full example response (Milestone 3 onwards; illustrative, nothing has produced it)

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

The contract also has Example 2 (no booking reference → `request_booking_reference`) and Example 3 (booking service unavailable → facts `unavailable`, warning, R7, `check_booking_manually`).

### D.4 Errors

One shape: `{ "error": { "code", "message", "request_id" } }`; validation errors add `fields: [{ "field", "message" }]` using the flat request field names. Codes: `422 validation_error`, `422 no_replay_recording`, `503 llm_unavailable`, `502 llm_invalid_output`, `500 internal_error`.

---

## E. AI engineering design — `NOT IMPLEMENTED`

| Topic | Design | Status |
|---|---|---|
| LLM role | One structured call on ticket text only; no tools, no business data | `DECIDED` |
| Decisions | Priority and next action computed by backend code from AI labels and verified facts | `DECIDED` |
| Structured output | Pydantic schema; re-validation; enum checks; entity normalisation; one corrective retry, then `502` | `PROPOSED` |
| Prompts | Stored separately and versioned (`DECIDED`); structure, examples, sampling unspecified | Partly `DECIDED` |
| Business context | Request reference first, then extracted; email comparison; failures → `unavailable` | `PROPOSED` |
| Policy retrieval | Documents in `apps/api/policies/data/`, category filter, lexical ranking, top 3 | Source `DECIDED`; method `PROPOSED` |
| Grounding | Separate types; facts only in `verified_facts`; claims reported as claims; draft fact check on every version | `DECIDED` principles |
| Providers | OpenAI and replay implementations; telemetry per call; two-model selection | `DECIDED`; candidates and ceiling `OPEN` (D5) |

---

## F. Evaluation and quality — `PROPOSED`

| Stage | Milestone | Contents | Claims |
|---|---|---|---|
| Foundation | 2 (extended in 3) | 90-ticket development set; keyword baseline first; runner; version tracking | Direction only |
| Full | 5 | 400 tickets (240 held out), 40 adversarial, 60 draft cases; calibration; confidence intervals; draft acceptance and handling-time study in the workspace; end-to-end tests | Against targets |

Test cases use the flat analyze request as `request`. Key targets: category macro-F1 ≥ 0.85; urgent recall ≥ 0.95 with CI; booking reference recall ≥ 0.98; fact status and rules-fired accuracy 100%; adversarial pass 100%; p95 latency ≤ 8 s; 0 unsupported facts in drafts; 100% of approved drafts with a human approval record; draft acceptance ≥ 70% (from stored versions); handling time −20%.

Limits: synthetic data is cleaner than real data; the foundation set is small; 40 urgent test tickets give a ~0.83–0.99 interval at 0.95 (D10); one labeller; handling time is a proxy.

---

## G. Security and reliability

| Topic | Summary | Status |
|---|---|---|
| Prompt injection | Ticket text only, no tools, constrained output, rules only raise priority, delimiting, detection, human review, adversarial evaluation | `PROPOSED` |
| Unsafe rendering | Text-only rendering; no `v-html` for customer, LLM or policy text | `DECIDED` rule |
| Backend exposure | Browser talks only to the Nuxt server proxy; backend URL and key server-only | `DECIDED` (D12) |
| Approval bypass via the frontend | Approval validated only in the backend; tested by calling the endpoint directly | `DECIDED` ownership; tests `PROPOSED` |
| No sending | No send endpoint, field, status or button | `DECIDED` (ADR 0002) |
| Data privacy | Synthetic only | `DECIDED` |
| Deployment access | No auth locally; API key, rate limiting, spend limit before public deployment | `DECIDED` (D7) |

---

## H. Implementation roadmap

Milestone names and scope `DECIDED` by the owner; exit criteria `PROPOSED`.

| # | Milestone | Backend (`apps/api`) | Workspace (`apps/web`) |
|---|---|---|---|
| 0 | Product discovery and requirements | Specification | Specification |
| 1 | Foundation | uv, analyze request validation, Milestone 1 response, health | Nuxt + TS + Tailwind (pnpm, ESLint, Vitest), proxy and generated types, layout, submission page |
| 2 | LLM ticket analysis | Interpretation, providers, inbox endpoints, evaluation foundation, model selection | Inbox, ticket view, analysis panel |
| 3 | Business context and policy retrieval | Mocks, facts, policies, rules, next-action table, warnings | Facts, policies, priority, next action (labelled), warnings |
| 4 | Response generation and human approval | Drafts with versions, fact check, approval validation | Draft editing, approval, rejection |
| 5 | AI evaluation and reliability | Full evaluation, hardening, business impact | Playwright end-to-end tests |
| 6 | Persistence and observability | PostgreSQL, audit trail, logs, metrics | History display |
| 7 | Deployment, accessibility, UX polish, portfolio | Docker, access controls | WCAG 2.2 AA, polish, presentation |

Placements not named in the owner's list, proposed: the inbox in Milestone 2 and the next action in Milestone 3.

**Milestone 1 task order** (`PROPOSED`): (1) backend request model and tests; (2) backend app, analyze endpoint, error shape, health, configuration; (3) Nuxt project with pnpm, ESLint, type check, Vitest; (4) proxy route, generated types, staleness check; (5) layout with backend status; (6) submission page and tests; (7) commands documented.

**First implementation task** (Milestone 1, task 1; independent of open decisions): in `apps/api/`, initialise the uv project; configure Ruff and Pytest; create `AnalyzeTicketRequest` with the seven flat fields, `extra="forbid"` and `channel` as an enum; write parametrised validation tests. Done when `uv run ruff check` and `uv run pytest` pass.

---

## I. Open questions and risks

### I.1 Decisions register

| # | Decision | Status |
|---|---|---|
| D1 | Refined taxonomy, rules, next-action table (incl. outage refinement), entities, thresholds | `OPEN` |
| D2 | Deterministic next-action table | `DECIDED` |
| D3 | In-process mocks | `DECIDED` |
| D4 | Replay provider | `DECIDED` |
| D5 | Model selection | Process `DECIDED`; candidates and cost ceiling `OPEN` until model evaluation |
| D6 | In-memory approval state until Milestone 6 | `DECIDED` |
| D7 | Deployment access controls | `DECIDED` |
| D8 | Agent UI | `DECIDED`, superseded by ADR 0010 |
| D9 | Configurable thresholds | Policy `DECIDED`; values with D1 |
| D10 | Urgent test sample size | `OPEN` (recommend 80) |
| D11 | Inbox ticket storage before persistence | `OPEN` (recommend in-memory, seeded) |
| D12 | Frontend–backend integration | `DECIDED`: Nuxt proxy + generated types |
| D13 | Nuxt UI | `OPEN` (recommend confirm); not blocking Milestone 1 |
| D14 | One message or thread per ticket | `OPEN` (recommend one message) |
| D15 | Frontend tooling and accessibility | `DECIDED`: pnpm, ESLint, Vitest, Playwright, WCAG 2.2 AA |
| D16 | Approver identity without auth | `OPEN` (recommend fixed synthetic agent list) |
| D17 | Repository layout | `DECIDED` (owner's monorepo structure) |
| D18 | Draft lifecycle and representation | `OPEN` (recommend approve) |

### I.2 Gaps

| Gap | Needed by |
|---|---|
| Inbox endpoint contract | Milestone 2 |
| Draft and decision contracts | Milestone 4 |
| Prompt design document | Milestone 2 |
| Labelling guidelines | Milestone 2 |
| R6 threat phrase list | Milestone 3 (part of D1) |
| Policy documents | Milestone 3 |
| Workspace wireframes | Milestone 1 (submission page) |
| Observability specification | Milestone 6 |
| `.env.example`, LICENSE, CI | Milestone 1 / before publishing |

### I.3 Contradictions

No contradictions were found between the source documents for this revision. Checked: request shape (contract field table, example, evaluation cases, inbox outline, frontend integration); next-action enum (taxonomy actions, table rows, contract enum: 9 values each, identical); draft terminology (no "ready to send" outside revision notes); D12/D15 status across register, ADR 0010, roadmap, overview, security and `CLAUDE.md`; milestone numbers; links, anchors and JSON examples.

### I.4 Ambiguities

- "Ticket details and conversation" vs one message per ticket (D14).
- The inbox needs stored tickets before Milestone 6 (D11).
- Approver identity without login (D16).
- Inbox (Milestone 2) and next action (Milestone 3) placements aren't named in the owner's milestone list.
- The brief's metric "human approval before sending" keeps the owner's wording although SupportPilot sends nothing; it's measured as "approved drafts with a human approval record".

### I.5 Risks

| Risk | Mitigation |
|---|---|
| Two applications slow every milestone | Contract-first; small workspace scope per milestone |
| Business logic duplicated in TypeScript | Ownership rule; backend-only enforcement |
| Frontend drifts from the API | Generated types with staleness check |
| Enum added without a workspace label | Completeness test over the generated enum |
| XSS from ticket text | Text-only rendering; component test |
| R7 trade-off for stranded customers with unverifiable bookings | Separate recall reporting; `high` floor |
| Small evaluation samples | Two stages; confidence intervals; D10 |
| Specification keeps growing before code ships | Small first task independent of open decisions |
