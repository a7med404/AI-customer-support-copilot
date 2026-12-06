# 0005. Tech stack

- **Status:** accepted, except the items marked *proposed* below
- **Date:** 2026-12-06

## Context

[ADR 0003](0003-standalone-api-with-adapters.md) fixes FastAPI, so Python. The project's `CLAUDE.md` prefers a small stack and rules out LangChain, LangGraph, vector databases, microservices, Kubernetes and message brokers until a real requirement justifies them. The demo must be easy to run from a public repository.

## Decision

| Item | Decision | Basis |
|---|---|---|
| Language and framework | Python 3.12+, FastAPI, Pydantic for API contracts and for validating LLM output | `CLAUDE.md` §3 |
| LLM access | Official OpenAI Python SDK behind a provider interface ([ADR 0004](0004-grounding-and-untrusted-input.md)); a replay provider for keyless demos and tests ([ADR 0008](0008-replay-llm-provider.md)) | `CLAUDE.md` §3, §5; owner decision D4 |
| Tooling | uv, Ruff, Pytest, Docker | `CLAUDE.md` §3 |
| Excluded | LangChain, LangGraph, vector databases, microservices, Kubernetes, message brokers; React and React-based frameworks | `CLAUDE.md` §3; owner decision |
| Structure | Modular monolith: API, domain, application, AI, integration, evaluation layers, each created only when it has a real responsibility | `CLAUDE.md` §8 |
| Persistence | None until needed. Synthetic data and policies load from files in the repository's `data/` folder; draft approval state in memory behind an interface ([ADR 0009](0009-approval-state-before-persistence.md)); PostgreSQL in Milestone 6 | `CLAUDE.md` §3; owner decision D6 |
| Frontend | Nuxt.js + TypeScript + Tailwind CSS agent workspace; no React. Details in [ADR 0010](0010-nuxt-agent-workspace.md) | Owner decision |
| Mock business services | In-process implementations of the booking, payment and refund interfaces, reading JSON files; failures and latency can be simulated by configuration | Owner decision D3 |
| Policy source | Document-based retrieval over ParkFly policy files; there is no policy API | Owner's review |
| Thresholds | Rule windows, limits, retry counts and similar values live in configuration with documented defaults, so evaluation can tune them without code changes | Owner decision D9 |
| Policy ranking method | *Proposed:* in-memory lexical (BM25-style) ranking within the ticket's category; in-memory embeddings only if evaluation shows lexical search missing rephrased questions | — |
| Configuration loading | *Proposed:* environment variables into a Pydantic model, validated at startup, without adding a dependency. Whether `pydantic-settings` is worth adding is left to Milestone 1 | — |

## Alternatives

- **PostgreSQL with pgvector from the start.** One store for everything, but brings persistence and a vector index forward before any requirement needs them.
- **Mock services as HTTP routes called through an HTTP client.** More realistic network failures, but more moving parts; can be added later behind the same interfaces.
- **A dedicated vector database.** Built for a scale this project doesn't have, and ruled out by project conventions.
- **An LLM framework (LangChain or similar).** Faster to prototype, but hides the prompt, retry and validation logic this project means to own and learn.

## Consequences

- The early demo runs with Python and uv, plus either an OpenAI key or the replay provider; no database needed.
- Retrieval quality must be checked in evaluation, since lexical search can miss rephrased questions.
- Moving from files and memory to PostgreSQL in Milestone 6 stays a local change only if storage sits behind interfaces from the start.
