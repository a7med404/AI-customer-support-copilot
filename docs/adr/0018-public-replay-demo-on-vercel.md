# 0018. A public replay-only demo on Vercel

- **Status:** accepted (owner decision, 2026-12-09). Adds an exception to the deployment rule in [Security](../security.md#deployment-access-control) (D7) for replay-only demos.
- **Date:** 2026-12-09

## Context

The owner wants a public demo of both applications on Vercel. The security rule (D7) says a public deployment needs three controls first:
- an API key on every request;
- per-key rate limiting;
- an OpenAI spend cap.

None exists yet. The same rule names the keyless replay demo as a case needing its own decision.

The backend keeps tickets in memory (ADR 0013, "one process only"). On Vercel it runs as serverless functions: instances start and stop on demand, and as far as Vercel's docs show, they don't share memory.

## Decision

A **public demo is allowed without D7's three controls**, on these conditions:

1. **Replay only.** The backend runs with `SUPPORTPILOT_LLM_PROVIDER=replay` and **no** `OPENAI_API_KEY` in its environment. Every analysis is a recorded answer, so the deployment can't spend money. Setting a key or the `openai` provider turns it into a live deployment, and D7 applies in full.
2. **Synthetic data only.** The demo shows the synthetic inbox. Visitors can submit tickets, which other visitors may see. Such a ticket can't be analysed in replay mode, because it has no recording.
3. **The in-memory inbox is accepted as unreliable here.** A ticket created by one instance may be missing from the next request, and every restart resets the inbox to the seed tickets. It's fixed properly by persistence (Milestone 6), not by this deployment.
4. **Both applications on Vercel,** as two projects from one repository: `apps/api` (Python runtime, FastAPI) and `apps/web` (Nuxt). The workspace reaches the backend only through its own server proxy (D12), using `NUXT_API_BASE_URL`.

## Alternatives

- **Private deployment** behind Vercel's Deployment Protection. It's safe under D7 without an exception, but isn't a public demo.
- **Build D7's controls first.** That's required for live AI; it's unnecessary when nothing can spend money.
- **Backend on a single-process host** (for example Render or Cloud Run with one instance). The inbox would be reliable, but it's a second provider; the owner chose Vercel for both.

## Consequences

- **The demo costs nothing to run in AI calls** and needs no secrets.
- **Visitors may see an inbox that changes or resets**, and a newly created ticket can disappear. The ticket view handles a missing ticket with "Ticket not found".
- **Free-text submissions are visible to other visitors.** Follow-up recommended before sharing the link widely: a notice on the new-ticket page ("public demo: don't enter real personal data"), or switching ticket creation off in the demo.
- **Anyone can call the backend's API directly.** In replay mode that can't cause spend, and the store refuses new tickets above 1,000.
- **Switching on live AI** means building D7's three controls first.
