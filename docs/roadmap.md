# Roadmap

Status: draft. Milestones follow the project plan in `CLAUDE.md`. Targets are hypotheses to validate, not results.

## Milestone 0: Product discovery and requirements

**Goal:** agree the product's intent, MVP scope, data boundaries and first architecture decisions, so building can start without reopening the basics. No application code.

Exit criteria:
- [ ] [Product brief](product/brief.md) and [MVP scope](product/mvp-scope.md) agreed.
- [ ] [Data and privacy boundaries](product/data-and-privacy.md) agreed.
- [ ] ADRs [0002](adr/0002-human-in-the-loop-assist.md) to [0007](adr/0007-single-llm-call-deterministic-decisions.md) accepted, or proposed with their questions in [open decisions](open-decisions.md).
- [ ] [Evaluation strategy](evaluation.md) agreed, including the synthetic dataset and how each metric is calculated.
- [ ] [Ticket taxonomy](product/ticket-taxonomy.md) approved.
- [ ] [`POST /api/v1/tickets/analyze` contract](api/tickets-analyze.md) approved.
- [ ] [Architecture overview](architecture/overview.md), [grounding](architecture/grounding.md), [security](security.md), [glossary](glossary.md), README and CONTRIBUTING written and linked from `CLAUDE.md`.

## Milestone 1: Python backend foundation

**Goal:** a FastAPI service that accepts and validates tickets, with the project tooling in place.

Exit criteria:
- [ ] uv project, Ruff and Pytest configured; commands documented in `CLAUDE.md`.
- [ ] `POST /api/v1/tickets/analyze` accepts and validates requests per the contract, visible in Swagger.
- [ ] Mocked, read-only booking, payment and refund services over synthetic data.
- [ ] Synthetic business records, policy documents and the first labelled tickets committed under `data/`.

## Milestone 2: LLM integration

**Goal:** structured ticket analysis from the LLM: summary, category, subcategory, intent, sentiment, priority suggestion and entities.

Exit criteria:
- [ ] A keyword baseline classifier is measured on the development set before the LLM integration.
- [ ] OpenAI behind a replaceable provider interface; prompts stored and versioned outside business logic.
- [ ] Schema-validated outputs; malformed output and API failures handled and tested.
- [ ] Model, latency, token usage and estimated cost recorded per call.
- [ ] Automated tests never call the real API.

## Milestone 3: Business context and tool calling

**Goal:** verified booking, payment and refund facts and relevant policies attached to every analysis.

Exit criteria:
- [ ] Lookups driven by validated, extracted entities; unknowns stay explicitly unknown.
- [ ] Policy retrieval over the ParkFly documents, returning cited passages.
- [ ] Deterministic escalation rules R1–R7 applied on top of AI priority.
- [ ] Next action chosen by the decision table ([ADR 0007](adr/0007-single-llm-call-deterministic-decisions.md)).
- [ ] Warnings raised as defined in the API contract.
- [ ] Tests for missing, conflicting and adversarial input.

## Milestone 4: Recommendations and response generation

**Goal:** a cited draft reply that a human approves, edits or rejects. (Next-action recommendation moved to Milestone 3 under ADR 0007.)

Exit criteria:
- [ ] Drafts use only verified facts and retrieved policies, with citations.
- [ ] A code check flags any business fact in a draft that doesn't match a lookup result.
- [ ] Approve, edit and reject flow through the API; nothing is "ready to send" without approval.

## Milestone 5: AI evaluation and reliability

**Goal:** measure every metric in the [evaluation strategy](evaluation.md) against baselines and record honest results.

Exit criteria:
- [ ] Evaluation runs from one command on a held-out test set and records dataset, model and prompt versions.
- [ ] The adversarial set passes.
- [ ] Results, including misses against targets, are written up.

## Milestone 6: Persistence and observability

**Goal:** tickets, analyses, drafts and decisions stored durably, and AI behaviour observable in operation.

Exit criteria:
- [ ] PostgreSQL stores tickets, analyses, drafts and the approval audit trail.
- [ ] Logs and metrics for latency, cost, failures and escalations, without logging secrets.

## Milestone 7: Deployment and portfolio documentation

**Goal:** anyone can run the demo and understand what was built and what it achieved.

Exit criteria:
- [ ] One-command local run with Docker.
- [ ] README with architecture, demo walkthrough and measured results.
- [ ] Handling-time study run and reported, with its limits stated.

## Later (not scheduled)

- Dutch and German support.
- A simulated helpdesk adapter (for example Zendesk-shaped webhooks).
- Team lead and operations views.
