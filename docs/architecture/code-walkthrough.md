# Code walkthrough: follow one ticket

This page follows one request through the code, from the agent's click to the answer on screen: **"Analyse ticket"** on a stored ticket (`POST /api/v1/tickets/{ticket_id}/analysis`). Read it with the files open. Each step names the file, the function, what it does and why it's a separate step.

For the big picture first, see the [architecture overview](overview.md). For how trusted data and AI output are kept apart, see [grounding](grounding.md). Each step ends with **Tests:** links to the tests that cover it.

> **What's merged and what isn't yet.** Everything about the decision is the decision engine integrated into the analysis: committed on `feat/decision-api-integration`, **not yet merged into `develop`**. It appears in four places: step 2 (the handler's business services and policy library feed it; the response it returns includes it), step 3 (`record_analysis` runs the decision, and a failing decision stores nothing), step 6b, and step 7 (the `decision` part of the response and its row in the error table). The rest of steps 0–7 describes code already on `develop`. The "Recommended next step" panel in step 7 is uncommitted work on `feat/frontend-decision-display`. Remove this note once both branches are merged.

## The path at a glance

```
Browser (Nuxt page)                apps/web/app/pages/tickets/[id].vue
  → API helper                     apps/web/app/utils/tickets-api.ts
  → Nuxt server proxy              apps/web/server/api/v1/[...path].ts
  → FastAPI app                    apps/api/main.py
  → HTTP handler                   apps/api/tickets/router.py         analyze_stored_ticket
  → use case                       apps/api/tickets/use_cases.py      analyze_stored_ticket → record_analysis
  → AI analysis                    apps/api/interpretation/analyze.py analyze_ticket
  → provider (replay or OpenAI)    apps/api/providers/…               interpret
  → output validation              apps/api/interpretation/output_validation.py
  → investigation (no LLM)         apps/api/investigation/investigate.py investigate
      → booking, payment, refund   apps/api/bookings/…, apps/api/payments/…   (mock services)
      → policy search              apps/api/policies/…
  → decision (no LLM)              apps/api/decision/decide.py         decide
  → stored on the ticket           apps/api/tickets/models.py, tickets/store.py
  → response body                  apps/api/tickets/router.py         analysis_response → tickets/schemas.py
  → shown to the agent             apps/web/app/components/ticket/TicketWorkspace.vue
                                   (decision/DecisionPanel.vue, ticket/AnalysisPanel.vue, investigation/*.vue)
```

## 0. Before any request: startup

[`apps/api/main.py`](../../apps/api/main.py), `create_app`, is the only place that chooses implementations:

- **Settings:** [`core/config.py`](../../apps/api/core/config.py) reads the environment and `apps/api/.env`. It decides whether the provider is `replay` or `openai`.
- **Provider:** `build_interpretation_provider` creates the [replay provider](../../apps/api/providers/replay_provider.py) or the [OpenAI provider](../../apps/api/providers/openai_provider.py).
- **Business services and policies:** `build_business_services` loads the synthetic booking, payment and refund data, and `load_policy_library` the policy documents. Both are checked once, here: a broken file stops the app instead of failing a request.
- **Ticket store:** `build_ticket_store` creates the [in-memory store](../../apps/api/tickets/store.py) and fills it from [`tickets/data/seed-tickets.json`](../../apps/api/tickets/data/seed-tickets.json).
- **Errors and routes:** it registers the error handlers ([`core/http_errors.py`](../../apps/api/core/http_errors.py)) and the routes ([`tickets/router.py`](../../apps/api/tickets/router.py) and [`core/health.py`](../../apps/api/core/health.py)).

*Why here:* everything else depends on interfaces, not on concrete classes, so tests can pass a fake provider and an empty store to `create_app`. Replay mode is [ADR 0008](../adr/0008-replay-llm-provider.md); the in-memory store is [ADR 0013](../adr/0013-in-memory-ticket-store.md).

**Tests:** [`core/test_config.py`](../../apps/api/tests/core/test_config.py) (settings), [`api/test_health.py`](../../apps/api/tests/api/test_health.py), [`api/test_inbox_endpoints.py`](../../apps/api/tests/api/test_inbox_endpoints.py) (startup with the seed tickets).

## 1. The agent clicks "Analyse ticket"

[`apps/web/app/pages/tickets/[id].vue`](../../apps/web/app/pages/tickets/[id].vue): the button calls `analyze()`. That runs `ticketsApi.analyze` through `useApiAction` ([`composables/useApiAction.ts`](../../apps/web/app/composables/useApiAction.ts)), which tracks the pending and error state. When the call succeeds, the page reloads the ticket.

[`utils/tickets-api.ts`](../../apps/web/app/utils/tickets-api.ts) sends `POST /api/v1/tickets/{id}/analysis` to the workspace's own server, never straight to the backend.

[`server/api/v1/[...path].ts`](../../apps/web/server/api/v1/[...path].ts) proxies the request to FastAPI. The backend's address stays on the server. If the backend can't be reached, the proxy answers in the backend's error format, so the page handles one error format.

*Why a proxy:* the browser never needs to know where the backend runs, and it never needs cross-origin rules (decision [D12](../open-decisions.md#decided)).

**Tests:** [`pages/ticket-flow.test.ts`](../../apps/web/tests/pages/ticket-flow.test.ts) (the ticket page and its analysis), [`composables/use-api-action.test.ts`](../../apps/web/tests/composables/use-api-action.test.ts), [`unit/backend-url.test.ts`](../../apps/web/tests/unit/backend-url.test.ts) (the proxy's backend address), [`unit/api-errors.test.ts`](../../apps/web/tests/unit/api-errors.test.ts).

## 2. The HTTP handler

[`tickets/router.py`](../../apps/api/tickets/router.py), `analyze_stored_ticket`:

- FastAPI supplies four dependencies through `Depends`, so the handler creates none of them: the ticket store (`get_ticket_store`), the interpretation provider (`get_interpretation_provider`), the business services (`get_business_services`) and the policy library (`get_policy_library`).
- It calls the use case with the same name, `use_cases.analyze_stored_ticket`.
- It turns the result into the response body with `analysis_response`.

*Why so thin:* handlers only translate between HTTP and the use cases. They contain no business rules, so the rules can be tested without HTTP.

**Tests:** [`api/test_inbox_endpoints.py`](../../apps/api/tests/api/test_inbox_endpoints.py) (stored tickets and their analysis), [`api/test_analyze_endpoint.py`](../../apps/api/tests/api/test_analyze_endpoint.py) (the stateless endpoint).

## 3. The use case

[`tickets/use_cases.py`](../../apps/api/tickets/use_cases.py), `analyze_stored_ticket`:

1. `get_ticket` loads the ticket, or raises `TicketNotFoundError` (which becomes a 404).
2. `record_analysis` runs the AI analysis on **the ticket text only** (`ticket.submission.text`: subject and body); the customer's email and booking reference are never sent to the model. It then runs the investigation (step 6) with the interpretation the backend just produced, plus the submission's booking reference, email and arrival time, and finally the decision (step 6b) from both.
3. `ticket.with_analysis(...)` makes an updated copy of the ticket, investigation included, and `store.replace` stores it.

If the AI analysis or the decision fails, nothing is stored: the ticket keeps its status and any earlier analysis. A failing business service or policy library never fails the analysis (step 6).

`record_analysis` adds the bookkeeping the API contract needs: an analysis ID, the taxonomy version and the total latency. The store keeps tickets in memory, one message per ticket ([ADR 0013](../adr/0013-in-memory-ticket-store.md)).

**Tests:** [`tickets/test_ticket_use_cases.py`](../../apps/api/tests/tickets/test_ticket_use_cases.py), [`tickets/test_tickets_domain.py`](../../apps/api/tests/tickets/test_tickets_domain.py), [`tickets/test_ticket_store.py`](../../apps/api/tests/tickets/test_ticket_store.py).

## 4. The AI analysis

[`interpretation/analyze.py`](../../apps/api/interpretation/analyze.py), `analyze_ticket`, does three things:

1. **Asks the provider:** `provider.interpret(ticket)`. This is one model call ([ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md)), timed for `llm_latency_ms`.
2. **Checks the output again:** `parse_provider_output` in [`output_validation.py`](../../apps/api/interpretation/output_validation.py). Providers promise valid output, but a faulty one mustn't slip through. It raises `InvalidProviderOutputError` (502).
3. **Normalises:** `normalize_interpretation` converts entities to canonical formats, such as `PF-12345` or `14:30`. A malformed entity is dropped with a warning rather than failing the whole analysis.

What a provider must return, and what the cleaned result looks like, are defined in [`interpretation/models.py`](../../apps/api/interpretation/models.py): `RawInterpretation` before validation, `Interpretation` after.

*Why validate twice:* a valid JSON reply isn't necessarily a correct one. The use case checks the provider's output in application code, so no provider can bypass the contract.

**Tests:** [`interpretation/`](../../apps/api/tests/interpretation/): `test_analyze_ticket.py`, `test_provider_output_contract.py`, `test_entity_normalization.py`, `test_interpretation_schema.py`.

## 5. The provider

The interface is in [`interpretation/provider_interface.py`](../../apps/api/interpretation/provider_interface.py). It's one method, `interpret(ticket) -> ProviderResult`. Which implementation runs was decided at startup (step 0):

- **Replay** ([`providers/replay_provider.py`](../../apps/api/providers/replay_provider.py), [ADR 0008](../adr/0008-replay-llm-provider.md)) looks up a recorded answer by a hash of the ticket text and prompt version, using the files in [`providers/recordings/`](../../apps/api/providers/recordings/). An unknown ticket raises `NoReplayRecordingError` (422). It never makes up an answer.
- **OpenAI** ([`providers/openai_provider.py`](../../apps/api/providers/openai_provider.py)):
  1. builds the request from the versioned prompt ([`interpretation/prompts/`](../../apps/api/interpretation/prompts/)) plus the ticket rendered as JSON (`render_ticket`), so the customer's text can't pose as instructions;
  2. asks for a strict JSON-schema structured output;
  3. retries transient failures twice, and invalid output once with a correction;
  4. returns the model, token usage and estimated cost with the result.

*Why an interface:* the demo, the tests and the evaluation all run without paying for OpenAI, and the LLM vendor stays replaceable.

**Tests:** [`providers/test_replay_provider.py`](../../apps/api/tests/providers/test_replay_provider.py), [`providers/test_openai_provider.py`](../../apps/api/tests/providers/test_openai_provider.py) (retries, corrections, cost), [`providers/test_record.py`](../../apps/api/tests/providers/test_record.py), [`interpretation/test_prompts.py`](../../apps/api/tests/interpretation/test_prompts.py).

## 6. The investigation

[`investigation/investigate.py`](../../apps/api/investigation/investigate.py), `investigate`, runs right after the AI analysis, in the same request (decision [D19](../open-decisions.md#decided)). It makes no LLM call:

1. **Chooses the booking reference:** the agent's form field first, then the one the AI extracted (`rules.select_reference`). A reference is only a lookup key, never a fact.
2. **Looks up** the booking, then the payment and refunds for a verified booking, through the lookup interfaces (`BookingLookup`, `PaymentLookup`, `RefundLookup`). Each answer becomes a fact with its `source`, `status` and `retrieved_at`, or an explained unknown.
3. **Checks the claims:** what the ticket says (amounts, dates, car park, plate) is compared with the verified records.
4. **Searches the policies** with the ticket text: the AI category's policies first, then all policies ([policy retrieval](policy-retrieval.md)).

The result is one `Investigation` ([investigation design §4.7](investigation.md#47-the-unified-investigation-result-implemented)), with provenance on each record and claim checks of their own ([ADR 0014](../adr/0014-investigation-provenance-and-claim-checks.md)). A service or library that fails marks only its own part `unavailable` and adds a warning; everything else is kept.

*Why no client input:* the interpretation comes from the backend's own validated AI call, never from the request. A client can't send facts, claims or labels: the request model rejects unknown fields.

**Tests:** [`investigation/`](../../apps/api/tests/investigation/) (orchestration, rules, fixtures), [`policies/`](../../apps/api/tests/policies/) (library and ranking), [`bookings_and_payments/`](../../apps/api/tests/bookings_and_payments/) (the synthetic records), [`api/test_investigation_in_analysis.py`](../../apps/api/tests/api/test_investigation_in_analysis.py) (through the API).

## 6b. The decision

*On `feat/decision-api-integration`, not yet merged into `develop`.*

[`decision/decide.py`](../../apps/api/decision/decide.py), `decide`, runs right after the investigation. It's pure: no LLM, no I/O, no clock ([decision engine](decision-engine.md); the rules come from the deterministic-decision approach of [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md), bounded and refined by [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md) and [ADR 0020](../adr/0020-decision-engine-refinements.md)):

1. **Derives the situation** once from the interpretation and the investigation (`decision/situation.py`). Unknown stays unknown: an outage is "service down", never "no booking".
2. **Evaluates every escalation rule** R1–R7 (`decision/escalation.py`). The final priority is the highest of the AI suggestion (counted as at most `high`, `low` for spam) and every rule that fired.
3. **Chooses the next action**: the first matching row of the 16-row table (`decision/next_action.py`).

Each rule and row keeps its reason and evidence. The API shows the reasons; the evidence stays internal. A failure here is a bug: the request returns `500 internal_error` and nothing is stored.

**Tests:** [`decision/`](../../apps/api/tests/decision/) (models, situation, the R6 matcher, rules, the table, invariants, and the 19 review scenarios end to end in `test_decide.py`), [`api/test_decision_in_analysis.py`](../../apps/api/tests/api/test_decision_in_analysis.py) (through the API, the contract examples, failures, the inbox).

## 7. Back out: response and screen

`analysis_response` in the router builds `AnalyzeTicketResponse` from [`tickets/schemas.py`](../../apps/api/tickets/schemas.py). The response has these parts, each stating its source:
- `interpretation` (`llm`);
- `verified_facts` (`business_api`), with `unknowns`;
- `claim_checks` (`rules`);
- `policies` (`policy_retrieval`);
- `decision` (`rules`, on `feat/decision-api-integration`): the final priority with every fired rule's reason, and the next action with its row ID and reason. Only the contract's fields: the decision's evidence stays internal;
- warnings, the interpretation's first, then the investigation's;
- `meta`: model, prompt, taxonomy, policy and rules versions, latency, tokens and cost.

These schemas are the public contract ([docs/api/tickets-analyze.md](../api/tickets-analyze.md)). The frontend's TypeScript types are generated from them (`pnpm api:types`).

On screen, [`TicketWorkspace.vue`](../../apps/web/app/components/ticket/TicketWorkspace.vue) lays the response out under sign plates that say where each part comes from:
- **Warnings** come first, in one "Check before replying" list (`investigation/AnalysisWarnings.vue`), because they cover the AI's reading and the investigation alike.
- **The recommended next step** (uncommitted, on `feat/frontend-decision-display`) follows, full width under the Rules plate (`decision/DecisionPanel.vue`): the action and its reason, the final priority (labelled "Final"; the AI's suggestion appears only when it differs), every escalation rule that applied with its reason, and a collapsed "About this recommendation" with the matched table row and rules version. It has no buttons: the agent reviews the facts below and decides. The page header shows the same final priority as the inbox.
- **Left, what is read:**
  - the message;
  - the AI analysis (yellow, `ticket/AnalysisPanel.vue`), where extracted details stay marked "Not verified";
  - claims against records (`investigation/ClaimChecksPanel.vue`);
  - policies (blue, `investigation/PoliciesPanel.vue`).
- **Right, what is known:**
  - what the customer gave (`ticket/CustomerPanel.vue`);
  - the booking, and payment and refunds (green only when verified: `investigation/BookingFactPanel.vue`, `investigation/PaymentFactPanel.vue`). Unknowns say why, through `investigation/FactUnknown.vue`.

**Tests:** backend response shape in [`api/test_analyze_endpoint.py`](../../apps/api/tests/api/test_analyze_endpoint.py); workspace in [`components/ticket-workspace.test.ts`](../../apps/web/tests/components/ticket-workspace.test.ts), [`components/investigation.test.ts`](../../apps/web/tests/components/investigation.test.ts), [`components/decision-panel.test.ts`](../../apps/web/tests/components/decision-panel.test.ts), [`unit/labels.test.ts`](../../apps/web/tests/unit/labels.test.ts) and [`unit/workspace-rules.test.ts`](../../apps/web/tests/unit/workspace-rules.test.ts) (text never rendered as HTML, semantic colours only).

## When something goes wrong

| Problem | Raised in | Becomes | Mapped by | Tested in |
|---|---|---|---|---|
| No such ticket | `tickets/use_cases.py` | 404 `ticket_not_found` | [`core/http_errors.py`](../../apps/api/core/http_errors.py) | [`api/test_inbox_endpoints.py`](../../apps/api/tests/api/test_inbox_endpoints.py) |
| No replay recording | `providers/replay_provider.py` | 422 `no_replay_recording` | same | [`api/test_analyze_endpoint.py`](../../apps/api/tests/api/test_analyze_endpoint.py), [`api/test_inbox_endpoints.py`](../../apps/api/tests/api/test_inbox_endpoints.py) |
| The model's output breaks the contract | providers or `interpretation/output_validation.py` | 502 `llm_invalid_output` | same | [`api/test_analyze_endpoint.py`](../../apps/api/tests/api/test_analyze_endpoint.py) |
| OpenAI down, timeout or bad key | `providers/openai_provider.py` | 503 `llm_unavailable` | same | [`api/test_analyze_endpoint.py`](../../apps/api/tests/api/test_analyze_endpoint.py) |
| The backend can't be reached | the Nuxt proxy | 502 `backend_unreachable` | `apps/web/server/api/v1/[...path].ts` | [`unit/api-errors.test.ts`](../../apps/web/tests/unit/api-errors.test.ts), [`pages/ticket-flow.test.ts`](../../apps/web/tests/pages/ticket-flow.test.ts) |
| A booking, payment or refund service is down | `bookings/…`, `payments/…` | **200**: that fact `unavailable`, `business_service_unavailable` warning | `investigation/investigate.py` | [`api/test_investigation_in_analysis.py`](../../apps/api/tests/api/test_investigation_in_analysis.py), [`investigation/test_investigate.py`](../../apps/api/tests/investigation/test_investigate.py) |
| The policy library fails | `policies/…` | **200**: `policies.status: unavailable`, `policy_retrieval_unavailable` warning | same | [`api/test_investigation_in_analysis.py`](../../apps/api/tests/api/test_investigation_in_analysis.py) |
| The decision can't be made (a bug) | `decision/…` | 500 `internal_error`, nothing stored | [`core/http_errors.py`](../../apps/api/core/http_errors.py) (logs the error type only) | [`api/test_decision_in_analysis.py`](../../apps/api/tests/api/test_decision_in_analysis.py) |

The error classes live in [`core/errors.py`](../../apps/api/core/errors.py). The page turns error codes into messages for the agent in [`apps/web/app/utils/api-errors.ts`](../../apps/web/app/utils/api-errors.ts).

## Where to look for…

| You want to… | Open |
|---|---|
| Change what the model is asked | `interpretation/prompts/` (a new file and version, never an edit) |
| Change a label or category | [`docs/product/ticket-taxonomy.md`](../product/ticket-taxonomy.md), then `core/taxonomy.py` |
| Add an endpoint | `tickets/router.py` and `tickets/schemas.py`, then regenerate the frontend types |
| See what the API promises | [`docs/api/`](../api/README.md) |
| Run the AI evaluation | [`docs/evaluation.md`](../evaluation.md) and `apps/api/evaluation/` |
| See the tests for a feature | `apps/api/tests/<feature>/`, with endpoint tests in `apps/api/tests/api/` |
