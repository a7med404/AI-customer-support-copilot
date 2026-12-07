# SupportPilot workspace

Nuxt.js + TypeScript + Tailwind CSS + Nuxt UI agent workspace for SupportPilot. Components use Nuxt UI semantic colours, never raw palette classes ([ADR 0012](../../docs/adr/0012-nuxt-ui-component-library.md)); a test enforces it. It talks to the backend (`apps/api`) only through its own server proxy ([frontend integration](../../docs/api/README.md#frontend-integration)).

Requires Node.js and pnpm. The backend must be running for the health indicator to show "online".

## Setup and run

```bash
pnpm install
cp .env.example .env        # optional: change NUXT_API_BASE_URL (default http://127.0.0.1:8000)
pnpm dev                    # http://localhost:3000
```

In another terminal, start the backend from `apps/api`: `uv run uvicorn supportpilot.main:app --reload`.

## Commands

| Task | Command |
|---|---|
| Dev server | `pnpm dev` (another port: `pnpm dev --port 3456`) |
| Tests | `pnpm test` (watch mode: `pnpm test:watch`) |
| One test file | `pnpm test tests/unit/analyze-request.test.ts` |
| Lint | `pnpm lint` |
| Type check | `pnpm typecheck` |
| Regenerate API types from the backend | `pnpm api:types` |
| Check API types are up to date | `pnpm api:types:check` |
| Production build | `pnpm build` |

## Layout

```
app/
├── layouts/default.vue           # header, navigation, backend status, replay banner
├── pages/tickets/new.vue         # ticket submission page
├── components/                   # BackendStatus, ReplayModeBanner, TicketSubmissionForm
├── composables/useBackendHealth.ts
└── utils/analyze-request.ts      # form → flat analyze request mapping
server/api/v1/[...path].ts        # proxy: /api/v1/** → backend
types/api.d.ts                    # generated from the backend's OpenAPI schema (don't edit)
tests/                            # unit/ and components/ (Vitest + @nuxt/test-utils)
```
