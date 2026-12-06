# 0005. Tech stack

- **Status:** proposed
- **Date:** 2026-12-06

## Context

[ADR 0003](0003-standalone-api-with-adapters.md) fixes FastAPI, so Python. The project's `CLAUDE.md` prefers a small stack and rules out LangChain, LangGraph, vector databases, microservices, Kubernetes and message brokers until a real requirement justifies them. The demo must be easy to run from a public repository.

## Decision (proposed)

- **Language and framework:** Python 3.12+, FastAPI, Pydantic for API contracts and for validating LLM output.
- **LLM access:** the official OpenAI Python SDK, behind a provider interface (see [ADR 0004](0004-grounding-and-untrusted-input.md)).
- **Tooling:** uv for dependencies, Ruff for linting and formatting, Pytest for tests, Docker for running the demo.
- **Structure:** a modular monolith with API, domain, application, AI, integration and evaluation layers, each created only when it has a real responsibility.
- **Persistence:** none until it is needed. Synthetic data and policies load from files under `data/`. PostgreSQL arrives in Milestone 6 for tickets, drafts and the approval audit trail.
- **Mock business services:** in-process implementations of the booking, payment and refund interfaces, reading JSON files. They can simulate failures and latency through configuration so error paths are testable.
- **Configuration:** settings read from environment variables into a Pydantic model and validated at startup. Whether to add the small `pydantic-settings` package for this is left to Milestone 1.
- **Policy retrieval without a vector database:** the policy corpus is 10–20 short documents. Start with lexical search (BM25-style ranking) in memory. If evaluation shows it misses paraphrased questions, add OpenAI embeddings computed at startup and compared in memory. A vector database is reconsidered only if the corpus outgrows memory.

## Alternatives

- **PostgreSQL with pgvector from the start.** One store for everything, but brings persistence and a vector index forward before any requirement needs them.
- **A dedicated vector database.** Built for a scale this project doesn't have, and ruled out by project conventions.
- **An LLM framework (LangChain or similar).** Faster to prototype, but hides the prompt, retry and validation logic this project means to own and learn.

## Consequences

- The early demo runs with Python, uv and an OpenAI key; no database needed.
- Retrieval quality must be checked in evaluation, since lexical search can miss rephrased questions.
- Moving from files to PostgreSQL in Milestone 6 stays a local change only if storage sits behind an interface from the start.
