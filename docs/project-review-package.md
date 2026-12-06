# SupportPilot: project review package (revision 4)

Prepared 2026-12-06. Summarises the repository on branch `docs/milestone-0` (not yet merged into `main`). It adds no decisions of its own: every statement is traced to a source document.

**There is no application code.** The project is at the end of Milestone 0 (specification). Implementation starts only after the owner approves the specification.

## Status legend

| Label | Meaning |
|---|---|
| `DECIDED` | Settled by the project owner (in `CLAUDE.md`, explicit instructions, or decisions after the reviews), or recorded in an ADR with status *accepted* |
| `PROPOSED` | Written in a document or ADR with status *proposed*; awaiting the owner's approval |
| `OPEN` | Listed as open in the [decisions register](open-decisions.md) |
| `NOT IMPLEMENTED` | Applies to every runtime component: designed, not built |

## What changed in revision 4

| Area | Change | Where |
|---|---|---|
| Repository | Monorepo with `apps/api/` (FastAPI), `apps/web/` (Nuxt), `data/`, `docs/`, `scripts/`; backend owns business rules, AI orchestration, verified facts and approval validation; frontend owns presentation, interactions and API communication (D17 decided) | ADR 0010, overview, `CLAUDE.md` |
| Roadmap | Eight milestones (0–7) as set by the owner; drafts and approval together in Milestone 4; end-to-end tests in Milestone 5; accessibility and polish in Milestone 7; ticket submission page in Milestone 1 | Roadmap, `CLAUDE.md` §14 |
| Draft lifecycle | `generated → edited (optional) → approved | rejected`, with append-only versions, fact check on every edit, approval of a named version, rejection reasons, no sending (D18, proposed) | ADR 0011, draft lifecycle |
| Next-action table | Confirmed that blocked customers with an unverified booking get `request_booking_reference` (row 4) before any operator-contact row; test cases NA-01 to NA-16 added | Taxonomy |
| API | Draft endpoints outlined; next action delivered in Milestone 3 | `docs/api/README.md` |

