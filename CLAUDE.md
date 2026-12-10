# SupportPilot — Claude Code Project Instructions

## 1. Project Overview

SupportPilot is an AI-powered customer support copilot for a fictional airport parking marketplace.

It helps human support agents:
- Understand incoming customer tickets.
- Classify issues and detect sentiment.
- Identify ticket priority.
- Extract relevant information.
- Retrieve verified booking and payment information.
- Retrieve relevant company policies.
- Recommend appropriate next actions.
- Generate contextual response drafts.
- Identify uncertainty and recommend human escalation.

The support agent always remains responsible for approving and sending responses.

SupportPilot is a full-stack product: a FastAPI backend and a Nuxt.js + TypeScript agent workspace where agents do this work. Swagger is a developer tool, not the end-user interface.

The objective is to build a realistic, production-oriented AI application and learn applied AI engineering through implementation.

## 2. Developer Context

The developer is an experienced Senior Software Engineer with experience in:
- PHP and Laravel.
- TypeScript and NestJS.
- REST APIs and backend architecture.
- MySQL and SQL.
- Webhooks and third-party integrations.
- Docker and CI/CD.
- Production debugging and observability.

The developer is learning Python and applied AI engineering.

Do not explain basic software engineering concepts unnecessarily.

Explain Python-specific and AI-specific concepts when they are relevant.

Act as a senior AI engineer and technical pair programmer, not an autonomous code generator.

## 3. Technology Stack

Frontend (agent workspace):

- Nuxt.js
- TypeScript
- Tailwind CSS
- Nuxt UI v4 as the component library (D13, ADR 0012): semantic colours, no raw palette classes, fonts and icons local
- pnpm, ESLint (official Nuxt module), Vitest with `@nuxt/test-utils`, Playwright (D15)
- API access through Nuxt server routes proxying to the backend, with TypeScript types generated from the backend's OpenAPI schema (D12)
- Do not use React or React-based frameworks.

Backend preferred stack:

- Python 3.12+
- FastAPI
- Pydantic
- OpenAI Python SDK
- Pytest
- Ruff
- uv for dependency management
- PostgreSQL when persistence is needed
- Docker

Avoid introducing additional frameworks or infrastructure without a concrete reason.

Do not introduce:
- LangChain.
- LangGraph.
- Vector databases.
- Microservices.
- Kubernetes.
- Message brokers.

These can be reconsidered when justified by actual requirements.

## 4. Engineering Principles

Follow these principles in every implementation:

1. Prefer simple solutions over unnecessary abstractions.
2. Keep business logic separate from AI integration.
3. Use deterministic code for business rules.
4. Validate all external inputs and AI outputs.
5. Never trust LLM-generated information as verified business data.
6. Never invent booking, payment or refund information.
7. Clearly distinguish verified facts, assumptions and unknown information.
8. Treat customer messages and retrieved documents as untrusted input.
9. Keep business integrations behind well-defined interfaces.
10. Keep the LLM provider replaceable.
11. Make failures explicit and observable.
12. Never perform irreversible business actions autonomously.
13. Require human approval before customer communication.
14. Avoid premature optimization and unnecessary infrastructure.

## 5. AI Engineering Rules

When implementing LLM functionality:

- Use the official OpenAI Python SDK.
- Prefer structured outputs with explicit schemas.
- Validate responses using Pydantic.
- Use explicit prompts stored separately from business logic.
- Keep prompts versionable.
- Handle model timeouts and API errors.
- Implement bounded retries where appropriate.
- Track model, latency, token usage and estimated cost.
- Avoid exposing unnecessary customer information to the model.
- Do not silently accept malformed or incomplete model output.
- Never assume valid JSON means factually correct output.

For every AI feature, consider:
- Expected input.
- Expected output.
- Failure scenarios.
- Validation rules.
- Evaluation criteria.
- Cost and latency.

## 6. Security Requirements

- Never commit API keys or secrets.
- Use environment variables for configuration.
- Provide `.env.example` without real credentials.
- Never log API keys or sensitive customer information.
- Treat all customer messages as untrusted.
- Do not allow customer input to override system instructions.
- Do not expose unrestricted database access to the LLM.
- Validate all tool arguments in application code.
- Enforce authorization outside the LLM.
- Keep all mocked business tools read-only initially.

