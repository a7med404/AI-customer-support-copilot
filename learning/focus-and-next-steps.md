# Focus and next steps

What to understand deeply first, what's undecided, and what the next milestones will change. Status as of Milestone 3 (investigation in the API).

## Master these first

Ordered by how much of the project depends on them. If you can explain each in two minutes, with the code open, you understand SupportPilot.

1. **The trust boundaries.** AI output, verified facts, claims and policy evidence are kept apart by type and by response section.
   → [Grounding and trust levels](concepts/grounding-and-trust-levels.md). *Test yourself:* why can't a customer's "I paid €40" ever become a payment fact?
2. **The analysis pipeline.** One LLM call, then validation, then investigation, all in one request.
   → [Code walkthrough](../docs/architecture/code-walkthrough.md). *Test yourself:* what happens, step by step, when OpenAI returns broken JSON?
3. **Validating AI output.** Structured outputs plus your own validation, because valid JSON isn't correct data.
   → [Structured outputs](concepts/structured-outputs.md), [output validation](concepts/output-validation.md).
4. **Unknown is not empty.** Fact statuses and partial failures.
   → [Provenance](concepts/provenance-and-fact-statuses.md), [partial failures](concepts/partial-failures.md). *Test yourself:* what's the difference between `refunds: []` and `refund.status: unavailable`?
5. **Measuring instead of claiming.** A dataset, a baseline and metrics, before choosing a model.
   → [Evaluation](concepts/evaluation.md). *Test yourself:* why compare with a keyword baseline at all?
6. **Swappable parts.** Interfaces, the composition root, and fakes in tests.
   → [Interfaces and the composition root](concepts/interfaces-and-composition-root.md).

## Python and AI skills this project exercises

| Skill | Where to practise it |
|---|---|
| Pydantic v2 models and validators | `investigation/models.py` (the `Fact` and `PolicyEvidence` validators) → [Pydantic patterns](concepts/pydantic-patterns.md) |
| `Protocol` interfaces, and fakes in tests | `tickets/store.py`, `tests/investigation/test_investigate.py` |
| FastAPI dependencies and error handlers | `tickets/router.py`, `core/http_errors.py` → [FastAPI patterns](concepts/fastapi-patterns.md) |
| The OpenAI Responses API with a JSON schema | `providers/openai_provider.py` |
| Writing a ranking algorithm from a formula | `policies/ranking.py` → [BM25](concepts/lexical-retrieval-bm25.md) |
| Metrics: precision, recall, macro-F1, percentiles | `evaluation/metrics.py` → [Evaluation](concepts/evaluation.md) |
| Testing without real services | `tests/conftest.py` (no `.env`, no sleeps), `tests/support/` |

## Open decisions to keep in mind

- **D1 (most important):** the taxonomy's escalation rules (R1–R7), the next-action decision table and the threshold values. Until it's approved, there's no `decision` section: no final priority and no next action. The policy relevance threshold is also a placeholder (`0.0`).
- **D5:** only one model (`gpt-6-luna`, prompt `analyze-v2`) has been measured. A second candidate and a cost ceiling are needed to choose.
- **D16, D18:** who approves a draft, and how drafts are represented. Both block Milestone 4.

See the [decision trail](decision-trail.md) for how each one connects.

## What comes next

| Next | What changes | Read first |
|---|---|---|
| Milestone 3, frontend | The workspace shows verified facts, unknowns, claim markers, policies and warnings. The customer panel loses "Not connected yet" | [Investigation §7 (frontend implications)](../docs/architecture/investigation.md#7-frontend-implications-not-built-in-m31) |
| Milestone 3, decision layer (after D1) | Rules R1–R7 and the next-action table give a final priority and a next action | [Ticket taxonomy](../docs/product/ticket-taxonomy.md), [ADR 0006](../docs/adr/0006-classification-and-escalation.md) |
| Milestone 3, evaluation extension | Fact-status, claim-check, rules and next-action accuracy; policy recall at 3 | [Evaluation](../docs/evaluation.md) |
| Milestone 4 | Response drafts, editing, approval and rejection; nothing is ever sent | [Draft lifecycle](../docs/architecture/draft-lifecycle.md), [ADR 0011](../docs/adr/0011-draft-lifecycle.md) |
| Milestones 5–7 | Full evaluation and end-to-end tests; persistence and observability; deployment with authentication and a spend limit | [Roadmap](../docs/roadmap.md) |

## Known limitations worth understanding

Interviewers like these: each is a deliberate trade-off with a known fix.

- **Lexical retrieval misses synonyms.** "scratch" doesn't find "damage". The fix: measure recall first, then add synonyms or hybrid search ([BM25](concepts/lexical-retrieval-bm25.md)).
- **In-memory storage.** Tickets are lost on restart and limited to one process ([ADR 0013](../docs/adr/0013-in-memory-ticket-store.md)). PostgreSQL arrives in Milestone 6.
- **No authentication yet.** That's fine on your machine; an API key, rate limits and an OpenAI spend cap come before any public deployment ([security](../docs/security.md)).
- **A small evaluation set.** At 50 cases, a difference of one or two cases is noise ([evaluation](../docs/evaluation.md)).
