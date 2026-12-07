# 0001. Record architecture decisions

- **Status:** accepted
- **Date:** 2026-12-06

## Context

SupportPilot is starting from an empty repository. Early choices (who the product serves, how it integrates with a helpdesk, which LLM and retrieval approach, which stack) will shape everything after them. Without a record, those choices get re-argued and the reasons behind them are lost.

## Decision

We record significant decisions as Architecture Decision Records in `docs/adr/`, one Markdown file per decision, numbered in order (`NNNN-short-title.md`) and based on [the template](0000-template.md).

- A decision is significant if it is hard to reverse, affects more than one component, or constrains the product.
- New ADRs start as **proposed** and become **accepted** once agreed.
- An accepted ADR is not rewritten. To change it, write a new ADR that supersedes it and update the old one's status.

## Alternatives

- **No formal record (decisions live in PRs and chat).** No overhead, but the reasoning is scattered and hard to find later.
- **One running design document.** Easy to read at first, but it mixes current and outdated thinking and has no clear history of individual decisions.

## Consequences

- Every significant decision costs a short document.
- Newcomers, human or AI, can find why the system looks the way it does.
- Reviews of an architectural change should include the ADR it adds or supersedes.