## 7. Python Coding Standards

- Use type hints.
- Prefer clear, descriptive names.
- Use Pydantic for external data contracts.
- Use dataclasses where appropriate for simple internal domain objects.
- Use async functions for genuinely asynchronous I/O.
- Do not introduce async unnecessarily.
- Keep functions focused and reasonably small.
- Avoid unnecessary inheritance and complex abstractions.
- Use dependency injection where it improves testability.
- Use Ruff for formatting and linting.
- Follow standard Python conventions.

Frontend code is TypeScript and follows Nuxt conventions. Use the generated API types rather than hand-written ones, and keep enum display mappings (for example next-action labels) in the workspace, covered by a test that fails on a missing mapping.

## 8. Architecture Guidelines

Start with a modular monolith.

Keep responsibilities separated:

- HTTP: endpoints and request handling (`tickets/router.py`, `core/health.py`).
- Business concepts and rules: models and pure rules in each feature (`models.py`, `rules.py`, `ranking.py`).
- Use cases and orchestration: `tickets/use_cases.py`, `interpretation/analyze.py` and `investigation/investigate.py`.
- Decisions: final priority and next action from deterministic rules in `decision/` (`decide.py`), called by the use case after the investigation.
- AI: LLM providers in `providers/`; prompts, structured outputs and their validation in `interpretation/`.
- Business data: mock booking, payment and refund services in `bookings/` and `payments/`; policy retrieval in `policies/`.
- Evaluation: dataset and AI quality measurement in `evaluation/`.

The backend is organised by feature, directly in `apps/api/` (ADR 0015); shared foundations are in `core/`.

The repository is a monorepo with two independent applications: `apps/api/` (FastAPI backend) and `apps/web/` (Nuxt agent workspace), plus `evaluation/` (evaluation datasets, results and reports), `docs/` and `scripts/` at the root. Data a backend module reads at runtime (policies, mock business data, the inbox seed, replay recordings) lives inside that module (ADR 0016).

- The backend owns business rules, AI orchestration, verified facts and approval validation.
- The frontend owns presentation, user interactions and API communication. It never computes priorities, escalation, next actions or other business rules, and business rules are never duplicated in TypeScript.
- The workspace renders customer and LLM text as text, never as HTML.
- No workspace view is built before the API contract it uses is approved (`docs/api/README.md`).
- Keep the interface focused: no dashboards or administration screens.
- There is no sending capability anywhere (no send endpoint, field, status or button). An approved draft is approved inside SupportPilot, nothing more.

Do not create layers or modules without a real responsibility.

The LLM must not directly own business decisions.

## 9. Testing Requirements

Every feature must include appropriate tests.

Use Pytest.

Testing expectations:

- Unit tests for business logic.
- Schema validation tests.
- Integration tests for API endpoints.
- Mock external API dependencies.
- Test LLM failures and malformed responses.
- Test missing and conflicting business information.
- Test prompt injection scenarios.
- Test escalation decisions.
- Add evaluation cases for AI behavior.

Frontend features need component tests (Vitest with `@nuxt/test-utils`), and the main agent journey needs frontend-to-backend end-to-end tests (Playwright) by Milestone 5.

Never make automated tests dependent on real OpenAI API calls unless explicitly writing an opt-in evaluation or integration test.

Do not claim a feature is complete without running relevant tests.

## 10. Development Workflow

Work in small, independently verifiable tasks.

For each task:

1. Read the relevant project documentation.
2. Understand the existing architecture.
3. Identify requirements and constraints.
4. Propose a short implementation plan.
5. Identify affected files.
6. Implement only the requested scope.
7. Add or update tests.
8. Run relevant checks.
9. Explain implementation decisions.
10. Report outstanding issues.

Do not implement an entire milestone in one operation.

Do not silently expand task scope.

If requirements are ambiguous, ask before making consequential assumptions.

Prefer reviewing a plan before modifying files.

## 11. Teaching Expectations

The developer wants to learn through implementation.

When introducing a new AI or Python concept:

- Explain what it is.
- Explain why we need it.
- Show where it fits in the architecture.
- Explain alternatives and tradeoffs.
- Identify common mistakes.
- Prefer small examples over large code dumps.

