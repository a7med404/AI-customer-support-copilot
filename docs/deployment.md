# Deployment: the public replay demo on Vercel

The public demo runs both applications on [Vercel](https://vercel.com) as two projects from this repository. It runs **in replay mode only**: no OpenAI key, so no AI spend ([ADR 0018](adr/0018-public-replay-demo-on-vercel.md)). Any deployment with live AI first needs the controls in [Security → Deployment access control](security.md#deployment-access-control).

| Vercel project | Root directory | What it is | Environment variables |
|---|---|---|---|
| `supportpilot-api` | `apps/api` | FastAPI backend, Vercel Python runtime. The entrypoint is `main:app` (`[tool.vercel]` in `pyproject.toml`) | `SUPPORTPILOT_LLM_PROVIDER=replay`. **Never** set `OPENAI_API_KEY` |
| `supportpilot-web` | `apps/web` | Nuxt workspace; Vercel detects Nuxt, nothing to configure | `NUXT_API_BASE_URL=https://<supportpilot-api domain>` (server-only: the browser never sees it) |

What each project uploads is controlled by its `.vercelignore` (no `.venv`, tests or build output). The backend's data (policies, booking and payment fixtures, inbox seed, replay recordings) lives inside `apps/api` and is bundled with it.

## Known limits of this demo

- **The inbox lives in memory** (ADR 0013). Vercel runs several short-lived backend instances that don't share memory, so the inbox resets to the seed tickets, and a newly created ticket can go missing. Persistence (Milestone 6) fixes this.
- **Only the seed tickets with recordings can be analysed.** Any other ticket returns "No recorded analysis for this ticket".
- **Tickets that visitors submit can be seen by other visitors.** Share the link with that in mind (ADR 0018, consequences).

## First deployment, with the Vercel CLI

Each app is self-contained, so each is linked and deployed from its own folder with `--cwd`. Only that folder is uploaded, minus its `.vercelignore` entries. Linking writes `.vercel/` and a `.env.local` holding a Vercel token; both are git-ignored and never uploaded.

1. **Log in** (opens your browser): `npx vercel login`
2. **Backend:**
   - `npx vercel link --yes --project supportpilot-api --cwd apps/api`
   - `printf replay | npx vercel env add SUPPORTPILOT_LLM_PROVIDER production --cwd apps/api`
   - `npx vercel deploy --prod --cwd apps/api`
   - Check `https://<api domain>/api/v1/health` answers `{"status":"ok", …, "llm_provider":"replay"}`.
3. **Frontend:**
   - `npx vercel link --yes --project supportpilot-web --cwd apps/web`
   - `printf https://<api domain> | npx vercel env add NUXT_API_BASE_URL production --cwd apps/web`
   - `npx vercel deploy --prod --cwd apps/web`
   - Open it. The sidebar should say "Backend online" and "Analysis: recorded replays".

Run the same `deploy --prod` commands to publish a change.

**Alternative, the dashboard:** import the GitHub repository twice, setting the root directory to `apps/api` and `apps/web`, with the same environment variables. Vercel then redeploys on every push.

## After deploying

- **Production URLs are public;** preview deployments are protected by Vercel Authentication by default.
- **Check the replay-only condition after every environment change.** The health endpoint must report `"llm_provider": "replay"`.
