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

## Design

"Wayfinding for trust": like airport signs, each workspace section starts with a sign plate whose colour says where its information comes from, before the agent reads it. Black: the customer's ticket. Yellow: AI interpretation. Green: verified business data. Blue: policy. White with a black border: escalation rules. Grey: no data yet. Each colour is used only for its source, and the plate's text label carries the meaning on its own.

- Tokens (plate colours, page colour, typeface) are in `app/assets/css/main.css`; Nuxt UI's semantic colours are in `app/app.config.ts`; the source-to-plate mapping is `app/utils/sources.ts`.
- Label colours (`app/utils/label-styles.ts`), so a ticket reads at a glance. Colour has exactly two jobs, always with an icon and the text label, never colour alone:
  - **priority severity:** urgent red, high orange, normal blue, low grey;
  - **category family:** bookings indigo, money violet, at the car park teal, incidents rose, other grey (registered as theme colours `booking`, `money`, `onsite`, `incident`).

  Intent and sentiment are neutral badges with icons. Sentiment is never coloured: an angry customer isn't an urgent ticket. Sign-plate colours keep their own meaning (where information comes from) and are not reused for labels.
- Liquid glass (`.glass`) only on chrome that floats over scrolling content (the toolbar, the mobile drawer), never on reading surfaces; solid under `prefers-reduced-transparency`.
- One typeface, Atkinson Hyperlegible Next, self-hosted from npm (no third-party requests).
- Codes such as booking references use tabular figures, not monospace. Labels are sentence case.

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