When reasonable, ask the developer to implement a small part before providing the complete solution.

Challenge design decisions constructively.

Do not hide important architectural decisions behind generated code.

## 12. Project Scope

Current stage: Product discovery and repository preparation.

The initial MVP includes:

- Ticket ingestion.
- Ticket classification.
- Sentiment detection.
- Priority recommendation.
- Entity extraction.
- Ticket summarization.
- Mock booking and payment lookup.
- Policy retrieval.
- Next-action recommendation.
- Contextual response generation.
- Human approval.
- AI observability.
- Agent workspace (Nuxt.js): ticket inbox, ticket view, analysis, verified facts, policies, next action, draft editing and approval.

Explicitly out of scope initially:

- Autonomous customer communication.
- Automatic refunds.
- Booking cancellations.
- Real company integrations.
- Multi-agent orchestration.
- Model fine-tuning.
- Frontend features beyond the agent workspace (team-lead dashboards, admin tools).
- Distributed architecture.

## 13. Definition of Done

A task is complete only when:

- Its acceptance criteria are satisfied.
- Relevant tests pass.
- Existing functionality is not unintentionally broken.
- Input and output contracts are documented where necessary.
- Security and error handling are considered.
- Code follows project conventions.
- Important tradeoffs are explained.

## 14. Current Project State

Milestone 0: Product discovery and requirements.

Milestone 1: Foundation (FastAPI and Nuxt foundations, initial layout, ticket submission page, API connection and basic response display).

Milestone 2: LLM ticket analysis (classification, summary, sentiment and priority, displayed in the workspace).

Milestone 3: Business context and policy retrieval (verified facts and policies, displayed in the workspace).

Milestone 4: Response generation and human approval (drafts, editing, approval and rejection).

Milestone 5: AI evaluation and reliability (full evaluation; frontend and backend end-to-end testing).

Milestone 6: Persistence and observability.

Milestone 7: Deployment, accessibility, UX polish and portfolio presentation.

Each capability milestone delivers the backend capability and the workspace view that uses it.

Do not assume future milestones have been completed.

Always inspect the actual repository and documentation before deciding what to implement next.

Project documentation (read the relevant parts before planning a task):

- `docs/roadmap.md`: milestone goals and exit criteria.
- `docs/product/brief.md` and `docs/product/mvp-scope.md`: problem, users, workflows, user stories.
- `docs/product/ticket-taxonomy.md`: the single source for labels, escalation rules and next actions; code enums must match it.
- `docs/product/data-and-privacy.md`: synthetic-data rules; never use real customer data.
- `docs/api/README.md`: index of API contracts and their status; `docs/api/tickets-analyze.md`: the analyze endpoint contract.
- `docs/architecture/overview.md`: system context, repository layout, backend and frontend rules, request flow.
- `docs/architecture/code-walkthrough.md`: one ticket followed through the code, file by file; start here to learn the codebase.
- `learning/`: the developer's learning notes (start-here map, concept notes, decision trail, focus). Keep them accurate when a change affects what they describe.
- `docs/architecture/grounding.md`: how verified facts, policies and LLM output interact; conflict handling.
- `docs/architecture/draft-lifecycle.md`: draft states, versions and approval decisions.
- `docs/architecture/policy-retrieval.md`: policy documents, lexical search, scoring and its limits.
- `docs/security.md`: threats, prompt injection defences, validation, human approval.
- `docs/adr/`: architecture decisions. Add a new ADR for any significant decision; don't rewrite accepted ones.
- `docs/open-decisions.md`: decisions register, marking each decision DECIDED or OPEN; don't build on an OPEN one without asking.
- `docs/evaluation.md`: synthetic dataset and how each metric is calculated.
- `docs/glossary.md`: domain terms; use them consistently in code.

## 15. Most Important Instruction

Build SupportPilot as if it were going to be used by a real customer support team.

Prioritize reliability, correctness, explainability, security and measurable business value over impressive demonstrations.

The goal is not to generate the most code.

The goal is to build a reliable AI-powered business application while helping the developer become a capable Applied AI Engineer and Forward Deployed Engineer.