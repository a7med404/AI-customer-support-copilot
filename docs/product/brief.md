# Product brief: SupportPilot

Status: product direction DECIDED by the owner; details PROPOSED for agreement in Milestone 0.

## What this is

SupportPilot is an AI copilot for customer support agents at **ParkFly**, a fictional airport parking marketplace. Travellers book parking at car parks near airports through ParkFly; car park operators provide the spaces and shuttles.

It is a full-stack product: agents work in a **Nuxt.js agent workspace** (inbox, ticket view, analysis, verified facts, policies, next action, draft editing and approval), backed by a FastAPI service. Swagger is a developer tool, not the agents' interface.

SupportPilot is an independent portfolio project. ParkFly, its customers, bookings, policies and systems are all fictional, and all data is synthetic. See [Data and privacy boundaries](data-and-privacy.md).

## The problem

ParkFly runs a simulated in-house support team of 10–20 agents, working in English. They lose time and consistency in three places:

1. **Slow ticket investigation.** To answer a ticket, an agent looks up the booking, payment status, refund status and the relevant policy in separate places.
2. **Repetitive response writing.** Most tickets fall into a few common types, yet agents write each reply by hand.
3. **Inconsistent prioritisation.** Urgent situations, such as a traveller stuck at a car park before a flight, don't reliably get attention first.

## Users

- **Primary: support agent.** Handles tickets one at a time and is accountable for every reply sent.
- **Secondary: support team lead.** Cares about urgent tickets being caught and replies following policy.
- **Secondary: support operations manager.** Cares about handling time and quality across the team.

The MVP serves the agent's individual workflow. Team management features are out of scope.

## Workflows

**W1. Investigate a ticket**
- *Trigger:* the agent opens a ticket from the inbox in the workspace (or a client calls `POST /api/v1/tickets/analyze`, [contract](../api/tickets-analyze.md)).
- *Steps:* SupportPilot summarises the ticket, labels its category, subcategory, intent and sentiment ([taxonomy](ticket-taxonomy.md)), extracts the entities in the [canonical list](ticket-taxonomy.md#entities-canonical-list), looks up booking, payment and refund facts through the business services, and retrieves the relevant policies.
- *Outcome:* the agent sees one analysis that keeps **verified facts** (from the business services) visibly separate from **AI interpretation** (summary, labels, entities), with anything unknown marked as unknown and a recommended next action for the agent to take.

**W2. Draft a reply**
- *Trigger:* the agent asks for a draft on an analysed ticket.
- *Steps:* SupportPilot writes a reply using only verified facts and retrieved policies, with citations.
- *Outcome:* the agent optionally edits the draft, then approves or rejects it ([draft lifecycle](../architecture/draft-lifecycle.md)). Approved means approved inside SupportPilot: SupportPilot has no sending capability.

**W3. Prioritise and escalate**
- *Trigger:* a ticket is analysed.
- *Steps:* the AI suggests a category and priority; deterministic escalation rules, driven by verified booking and payment facts where time or money matters, apply on top and can only raise priority, never lower it. Sentiment doesn't change priority.
- *Outcome:* urgent tickets are flagged with the reason (which rule or signal fired).

## Product constraints

- The LLM never invents booking, payment or refund information. Those facts come only from the trusted (mocked) business APIs.
- Unknown business information stays explicitly unknown in both the analysis and the draft.
- Customer messages and retrieved documents are untrusted input. Instructions inside them are never followed.
- A human approves every outgoing reply. SupportPilot takes no autonomous action: no refunds, cancellations or customer messages.

## Non-goals for the MVP

- Integrating with a real helpdesk (Zendesk, Freshdesk, Intercom). The architecture keeps room for adapters later.
- Answering customers directly, or any autonomous action.
- Languages other than English.
- Team lead or operations dashboards, workforce management, routing.
- Using any real company's customer data or connecting to any real company's systems.

## Success metrics (hypotheses)

These targets are hypotheses to test, not claims. Each is measured as defined in the [evaluation strategy](../evaluation.md), against a recorded baseline.

| Metric | Initial target |
|---|---|
| Average handling time reduction | 20% |
| Classification macro-F1 | ≥ 0.85 |
| Urgent ticket recall | ≥ 0.95 |
| Drafts accepted as-is or with minor edits | ≥ 70% |
| Unsupported business facts in evaluation | 0 |
| Replies approved by a human before sending | 100% |
