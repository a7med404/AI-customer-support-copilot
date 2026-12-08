# Start here

Your map of SupportPilot, for learning from it. Open the repository folder as an Obsidian vault: these notes link to the project's own docs, so the graph view shows how everything connects.

## What SupportPilot is

An AI copilot for support agents at ParkFly, a fictional airport-parking company, using synthetic data only.
- The agent opens a ticket, and SupportPilot reads it (AI), looks up the real booking and payment (business services), finds the relevant policies (retrieval) and warns about what to double-check.
- The agent stays in charge: nothing is sent, refunded or cancelled by the system ([human in the loop](concepts/human-in-the-loop.md)).

The core idea to remember: **the AI interprets, code decides, records are the truth.** Every piece of the response says where it came from and how far to trust it ([grounding and trust levels](concepts/grounding-and-trust-levels.md)).

## Read in this order

1. [Product brief](../docs/product/brief.md): the problem and who it's for.
2. [Architecture overview](../docs/architecture/overview.md): the big picture and the folder layout.
3. [Code walkthrough](../docs/architecture/code-walkthrough.md): **the most useful single page.** It follows one ticket through the code, file by file.
4. [Grounding](../docs/architecture/grounding.md): how AI output, facts and policies are kept apart.
5. [Investigation design](../docs/architecture/investigation.md): facts, claims, policies and partial failures.
6. [Analyze API contract](../docs/api/tickets-analyze.md): what the API promises, with examples.
7. [Evaluation](../docs/evaluation.md): how AI quality is measured, not claimed.
8. [Decision trail](decision-trail.md) and [focus and next steps](focus-and-next-steps.md).

## What leads to what: one analysis

```
Agent clicks "Analyse ticket"
  → Nuxt page → Nuxt server proxy → FastAPI router            (tickets/router.py)
  → use case: record_analysis                                  (tickets/use_cases.py)
      → AI reads the ticket text, one LLM call                 (interpretation/analyze.py → providers/)
      → the output is validated and normalised                 (interpretation/output_validation.py)
      → investigation, no LLM                                  (investigation/investigate.py)
          → which booking reference?   → booking → payment, refunds   (bookings/, payments/)
          → claims checked against records                    (investigation/rules.py)
          → relevant policies                                  (policies/)
  → stored on the ticket, returned in sections, each with its source
```

Each arrow is explained in the [code walkthrough](../docs/architecture/code-walkthrough.md).

## Concept notes

Each note covers what the concept is, why SupportPilot needs it, where it lives, and the common mistakes.

**AI engineering**
- [Structured outputs](concepts/structured-outputs.md): making the model return data you can validate.
- [Output validation and normalisation](concepts/output-validation.md): never trust valid JSON.
- [Prompts and prompt injection](concepts/prompts-and-injection.md): versioned prompts, untrusted customer text.
- [Retries and failure handling](concepts/retries-and-failures.md): which failures to retry, and how often.
- [Replay provider](concepts/replay-provider.md): keyless demos and deterministic tests.
- [Cost and token tracking](concepts/cost-and-tokens.md): what every analysis costs.
- [Evaluation](concepts/evaluation.md): measuring AI quality with a dataset and a baseline.
- [Lexical retrieval (BM25)](concepts/lexical-retrieval-bm25.md): finding policy passages without embeddings.

**Trust and correctness**
- [Grounding and trust levels](concepts/grounding-and-trust-levels.md): AI, records, rules and policies kept apart.
- [Provenance and fact statuses](concepts/provenance-and-fact-statuses.md): verified, not found, not looked up, unavailable.
- [Claim checks](concepts/claim-checks.md): what the customer says, compared with the records.
- [Partial failures](concepts/partial-failures.md): one source down never discards the rest.
- [Human in the loop](concepts/human-in-the-loop.md): the agent decides; the system advises.

**Python and backend craft**
- [Interfaces and the composition root](concepts/interfaces-and-composition-root.md): swappable providers and services.
- [Pydantic v2 patterns](concepts/pydantic-patterns.md): contracts that refuse bad data.
- [FastAPI patterns](concepts/fastapi-patterns.md): thin routes, dependencies, one error format.

## Where things live

| You want… | Look in |
|---|---|
| The rules of the business (labels, escalation) | [Ticket taxonomy](../docs/product/ticket-taxonomy.md) |
| Why something was decided | [ADRs](../docs/adr/) and [open decisions](../docs/open-decisions.md) |
| What a word means | [Glossary](../docs/glossary.md) |
| Security and privacy rules | [Security](../docs/security.md), [data and privacy](../docs/product/data-and-privacy.md) |
| What's done and what's next | [Roadmap](../docs/roadmap.md), [focus and next steps](focus-and-next-steps.md) |
| Backend code | `apps/api/`, one folder per feature ([ADR 0015](../docs/adr/0015-flat-feature-folders.md)) |
| Frontend code | `apps/web/app/` |
| Evaluation data and reports | `evaluation/` ([ADR 0016](../docs/adr/0016-data-lives-with-its-owner.md)) |
