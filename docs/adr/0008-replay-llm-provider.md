# 0008. Replay LLM provider for keyless demos and deterministic tests

- **Status:** accepted (owner decision D4)
- **Date:** 2026-12-06

## Context

SupportPilot is a public portfolio project. [ADR 0003](0003-standalone-api-with-adapters.md) lets anyone run the demo with the repository and an OpenAI key. Requiring a paid key stops many visitors from trying it, and real LLM calls make integration tests slow, costly and non-deterministic.

## Decision

Add a second implementation of the LLM provider interface: a **replay provider** that returns recorded, schema-valid responses for known tickets.

- Recordings are made from real runs against the OpenAI provider, stored in the repository's `data/recordings/` folder with the model, prompt version and taxonomy version they came from.
- Lookup is by a hash of the normalised ticket text plus prompt version. An unknown ticket returns an explicit "no recording" error, never a made-up analysis.
- The provider is chosen by configuration. Responses in replay mode carry `meta.model = "replay:<original model>"` so nobody mistakes them for live results.
- Integration tests use the replay provider (or a fake returning deliberately malformed output) so they never call OpenAI.

This extends ADR 0003: running with an OpenAI key stays supported and is the only way to analyse new tickets.

## Alternatives

- **Require a key.** Simplest, but limits who can try the demo.
- **A hosted demo paid by the owner.** Live results for everyone, but ongoing cost and abuse exposure (see D7).
- **Hand-written fake responses only.** Fine for unit tests, but unrealistic for a demo.

## Consequences

- Visitors can explore the demo tickets for free; only recorded tickets work in replay mode.
- Recordings go stale when the prompt or taxonomy changes, and must be regenerated; the version check makes staleness visible.
- Evaluation results must never be computed in replay mode, because they would only re-measure old outputs. The evaluation runner refuses replay mode.
