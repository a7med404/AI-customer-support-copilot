# 0009. In-memory draft approval state until the persistence milestone

- **Status:** accepted (owner decision D6)
- **Date:** 2026-12-06
- **Revision note:** milestone numbers follow the current roadmap (drafts and approval: Milestone 4; persistence: Milestone 6). They changed twice while the roadmap was restructured. "Ready to send" was also replaced by "approved" (terminology only). The decision itself is unchanged.

## Context

Milestone 4 introduces drafts and the edit, approve and reject flow ([ADR 0002](0002-human-in-the-loop-assist.md), lifecycle in [ADR 0011](0011-draft-lifecycle.md)). PostgreSQL arrives in Milestone 6. The approval rule ("a draft is approved only through an approval record for a named version") must hold from Milestone 4.

## Decision

- Drafts and draft decisions are stored through a storage interface in `domain/ports.py`.
- Until Milestone 6, the only implementation is in memory. It is documented as **demo-only**: everything is lost on restart, and it isn't safe for more than one process.
- The approval rule is enforced in the application layer, not by the storage, so it holds for any implementation. An automated test asserts that a draft can't reach `approved` without an approval record.
- Milestone 6 adds a PostgreSQL implementation of the same interface, with the audit trail (who, when, which draft version, approved or rejected).

## Alternatives

- **Bring PostgreSQL forward to Milestone 4.** Durable from the start, but adds infrastructure before the persistence milestone and before the data model has settled.
- **Write approvals to a local file.** Survives restarts, but adds a half-way storage format that is thrown away in Milestone 6.

## Consequences

- Milestone 4 stays focused on drafting, grounding and the approval workflow.
- No durable audit trail exists before Milestone 6. Any demo or study run before then must not rely on approval history across restarts.
- The storage interface must be designed in Milestone 4 with the Milestone 6 implementation in mind.
