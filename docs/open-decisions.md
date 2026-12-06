# Open decisions

Decisions still needing approval, with a recommendation for each. When one is decided, record it in the relevant ADR or doc and remove it from this list.

| # | Decision | Needed by | Blocks |
|---|---|---|---|
| D1 | Approve the ticket taxonomy | Milestone 1 (dataset) | Labelled dataset, escalation rules, LLM schema |
| D2 | Next action: decision table or LLM | Milestone 3 | ADR 0007 |
| D3 | Mock business services: in-process or HTTP | Milestone 1 | Integration layer shape |
| D4 | Public demo without an OpenAI key (replay mode) | Milestone 2 | Provider interface |
| D5 | OpenAI model and cost budget per analysis | Milestone 2 | Latency and cost targets |
| D6 | Draft approval state before Milestone 6 persistence | Milestone 4 | Approval flow |
| D7 | Authentication and rate limiting for a public demo | Milestone 7 | Deployment |
| D8 | Swagger only, or a minimal agent screen | Milestone 7 (handling-time study) | Study design |
| D9 | Proposed numeric thresholds | Milestones 2–3 | Targets and rules |

## D1. Approve the ticket taxonomy

[Ticket taxonomy](product/ticket-taxonomy.md): 9 categories, 25 subcategories, 9 intents, 4 sentiments, 4 priorities, rules R1–R7, 8 next actions.

- **Trade-off:** more labels give agents finer information but need more training examples and lower per-label accuracy. Fewer labels are easier to hit 0.85 macro-F1 on.
- **Recommendation:** approve as is. The macro-F1 target applies only to the 9 categories; subcategory, intent and sentiment are reported without targets until a baseline exists.

## D2. Next action: decision table or LLM

[ADR 0007](adr/0007-single-llm-call-deterministic-decisions.md) proposes a deterministic table over labels and fact statuses. `CLAUDE.md` describes next-action recommendation as an AI feature.

- **Table:** zero extra latency or cost, fully explainable, testable without the LLM, and no business data in a prompt alongside untrusted text. But rigid on unusual tickets, and misclassification carries through.
- **LLM call after the lookups:** handles nuance, but doubles cost and latency, adds a failure mode, and mixes business data with untrusted text in one prompt.
- **Recommendation:** table first; it becomes the baseline. Add an LLM recommendation only if evaluation shows the table underperforming.

## D3. Mock business services: in-process or HTTP

- **In-process (proposed):** simpler, faster tests, one process. Doesn't exercise network failures, but the mock can simulate errors and latency by configuration.
- **HTTP routes (for example `/mock/bookings/{ref}`) called through an HTTP client:** more realistic, closer to a real integration, a better portfolio signal for integration work. Adds an HTTP client, timeouts and serialisation to every lookup.
- **Recommendation:** in-process behind interfaces now. Adding an HTTP implementation later is a contained change and could be a good Milestone 3 learning task.

## D4. Public demo without an OpenAI key

- **Yes:** add a replay provider that serves recorded responses for the demo tickets. Anyone can try it free; responses are realistic but fixed.
- **No:** visitors need their own key or a hosted demo you pay for.
- **Recommendation:** yes. The replay provider is small, also useful for deterministic integration tests, and fits behind the existing provider interface.

## D5. OpenAI model and cost budget

- A larger model probably classifies better but costs more and is slower. The evaluation decides; the choice is configuration, not code.
- **Recommendation:** run the development set on two candidate models in Milestone 2 and pick the cheapest that meets the category and urgent-recall targets. Set a cost ceiling per analysis now, to judge the result against.

## D6. Draft approval state before persistence

Milestone 4 adds drafts and approvals; PostgreSQL arrives in Milestone 6.

- **In-memory store until Milestone 6:** keeps the milestone order; approvals are lost on restart.
- **Bring PostgreSQL forward to Milestone 4:** durable from the start; earlier infrastructure.
- **Recommendation:** in-memory behind a storage interface, clearly documented as demo-only, so the switch is local.

## D7. Authentication and rate limiting for a public demo

- **Recommendation:** none for local use. Before any public deployment: a static API key header and per-key rate limiting, plus a hard spend limit on the OpenAI account.

## D8. Swagger only, or a minimal agent screen

- Swagger is enough to build and demo the API. A handling-time study needs a realistic working surface; timing people in Swagger would measure Swagger.
- **Recommendation:** decide at Milestone 7. If the study is run, build the smallest possible screen (one page: ticket, analysis, draft, approve) without a frontend framework.

## D9. Proposed numeric thresholds

These are starting values to approve or adjust:

| Value | Where |
|---|---|
| 6 h window for R1, 48 h for R3 | [Taxonomy](product/ticket-taxonomy.md#escalation-rules) |
| Ticket body ≤ 5,000 characters | [API contract](api/tickets-analyze.md) |
| p95 latency ≤ 8 s | [MVP scope](product/mvp-scope.md) |
| Booking reference extraction recall ≥ 0.98 | [Evaluation](evaluation.md) |
| Top 3 policy passages | [Grounding](architecture/grounding.md) |
| 2 retries on LLM transient errors, 1 corrective retry on invalid output | [Architecture overview](architecture/overview.md) |
