# MVP scope

Status: proposed. Workflows W1–W3 are defined in the [product brief](brief.md); labels in the [ticket taxonomy](ticket-taxonomy.md). SupportPilot is a full-stack product: a FastAPI backend and a Nuxt.js + TypeScript agent workspace ([ADR 0010](../adr/0010-nuxt-agent-workspace.md)).

## User stories

| ID | Story | Priority | Workflow | Milestone |
|---|---|---|---|---|
| S1 | As an agent, I want a ticket labelled with category, subcategory and intent, so that I know what it's about and what the customer wants. | Must | W1, W3 | 2 |
| S2 | As an agent, I want the entities in the [canonical list](ticket-taxonomy.md#entities-canonical-list) extracted, so that I don't have to read for them. | Must | W1 | 2 |
| S3 | As an agent, I want a short summary that reports the customer's claims as claims, so that I grasp the ticket quickly without mistaking claims for facts. | Must | W1 | 2 |
| S4 | As an agent, I want the customer's sentiment detected, so that I can adjust my tone. (Sentiment doesn't change priority.) | Must | W1 | 2 |
| S5 | As an agent, I want the booking, payment and refund status looked up for me, so that I don't search several systems. | Must | W1 | 3 |
| S6 | As an agent, I want facts that could not be verified shown as unknown, with the reason, so that I never pass on a guess. | Must | W1, W2 | 3 |
| S7 | As an agent, I want verified facts and AI interpretation shown separately, each with its source, so that I know what I can rely on. | Must | W1 | 3 |
| S8 | As an agent, I want the relevant ParkFly policies retrieved with their source, so that I answer according to policy. | Must | W1 | 3 |
| S9 | As an agent, I want a final priority with the AI suggestion and every escalation rule that fired, so that urgent tickets are handled first and I trust the flag. | Must | W3 | 3 |
| S10 | As an agent, I want warnings when something needs checking (booking belongs to another email, conflicting references, a service failed), so that I don't act on a wrong assumption. | Must | W1 | 3 |
| S11 | As an agent, I want a recommended next action that I carry out myself, so that I know what to do without working it out. | Must | W1 | 4 |
| S12 | As an agent, I want a draft reply that cites the facts and policies it relies on, and I want to edit it, so that I can check and adjust it quickly. | Must | W2 | 4 |
| S13 | As an agent, I want to approve or reject a draft, with nothing ready to send without my approval, so that I stay in control. | Must | W2 | 5 |
| S14 | As a developer, I want the API documented in Swagger, so that I can explore and test it during development. | Must | All | 1 |
| S15 | As a developer, I want model, latency, tokens and cost recorded for every AI call, so that AI behaviour and spend are observable. | Must | All | 2 |
| S16 | As a team lead, I want every draft decision recorded durably, so that quality can be reviewed. | Should | W2 | 7 |
| S17 | As an agent, I want to regenerate a draft with an instruction (for example "shorter"), so that I edit less. | Could | W2 | Later |
| S18 | As an agent, I want an inbox listing my tickets with their status and priority, so that I know what to work on next. | Must | W1, W3 | 2 |
| S19 | As an agent, I want a ticket view showing the customer's message next to SupportPilot's analysis, so that I can check the analysis against what the customer wrote. | Must | W1 | 2 |
| S20 | As an agent, I want the workspace to make clear which information is AI-generated, which is verified, and which is unknown, so that I don't over-trust the AI. | Must | W1, W2 | 2–3 |
| S21 | As an agent, I want the workspace to be usable with a keyboard and a screen reader, so that everyone on the team can use it. | Must | All | 8 |

## Functional requirements for `POST /api/v1/tickets/analyze`

The full contract, with examples, is in [`tickets-analyze.md`](../api/tickets-analyze.md). Other endpoints are listed in [API contracts](../api/README.md).

