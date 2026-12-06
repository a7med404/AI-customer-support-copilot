# 0003. Standalone FastAPI service, with adapters for future integrations

- **Status:** accepted
- **Date:** 2026-12-06

## Context

Support teams usually work in a helpdesk such as Zendesk. Integrating with one in the MVP would need accounts, webhooks and a vendor sandbox, and would make the public portfolio demo depend on a third party. See [MVP scope](../product/mvp-scope.md).

## Decision

The MVP is a standalone service with REST APIs built on FastAPI, documented through its generated Swagger/OpenAPI page. Tickets enter through the API or from synthetic datasets.

Two boundaries are kept as interfaces so they can be swapped later:
- **Ticket source and sink:** the core works with SupportPilot's own ticket model. A future helpdesk adapter (for example a simulated Zendesk) translates to and from it.
- **Business data:** booking, payment and refund lookups go through interfaces. The MVP implementations are in-process mocks over synthetic data files; whether to expose them as HTTP services is an [open decision](../open-decisions.md).

## Alternatives

- **Integrate with a real helpdesk now.** More realistic, but slower, depends on a vendor, and makes the public demo harder to run.
- **Build a full helpdesk UI.** Visually richer, but spends the MVP on ticketing features that aren't the product's value.

## Consequences

- Anyone can run and explore the demo with only the repository and an LLM API key.
- There is no agent UI in the MVP; Swagger is the demo surface. Whether to add a minimal UI is an open question.
- Adapter interfaces must stay small; designing them around one vendor's data model is the risk to avoid.
