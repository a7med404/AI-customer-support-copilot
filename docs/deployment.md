# Deployment: the public replay demo on Vercel

The public demo runs both applications on [Vercel](https://vercel.com) as two projects from this repository. It runs **in replay mode only**: no OpenAI key, so no AI spend ([ADR 0018](adr/0018-public-replay-demo-on-vercel.md)). Any deployment with live AI first needs the controls in [Security → Deployment access control](security.md#deployment-access-control).

| Vercel project | Root directory | What it is | Environment variables |
|---|---|---|---|
| `supportpilot-api` | `apps/api` | FastAPI backend, Vercel Python runtime. The entrypoint is `main:app` (`[tool.vercel]` in `pyproject.toml`) | `SUPPORTPILOT_LLM_PROVIDER=replay`, for Production and Preview. **Never** set `OPENAI_API_KEY` |
| `supportpilot-web` | `apps/web` | Nuxt workspace; Vercel detects Nuxt, nothing to configure | `NUXT_API_BASE_URL=https://<supportpilot-api domain>` (server-only: the browser never sees it) |

CLI deploys upload from the repository root, so the root `.vercelignore` decides what is sent. It must keep every local `.env` out: `apps/api/.env` can hold a real OpenAI key, and the backend reads it at runtime. The backend's data (policies, booking and payment fixtures, inbox seed, replay recordings) lives inside `apps/api` and is bundled with it.

## Known limits of this demo

- **The inbox lives in memory** (ADR 0013). Vercel runs several short-lived backend instances that don't share memory, so the inbox resets to the seed tickets, and a newly created ticket can go missing. Persistence (Milestone 6) fixes this.
- **Only the seed tickets with recordings can be analysed.** Any other ticket returns "No recorded analysis for this ticket".
- **Tickets that visitors submit can be seen by other visitors.** Share the link with that in mind (ADR 0018, consequences).

## How deployments happen

Both projects are connected to the GitHub repository and have their **Root Directory** set (`apps/api`, `apps/web`), so each builds only its own folder:

- **Git:** a push to any branch builds a preview of both projects; a push to `main` (the production branch) deploys production.
- **CLI:** run from the repository root, with `--cwd` choosing the project. The CLI must start at the root: with a Root Directory set, a CLI run from inside `apps/api` fails ("Root Directory does not exist").

## First setup, with the Vercel CLI

1. **Log in** (opens your browser): `npx vercel login`
2. **Link the repository root to both projects:** `npx vercel link --repo`. This writes `.vercel/` (git-ignored).
3. **Set each project's Root Directory** (dashboard: Settings → Build and Deployment), or with the CLI:
   `npx vercel api /v9/projects/supportpilot-api -X PATCH -f rootDirectory=apps/api`, and the same for `supportpilot-web` with `apps/web`.
4. **Backend environment**, for production and for the previews every push builds:
   `printf replay | npx vercel env add SUPPORTPILOT_LLM_PROVIDER production --cwd apps/api`, then the same with `preview`.
5. **Deploy the backend:** `npx vercel deploy --prod --cwd apps/api`. Check `https://<api domain>/api/v1/health` answers `{"status":"ok", …, "llm_provider":"replay"}`.
6. **Frontend environment:** `printf https://<api domain> | npx vercel env add NUXT_API_BASE_URL production --cwd apps/web`
7. **Deploy the frontend:** `npx vercel deploy --prod --cwd apps/web`. The sidebar should say "Backend online" and "Analysis: recorded replays".

## Changing an environment variable

Vercel gives variables to new deployments only, so redeploy after a change:

```bash
npx vercel env rm NUXT_API_BASE_URL production --cwd apps/web --yes
printf 'https://…' | npx vercel env add NUXT_API_BASE_URL production --cwd apps/web
npx vercel deploy --prod --cwd apps/web
```

Never add `OPENAI_API_KEY` to the backend: the demo must stay replay-only (ADR 0018).

## After deploying

- **Production URLs are public;** preview deployments are protected by Vercel Authentication by default.
- **Check the replay-only condition after every environment change.** The health endpoint must report `"llm_provider": "replay"`.