| ID | Requirement | Stories |
|---|---|---|
| FR1 | Validate the request strictly (field formats, lengths, unknown fields rejected) and return `422` with field details on failure | S14 |
| FR2 | Produce `interpretation`: summary, category, subcategory, intent, sentiment, priority suggestion with reason, entities, all marked `source: llm` | S1–S4 |
| FR3 | Reject LLM output that breaks the schema or taxonomy; null invalid entities with a warning | S1, S2 |
| FR4 | Look up booking, payment and refund using the request's booking reference, or else the extracted one | S5 |
| FR5 | Report each fact as `verified`, `not_found`, `not_looked_up` or `unavailable`, and list non-verified facts in `unknowns` | S6, S7 |
| FR6 | Never place a booking, payment or refund value anywhere except `verified_facts` | S7 |
| FR7 | Return up to 3 policy passages with document and passage IDs | S8 |
| FR8 | Compute final priority as the highest of the AI suggestion and rules R1–R7, and list fired rules with reasons | S9 |
| FR9 | Raise the warnings defined in the contract | S10 |
| FR10 | Recommend exactly one next action using the ordered [decision table](ticket-taxonomy.md#next-action-decision-table) | S11 |
| FR11 | Return `meta` with model, prompt, taxonomy and rules versions, latency, token usage and estimated cost | S15 |
| FR12 | Perform no action beyond returning the analysis; return `advisory: true` | S13 |

## Agent workspace requirements

| ID | Requirement | Stories | Milestone |
|---|---|---|---|
| WR1 | A layout shell and backend status (including a replay-mode banner) | — | 1 |
| WR2 | Inbox: list of tickets with status and final priority, most urgent first | S18 | 2 (AI priority), 3 (final priority) |
| WR3 | Ticket view: the customer's message and its metadata | S19 | 2 |
| WR4 | Interpretation panel labelled as AI-generated: summary, labels, sentiment, AI priority suggestion with reason, entities | S1–S4, S20 | 2 |
| WR5 | Verified facts panel labelled as verified, with every unknown fact and its reason visible | S5–S7, S20 | 3 |
| WR6 | Policies panel with document and passage references; final priority with fired rules; warnings shown prominently | S8–S10 | 3 |
| WR7 | Next action with its reason; draft with citations and fact-check flags; editable text | S11, S12 | 4 |
| WR8 | Approve (as is or edited) and reject, each with confirmation; acknowledging fact-check flags before approval; no send action | S13 | 5 |
| WR9 | The workspace computes no business rule: everything shown comes from the API | S20 | All |
| WR10 | Customer, LLM and policy text rendered as text, never as HTML | — | All |
| WR11 | Loading, empty and error states for every panel | — | 2–5 |

## Non-functional requirements (proposed targets)

| ID | Requirement |
|---|---|
| NFR1 | p95 analysis latency ≤ 8 s on the evaluation set |
| NFR2 | Exactly one LLM call per analysis |
| NFR3 | Automated tests never call the real LLM |
| NFR4 | Runs locally with uv and Node.js, plus an OpenAI key or the replay provider; no database before Milestone 7 |
| NFR5 | Logs contain no ticket bodies, emails or secrets by default |
| NFR6 | Business-service failures degrade the response (unknown facts) instead of failing it |
| NFR7 | Rule thresholds, limits and retry counts are configuration with documented defaults (D9) |
| NFR8 | The workspace meets the accessibility target in D15 (proposed WCAG 2.2 AA) |

## In scope

- A FastAPI backend with Swagger documentation for developers.
- A Nuxt.js + TypeScript + Tailwind CSS agent workspace, built milestone by milestone.
- Ticket submission through the API and from synthetic datasets.
- In-process mock booking, payment and refund services over synthetic data.
- Fictional ParkFly policy documents for retrieval.
- An evaluation runner for the metrics in the [evaluation strategy](../evaluation.md).
- AI observability: per-call model, latency, token and cost records.

## Out of scope

- Real helpdesk integrations (an adapter interface is kept so one can be added later).
- Sending messages to customers, and any refund, cancellation or booking change.
- Customer contact history across tickets, so repeat contacts can't be detected.
- Multi-message conversation threads, if D14 confirms one message per ticket.
- Languages other than English.
- Team lead and operations dashboards, admin tools.
- Authentication for local use (needed before public deployment, Milestone 8).
- Any real customer data or real company system.
- Multi-agent orchestration, model fine-tuning, distributed architecture.
- React or React-based frameworks.
