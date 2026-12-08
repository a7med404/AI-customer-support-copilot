# 0013. In-memory ticket store until the persistence milestone

- **Status:** accepted (owner decision D11, 2026-12-07)
- **Date:** 2026-12-07

## Context

The inbox ([S18](../product/mvp-scope.md), Milestone 2) lists tickets with their status and priority, and the ticket view shows one ticket with its latest analysis. Both need tickets that outlive a single request; the stateless analyze endpoint keeps nothing. PostgreSQL arrives in Milestone 6.

The conversation model is decided too (D14): **one inbound customer message per ticket**. That matches the analyze contract, the prompt and the evaluation data. Threads are a later change to all four.

## Decision

- Tickets and their latest analysis are kept by a **ticket store** behind an interface in `domain/ports.py`.
- Until Milestone 6 the only implementation is **in memory**, documented as **demo-only**:
  - everything is lost on restart;
  - it isn't safe for more than one process;
  - it holds at most 1,000 tickets.
- At startup the store is **seeded from a synthetic seed file** in `data/`. The file follows the [data rules](../product/data-and-privacy.md): synthetic only, never real customer data. It is separate from the evaluation dataset, so demo tickets never leak into evaluation. Seeded tickets start unanalysed, so a restart makes no model calls.
- Analysing a stored ticket uses the same `analyze_ticket` use case as the stateless endpoint, so there is one implementation of the pipeline.
- Milestone 6 adds a PostgreSQL implementation of the same interface (with the draft store of [ADR 0009](0009-approval-state-before-persistence.md)).

## Alternatives

- **Bring PostgreSQL forward to Milestone 2.** Durable from the start, but adds infrastructure and migrations before the data model has settled, and before the persistence milestone.
- **Keep tickets in the browser only (today's `useState` store).** No backend work, but nothing survives a page refresh, the inbox can't list tickets submitted elsewhere, and ordering by priority would move into the frontend, which mustn't compute business rules.

## Consequences

- The inbox and ticket view can be built in Milestone 2. An analysis survives a page refresh, which removes today's "analysis lost on reload" limitation.
- No durable history before Milestone 6: restarting the backend resets the inbox to the seed tickets.
- Only the **latest** analysis of a ticket is kept; re-analysing replaces it. Analysis history arrives with persistence.
- The store interface must be designed now with the Milestone 6 implementation in mind (IDs, ordering, the 1,000-ticket limit as a demo safeguard rather than a schema rule).