Note on the next-action review finding: the review said the generic `arrival_access` row matched before the unverified-booking rule. In the current table (and in revision 2's), the unverified-booking row already comes first. Test cases NA-01 to NA-06 now make this explicit.

## Source documents

| Document | Role |
|---|---|
| `CLAUDE.md` | Owner's project instructions: stack, principles, layers and ownership, milestones, scope |
| `docs/product/brief.md` | Problem, users, workflows, constraints, success metrics |
| `docs/product/mvp-scope.md` | User stories, analyze requirements, workspace requirements, non-functional requirements |
| `docs/product/ticket-taxonomy.md` | Labels, entities, priorities, escalation rules, next-action table, test cases |
| `docs/product/data-and-privacy.md` | Synthetic-data boundaries |
| `docs/api/README.md` | Contract index, health contract, inbox and draft outlines |
| `docs/api/tickets-analyze.md` | Contract for `POST /api/v1/tickets/analyze` |
| `docs/architecture/overview.md` | System context, repository layout, backend and frontend rules, request flow |
| `docs/architecture/grounding.md` | How verified facts, policies and the LLM interact; trust levels in the workspace |
| `docs/architecture/draft-lifecycle.md` | Draft states, versions and decisions |
| `docs/security.md` | Threats, prompt injection, validation, approval, deployment access control |
| `docs/evaluation.md` | Two-stage evaluation, datasets, metrics, limits |
| `docs/roadmap.md` | Milestones 0–7, exit criteria, first task |
| `docs/open-decisions.md` | Decisions register D1–D18 |
| `docs/adr/0001`–`0011` | Architecture decision records |
| `docs/glossary.md`, `README.md`, `CONTRIBUTING.md` | Terms, entry point, contribution rules |

---

## A. Project overview

### A.1 What SupportPilot is — `DECIDED`

A full-stack AI copilot for customer support agents at **ParkFly**, a fictional airport parking marketplace. Agents work in a focused Nuxt.js + TypeScript workspace backed by a FastAPI service; Swagger is a developer tool. SupportPilot analyses tickets, looks up verified business information, retrieves policy, recommends a next action and drafts replies; a human agent approves every reply. An independent, publishable portfolio project: synthetic data only, fictional policies, no real systems.

### A.2 Users — `DECIDED`

Primary: support agent. Secondary: team lead, operations manager. A simulated in-house team of 10–20 agents, English only for the MVP. The MVP serves the individual agent's workflow.

### A.3 Problems — `DECIDED`

Slow ticket investigation; repetitive response writing; inconsistent prioritisation. Goal: reduce handling time while keeping factual accuracy and human control.

### A.4 MVP scope — `DECIDED`

Ticket ingestion, classification, sentiment, priority, entity extraction, summarisation, mock booking and payment lookup, policy retrieval, next-action recommendation, response drafts, human approval, AI observability, and a usable agent workspace: ticket submission, inbox and list, ticket details and conversation, AI summary/classification/sentiment/priority, verified booking and payment information, policies, next action, suggested response with editing, approval and rejection.

### A.5 Non-goals — `DECIDED`

Dashboards, complex administration, unnecessary functionality; real helpdesk integrations; autonomous communication, refunds, cancellations or booking changes; any sending capability; languages other than English; real data or systems; multi-agent orchestration, fine-tuning, distributed architecture; React; authentication for local use (required before public deployment).

### A.6 Success metrics — targets `DECIDED` as hypotheses; none measured

Handling time −20%; category macro-F1 ≥ 0.85; urgent recall ≥ 0.95; drafts accepted as-is or with minor edits ≥ 70%; 0 unsupported business facts; 100% human approval before ready to send.

---

## B. Product specification

### B.1 Workflows

| Workflow | Trigger | Outcome |
|---|---|---|
| W1 Investigate | Agent submits a ticket or opens one from the inbox | Analysis with AI interpretation, verified facts, unknowns, policies, final priority and next action, each in a labelled area |
| W2 Draft | Agent asks for a draft | Cited draft; agent optionally edits, then approves or rejects; nothing is sent |
| W3 Prioritise | Ticket analysed | Rules driven by verified facts raise priority; sentiment doesn't change it |

### B.2 Agent workspace — scope `DECIDED`; details `PROPOSED`

| Requirement | Milestone |
|---|---|
| Initial layout with backend status and replay-mode banner; ticket submission page with field-level errors and basic response display | 1 |
| Inbox, ticket view, AI analysis panel | 2 |
| Verified facts with unknowns, policies, final priority with rules, next action, warnings | 3 |
| Draft with citations and fact-check flags, editing as versions, approve and reject with confirmation, no send action | 4 |
| Version and approval history | 6 |
| Accessibility (proposed WCAG 2.2 AA), UX polish | 7 |

Rules: the workspace computes and duplicates no business rule; customer, LLM and policy text is rendered as text; no view before its API contract is approved; approval validation is enforced by the backend.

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

Blocking subcategories: `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. Canonical entities (AI interpretation, never facts): `booking_reference`, `airport`, `car_park`, `flight_time`, `flight_number`, `licence_plate`, `dates[]`, `amounts[]`.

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

Rules only raise priority; sentiment never sets it; only R1 and R2 reach `urgent`.

### B.5 Next-action decision table — mechanism `DECIDED` (D2); rows `PROPOSED` (D1)

First match wins. Missing reference = `not_looked_up` or `not_found`; service down = `unavailable`.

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

Owner's rule ("blocking `arrival_access`/`vehicle_return` + unverified booking → `request_booking_reference`, before generic operator contact") = row 4. Row 5 refines it for booking-service outages; if the owner prefers the literal rule, row 5 is dropped.

Selected test cases (all 16 in the taxonomy):

| ID | Case | Expected |
|---|---|---|
| NA-01 | `entry_refused`, booking `not_found` | Row 4 → `request_booking_reference` |
| NA-02 | `shuttle_not_arrived`, no reference | Row 4 → `request_booking_reference` |
| NA-04 | `entry_refused`, booking service down | Row 5 → `check_booking_manually` |
| NA-05 | `entry_refused`, booking verified | Row 6 → `contact_car_park_operator` |
| NA-08 | `lost_property` | Row 7 → `contact_car_park_operator` |
| NA-09 | `vehicle_theft` | Row 3 → `forward_to_claims` |
| NA-10 | `double_charge`, verified, two charges | Row 10 → `forward_to_finance` |
| NA-12 | `change_dates`, reference not found | Row 8 → `request_booking_reference` |

### B.6 Draft lifecycle — `PROPOSED` (D18, ADR 0011)

`generated → edited (optional, repeatable) → approved | rejected`; terminal decisions.

| Element | Representation |
|---|---|
| Original draft | Version 1, `origin: generated`, with citations, fact-check result, model and prompt version |
| Edited version | Version n > 1, `origin: agent_edit`, `created_by` agent; fact check re-run |
| Decision | `outcome` (approved/rejected), `version`, `decided_by`, `decided_at`, `acknowledged_flags` (required to approve a flagged version), `rejection_reason` (fixed list + note) |
| Ready to send | Derived from `status == approved`; no send field, endpoint or button |

---

## C. Technical architecture — `NOT IMPLEMENTED`

### C.1 Diagram — shape `DECIDED`, names `PROPOSED`

```mermaid
flowchart LR
    agent([Support agent])
    subgraph web[apps/web: Nuxt.js + TypeScript]
        ui[Pages and components]
        server[Server routes: API proxy, proposed D12]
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

### C.3 Components

| Component | Status |
|---|---|
| Agent workspace | `DECIDED` (ADR 0010) |
| Frontend–backend integration (proxy + generated types) | `OPEN` (D12) |
| API layer, fixed analysis pipeline with one LLM call on ticket text only | `DECIDED` (ADR 0003, 0004, 0007) |
| Rules and next-action table as pure functions | Mechanism `DECIDED`; content `PROPOSED` (D1) |
| OpenAI and replay providers | `DECIDED` (ADR 0004, 0005, 0008) |
| In-process mock services; document-based policy retrieval | `DECIDED`; ranking method `PROPOSED` |
| Ticket store for the inbox before persistence | `OPEN` (D11) |
| Draft store in memory until Milestone 6 | `DECIDED` (ADR 0009); lifecycle `PROPOSED` (ADR 0011) |

### C.4 Data flow — `DECIDED`

Agent submits or opens a ticket → workspace calls the backend → validation → one LLM call (ticket text only) → validated interpretation → code looks up booking, payment, refund → policy retrieval → rules R1–R7 and next-action table → response with four labelled sections → workspace displays each in its own area.

### C.5 Technology stack

| Choice | Status |
|---|---|
| Backend: Python 3.12+, FastAPI, Pydantic, OpenAI SDK behind a provider abstraction, Pytest, Ruff, uv | `DECIDED` |
| Frontend: Nuxt.js, TypeScript, Tailwind CSS | `DECIDED` |
| Nuxt UI | `OPEN` (D13, proposed by owner) |
| Excluded: LangChain, LangGraph, vector databases, microservices, Kubernetes, message brokers, React | `DECIDED` |
| PostgreSQL from Milestone 6 | `DECIDED` |
| Frontend tooling and accessibility target | `OPEN` (D15) |

### C.6 Repository layout — top level `DECIDED` (D17), inside the apps `PROPOSED`

```text
apps/api/    pyproject.toml, src/supportpilot/{api/v1, application, domain, ai, integrations, evaluation},
             tests/{unit, integration, evaluation}
apps/web/    nuxt.config.ts, app.vue, pages/, components/, composables/, server/api/, types/, tests/
data/        business/, policies/, recordings/, evaluation/
scripts/     seeded synthetic-data generation, recording refresh
docs/        specification
docker-compose.yml (Milestone 7)
```

---

## D. API design — `PROPOSED`, `NOT IMPLEMENTED`

| Endpoint | Contract | Milestone |
|---|---|---|
| `GET /api/v1/health` | `PROPOSED`: `{status, version, llm_provider}` | 1 |
| `POST /api/v1/tickets/analyze` | `PROPOSED` | 1 → 3 |
| Inbox endpoints | Outline; needs D11, D14 | 2 |
| `POST /tickets/{id}/drafts`, `GET /drafts/{id}`, `POST /drafts/{id}/versions` | Outline; needs D18 | 4 |
| `POST /drafts/{id}/decision` | Outline; needs D16, D18 | 4 |

No send endpoint exists.

**Analyze request:** `external_id` (optional), `channel`, `subject` (≤ 200), `body` (1–5,000, rejected if longer), `customer_email`, `received_at` (with time zone), `booking_reference` (optional, `PF-\d{5}`); unknown fields rejected.

**Analyze response:** `interpretation` (`llm`), `verified_facts` (`business_api`; statuses `verified`/`not_found`/`not_looked_up`/`unavailable`; `unknowns`), `policies` (`policy_retrieval`), `decision` (`rules`: final priority, AI suggestion, rules fired, next action), plus `analysis_id`, `advisory: true`, `warnings`, `meta`.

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
| LLM role | One structured call on ticket text only; no tools, no business data | `DECIDED` |
| Decisions | Priority and next action computed by backend code from AI labels and verified facts | `DECIDED` |
| Structured output | Pydantic schema; re-validation; enum and subcategory checks; entity normalisation; one corrective retry, then `502` | `PROPOSED` |
| Prompts | Stored separately and versioned (`DECIDED`); structure, examples and sampling unspecified | Partly `DECIDED` |
| Business context | Request reference first, then extracted; email comparison; failures → `unavailable` | `PROPOSED` |
| Policy retrieval | Markdown documents in `data/policies/`, category filter, lexical ranking, top 3 | Source `DECIDED`; method `PROPOSED` |
| Grounding | Separate types; facts only in `verified_facts`; claims reported as claims; draft fact check on every version | `DECIDED` principles |
| Provider abstraction | OpenAI and replay implementations; telemetry per call; two-model selection | `DECIDED`; candidates and ceiling `OPEN` (D5) |
| Errors | 2 retries then `503`; business failures degrade; workspace never presents partial analysis as complete | `PROPOSED` |

---

## F. Evaluation and quality — `PROPOSED`

| Stage | Milestone | Contents | Claims |
|---|---|---|---|
| Foundation | 2 (extended in 3) | 90-ticket development set; keyword baseline first; runner; version tracking | Direction only |
| Full | 5 | 400 tickets (240 held out), 40 adversarial, 60 draft cases; calibration; confidence intervals; draft acceptance and handling-time study in the workspace; frontend and backend end-to-end tests | Against targets |

Key targets: category macro-F1 ≥ 0.85; urgent recall ≥ 0.95 with CI; booking reference recall ≥ 0.98; fact status and rules-fired accuracy 100%; adversarial pass 100%; p95 latency ≤ 8 s; 0 unsupported facts in drafts; 100% approval before ready to send; draft acceptance ≥ 70% (computed from stored versions); handling time −20%.

Limits: synthetic data is cleaner than real data; the foundation set is small; 40 urgent test tickets give a ~0.83–0.99 interval at 0.95 (D10); one labeller; handling time is a proxy.

---

## G. Security and reliability

| Topic | Summary | Status |
|---|---|---|
| Prompt injection | Ticket text only, no tools, constrained output, rules only raise priority, delimiting, detection, human review, adversarial evaluation | `PROPOSED` |
| Unsafe rendering | Text-only rendering in the workspace; no `v-html` for customer, LLM or policy text | `DECIDED` rule |
| Approval bypass via the frontend | Approval validation only in the backend; tested by calling the decision endpoint directly | `DECIDED` ownership; tests `PROPOSED` |
| Backend exposure | Browser talks only to Nuxt server routes | `OPEN` (D12) |
| Data privacy | Synthetic only | `DECIDED` |
| Human approval | No sending capability; approval of a named version; flagged versions need acknowledgement | `DECIDED` (ADR 0002); lifecycle `PROPOSED` (ADR 0011) |
| Deployment access | No auth locally; API key, rate limiting, spend limit before public deployment | `DECIDED` (D7) |

---

## H. Implementation roadmap

Milestone names and scope `DECIDED` by the owner; exit criteria `PROPOSED`.

| # | Milestone | Backend (`apps/api`) | Workspace (`apps/web`) |
|---|---|---|---|
| 0 | Product discovery and requirements | Specification | Specification |
| 1 | Foundation | uv, analyze request validation, health | Nuxt + TS + Tailwind, layout, ticket submission page, API connection, basic response display |
| 2 | LLM ticket analysis | LLM interpretation, providers, inbox endpoints, evaluation foundation, model selection | Inbox, ticket view, classification, summary, sentiment, priority |
| 3 | Business context and policy retrieval | Mocks, facts, policies, rules R1–R7, next-action table, warnings | Facts, unknowns, policies, final priority, next action, warnings |
| 4 | Response generation and human approval | Drafts with versions, fact check, approval validation | Draft editing, approval, rejection |
| 5 | AI evaluation and reliability | Full evaluation, failure hardening, business-impact measurement | Frontend and backend end-to-end tests |
| 6 | Persistence and observability | PostgreSQL, audit trail, logs, metrics | Version and approval history |
| 7 | Deployment, accessibility, UX polish, portfolio | Docker, access controls | Accessibility, polish, presentation |

Placements not named in the owner's list, proposed: the inbox in Milestone 2 and the next action in Milestone 3.

**First implementation task** (`PROPOSED`, independent of open decisions): in `apps/api/`, initialise the uv project; configure Ruff and Pytest; create the `AnalyzeTicketRequest` Pydantic model; write parametrised validation tests. Done when `uv run ruff check` and `uv run pytest` pass. The Nuxt project follows once D12, D13 and D15 are decided.

---

## I. Open questions and risks

### I.1 Decisions register

| # | Decision | Status |
|---|---|---|
| D1 | Refined taxonomy, rules, next-action table (incl. outage refinement), entities, thresholds | `OPEN` |
| D2 | Deterministic next-action table | `DECIDED` |
| D3 | In-process mocks | `DECIDED` |
| D4 | Replay provider | `DECIDED` |
| D5 | Two-model selection | Process `DECIDED`; candidates and cost ceiling `OPEN` |
| D6 | In-memory approval state until Milestone 6 | `DECIDED` |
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

No contradictions were found between the source documents for this revision. Changes to earlier positions are recorded explicitly: ADR 0003's "no agent UI" consequence superseded by ADR 0010; D8 superseded; ADR 0002's lifecycle refined by proposed ADR 0011; ADR 0009's milestone numbers updated with a revision note, decision unchanged.

### I.4 Ambiguities

- "Ticket details and conversation" vs one message per ticket in every contract (D14).
- The inbox needs stored tickets before Milestone 6 (D11).
- Approver identity without login (D16).
- Nuxt UI proposed, not confirmed (D13).
- Inbox (Milestone 2) and next action (Milestone 3) placements aren't named in the owner's milestone list.

### I.5 Risks

| Risk | Mitigation |
|---|---|
| Two applications slow every milestone | Contract-first; small workspace scope per milestone |
| Business logic duplicated in TypeScript | Ownership rule in `CLAUDE.md` and ADR 0010; backend-only enforcement |
| Frontend drifts from the API | Generated types (D12) |
| XSS from ticket text | Text-only rendering; component test |
| R7 trade-off for stranded customers with unverifiable bookings | Separate recall reporting; `high` floor |
| Small evaluation samples | Two stages; confidence intervals; D10 |
| Specification keeps growing before code ships | Small first task independent of open decisions |
