# 0009. In-memory draft approval state until the persistence milestone

- **Status:** accepted (owner decision D6)
- **Date:** 2026-12-06
- **Revision note:** milestone numbers updated after the roadmap gained a separate approval milestone (drafts: Milestone 4; approval: Milestone 5; persistence: Milestone 7). The decision is unchanged.

## Context

Milestone 4 introduces drafts and Milestone 5 the approve, edit and reject flow ([ADR 0002](0002-human-in-the-loop-assist.md)). PostgreSQL arrives in Milestone 7. The approval rule ("nothing is ready to send without an approval record") must hold from Milestone 5.

## Decision

- Drafts and draft decisions are stored through a storage interface in `domain/ports.py`.
- Until Milestone 7, the only implementation is in memory. It is documented as **demo-only**: everything is lost on restart, and it isn't safe for more than one process.
- The approval rule is enforced in the application layer, not by the storage, so it holds for any implementation. An automated test asserts that a draft without an approval record can't be marked ready to send.
- Milestone 7 adds a PostgreSQL implementation of the same interface, with the audit trail (who, when, which draft version, approved or edited).

## Alternatives

- **Bring PostgreSQL forward to Milestones 4–5.** Durable from the start, but adds infrastructure before the persistence milestone and before the data model has settled.
- **Write approvals to a local file.** Survives restarts, but adds a half-way storage format that is thrown away in Milestone 7.

## Consequences

- Milestones 4 and 5 stay focused on drafting, grounding and the approval workflow.
- No durable audit trail exists before Milestone 7. Any demo or study run before then must not rely on approval history.
- The storage interface must be designed in Milestone 4 with the Milestone 7 implementation in mind.
