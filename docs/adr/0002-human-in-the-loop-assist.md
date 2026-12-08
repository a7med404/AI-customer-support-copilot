# 0002. Assist human agents; never act autonomously

- **Status:** accepted; the draft lifecycle detail is refined by [ADR 0011](0011-draft-lifecycle.md) (proposed)
- **Date:** 2026-12-06
- **Revision note:** terminology only. "Ready to send" was replaced by "approved" to remove any suggestion that SupportPilot sends replies. The decision is unchanged.

## Context

SupportPilot could either help agents (analysis and drafts they approve) or answer customers and take actions itself. The [brief](../product/brief.md) requires factual accuracy and human control, and refunds or cancellations are costly if wrong.

## Decision

SupportPilot assists support agents only. It produces analysis, priority suggestions and draft replies. A human approves every outgoing reply. SupportPilot has no capability to send messages, issue refunds, cancel or change bookings: those operations are not exposed to the LLM at all, not merely blocked by a prompt.

The draft lifecycle is explicit: `generated → approved | edited_and_approved | rejected`. Approval is recorded inside SupportPilot; SupportPilot has no way to send a reply, and anything that happens to an approved reply afterwards is outside the system.

## Alternatives

- **Autonomous replies for low-risk categories.** Faster for simple tickets, but one wrong refund promise undermines trust, and we have no evidence yet of which categories are safe.
- **Autonomous replies with after-the-fact review.** Scales better, but mistakes reach customers before anyone sees them.

## Consequences

- The "100% human approval" metric is guaranteed by design, and the audit trail proves it.
- Agent decisions on drafts (approve, edit, reject) become the main quality signal and evaluation data.
- Any future autonomy needs a new ADR backed by evaluation evidence.
