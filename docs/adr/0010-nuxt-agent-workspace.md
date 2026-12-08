# 0010. Nuxt.js + TypeScript agent workspace as a core part of the product

- **Status:** accepted (owner decision), except the items marked *proposed* below; the component library (D13) is decided in [ADR 0012](0012-nuxt-ui-component-library.md)
- **Date:** 2026-12-06
- **Supersedes:** the consequence in [ADR 0003](0003-standalone-api-with-adapters.md) that "there is no agent UI in the MVP; Swagger is the demo surface", and open decision D8

## Context

SupportPilot's users are support agents. Earlier documents treated Swagger as the MVP's working surface and postponed any UI to the final milestone (D8). The owner has decided that SupportPilot is a full-stack product: agents work in a dedicated workspace, and Swagger is a developer tool only. The handling-time study and draft-acceptance ratings in the [evaluation strategy](../evaluation.md) also need a realistic working surface.

## Decision

**Decided by the owner:**

- The frontend is a core product requirement, built incrementally alongside the backend, not postponed.
- **Nuxt.js with TypeScript** and **Tailwind CSS**. **React is not used**, nor React-based frameworks.
- Swagger (FastAPI's OpenAPI UI) remains, as a developer tool, not the end-user interface.
- The agent workspace eventually includes: ticket inbox and list; ticket details and the customer's message; AI summary, classification, sentiment and priority; verified booking and payment information; relevant policies; recommended next action; a suggested response with editing, approval and rejection.
- No frontend feature is built before the API contract it uses is defined and approved.
- Keep the interface focused: no dashboards, complex administration or functionality beyond the agent workspace.
- **A monorepo with independent applications:** `apps/api/` (FastAPI backend) and `apps/web/` (Nuxt workspace), plus shared `data/`, `docs/` and `scripts/` at the root (D17; layout in the [architecture overview](../architecture/overview.md#repository-layout)).
- **Ownership:** the backend owns business rules, AI orchestration, verified facts and approval validation. The frontend owns presentation, user interactions and API communication. Business rules are not duplicated in TypeScript.
- **Frontend–backend integration (D12):** the browser calls the Nuxt app; Nuxt server routes proxy `/api/v1/**` to the backend, whose URL and key are server-only configuration; TypeScript types are generated from the backend's OpenAPI schema with `openapi-typescript` and checked for staleness ([frontend integration](../api/README.md#frontend-integration)).
- **Frontend tooling (D15):** pnpm; ESLint via the official Nuxt module; TypeScript type checking; Vitest with `@nuxt/test-utils` for unit and component tests; Playwright for end-to-end tests; WCAG 2.2 AA as the accessibility target.
- **Approved means approved inside SupportPilot.** The workspace has no send action.

**Follows from accepted decisions:**

- The workspace **displays** backend results; it never computes priority, escalation, next action or any business rule ([ADR 0004](0004-grounding-and-untrusted-input.md), [ADR 0007](0007-single-llm-call-deterministic-decisions.md)). Business logic stays in the backend, so it is tested once and evaluated once.
- The workspace keeps trust levels visible: AI interpretation, verified facts, policies and deterministic decisions are presented as distinct, labelled areas; unknown facts are shown as unknown, never hidden.
- Customer text and LLM text are rendered as plain text. Rendering them as HTML (for example `v-html`) is not allowed ([Security](../security.md)).
- Two applications (a Nuxt frontend and a FastAPI backend) in one repository are a frontend and its API, not microservices; `CLAUDE.md`'s exclusion of microservices still holds for the backend.

**Proposed (awaiting the owner):**

- **Nuxt UI** as the component library (D13). Not a blocker: Milestone 1 uses Tailwind only, and Nuxt UI is added once confirmed.

## Alternatives

- **Swagger only until the final milestone** (the previous plan). Less work early, but agents' real workflow would be designed last, and every earlier milestone would be validated without the people who use it.
- **A React-based frontend (React, Next.js).** Excluded by the owner.
- **Server-rendered templates from FastAPI.** One application, but a poor fit for an interactive workspace with editing and approval.

## Consequences

- Each backend milestone that adds API capability also delivers the matching workspace view, so milestones need frontend exit criteria and frontend tests.
- The ticket inbox needs a way to list and fetch tickets, which the stateless analyze endpoint doesn't provide. Ticket storage before the persistence milestone is a new decision (D11).
- Approval in the workspace needs an approver identity even without authentication (D16).
- The handling-time study (D8's original question) can use the workspace.
- A second toolchain (Node.js) joins uv; contributors need both.
