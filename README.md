# SupportPilot

An AI copilot for customer support agents at **ParkFly**, a fictional airport parking marketplace.

SupportPilot reads an incoming ticket, classifies it, detects priority and sentiment, looks up verified booking, payment and refund information, retrieves the relevant policies, recommends a next action and drafts a reply with citations. A human agent approves, edits or rejects every reply. SupportPilot never sends messages, issues refunds or cancels bookings on its own.

It's a full-stack product: agents work in a Nuxt.js agent workspace backed by a FastAPI service.

> **All data is synthetic.** ParkFly, its customers, bookings, policies and systems are fictional. This is an independent portfolio project, not affiliated with any real company. See [Data and privacy boundaries](docs/product/data-and-privacy.md).

## Status

**Milestone 0: product discovery and requirements.** There is no application code yet. See the [roadmap](docs/roadmap.md).

## Design principles

- Business facts come only from deterministic lookups; the LLM is never the source of a booking, payment or refund fact.
- Unknown information stays explicitly unknown.
- Customer messages and retrieved documents are untrusted input.
- A human approves every reply.
- Results are measured, not claimed. Targets are hypotheses until the [evaluation](docs/evaluation.md) shows otherwise.

## Planned stack

- **Backend:** Python 3.12+, FastAPI, Pydantic, the OpenAI Python SDK behind a provider interface, Pytest, Ruff, uv. PostgreSQL is added when persistence is needed. See [ADR 0005](docs/adr/0005-tech-stack.md).
- **Agent workspace:** Nuxt.js, TypeScript, Tailwind CSS, Nuxt UI. No React. See [ADR 0010](docs/adr/0010-nuxt-agent-workspace.md) and [ADR 0012](docs/adr/0012-nuxt-ui-component-library.md).
- **Repository:** a monorepo with `apps/api/` (FastAPI), `apps/web/` (Nuxt), `data/`, `docs/` and `scripts/`.
- **Running it:** Docker for the full demo.

## Documentation

| Document | What it covers |
|---|---|
| [Product brief](docs/product/brief.md) | Problem, users, workflows, success metrics |
| [MVP scope](docs/product/mvp-scope.md) | User stories, functional and non-functional requirements |
| [Ticket taxonomy](docs/product/ticket-taxonomy.md) | Categories, intents, sentiment, priority, escalation rules, next actions |
| [Data and privacy](docs/product/data-and-privacy.md) | Synthetic-data rules |
| [API contracts](docs/api/README.md) | Index of endpoints and their contract status |
| [Analyze API contract](docs/api/tickets-analyze.md) | `POST /api/v1/tickets/analyze` with examples |
| [Architecture overview](docs/architecture/overview.md) | Context, repository layout, backend and frontend rules, request flow |
| [Grounding](docs/architecture/grounding.md) | How verified facts, policies and the LLM interact |
| [Security](docs/security.md) | Threats, prompt injection, validation, human approval |
| [Architecture decisions](docs/adr/) | Why the system looks the way it does |
| [Decisions register](docs/open-decisions.md) | Every decision marked DECIDED or OPEN, with recommendations |
| [Evaluation strategy](docs/evaluation.md) | Synthetic dataset, metrics and how each is calculated |
| [Glossary](docs/glossary.md) | Terms used across docs and code |
| [Draft lifecycle](docs/architecture/draft-lifecycle.md) | Draft states, versions, approval and rejection |
| [Roadmap](docs/roadmap.md) | Milestones 0–7 with backend and workspace exit criteria |
| [Review package](docs/project-review-package.md) | Self-contained summary for independent review |
| [Contributing](CONTRIBUTING.md) | Branches, commits and pull requests |
