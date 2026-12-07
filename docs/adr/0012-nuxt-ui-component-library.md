# 0012. Nuxt UI as the workspace component library

- **Status:** accepted (owner decision D13, 2026-12-07)
- **Date:** 2026-12-07
- **Refines:** [ADR 0010](0010-nuxt-agent-workspace.md), which named Nuxt UI as the proposed component library.

## Context

The workspace so far (Milestone 1 and the analysis view) is built with Tailwind CSS only: 13 components styled with raw palette classes. The next views need richer components:

- the inbox: a table with sorting, filters and status badges;
- the draft flow in Milestone 4: editing, dialogs and notifications.

The accessibility target is WCAG 2.2 AA (D15), and building accessible tables, dialogs and toasts by hand is slow and easy to get wrong.

A spike on 2026-12-07 checked the fit with the current workspace:

- **Compatibility:** Nuxt UI 4.13.1 installs on Nuxt 4.7 and Tailwind CSS 4.
- **Tests:** after replacing the submit button with `UButton`, all 76 frontend tests, lint and type checking passed unchanged.
- **Bundle size:** the client bundle grew from about 102 KB to about 190 KB gzipped.
- **Network:** Nuxt UI brings `@nuxt/fonts` and `@nuxt/icon`, which can fetch fonts and icons from third parties.

## Decision

Use **Nuxt UI** (v4) as the component library of the agent workspace.

- Nuxt UI's module provides Tailwind CSS and replaces the separate `@tailwindcss/vite` plugin. The app is wrapped in `UApp`.
- Components use Nuxt UI's semantic colours (`text-muted`, `bg-elevated`, `border-default`, …), not raw palette classes, so there is one visual system and theming stays in one place.
- **No third-party requests from the workspace:** fonts aren't downloaded from external providers, and icons come from a locally installed collection (`lucide`), not the Iconify API.
- The existing 13 components are migrated in one task before any new view is built, so the workspace never mixes two styling systems.
- The workspace's existing rules still hold:
  - customer and LLM text are rendered as text, never as HTML (no `v-html`, including in Nuxt UI slots);
  - the frontend computes no business rules;
  - API types come from the generated OpenAPI types.

## Alternatives

- **Reka UI (headless) styled with our own Tailwind.** Same accessible primitives Nuxt UI is built on, and a smaller bundle. But every component needs its own design and styling, which slows every view.
- **Plain Tailwind (status quo).** Smallest bundle and no new dependency. But accessible tables, dialogs, menus and toasts must be built and tested by hand, at more risk to the WCAG target.

## Consequences

- **Faster views:** the inbox and draft views use ready, accessible components (table, badge, modal, toast, form fields).
- **Bundle size:** about 88 KB more gzipped JavaScript and CSS. That's acceptable for an internal tool used all day; revisit if the workspace is ever served to customers.
- **Migration task:** convert the 13 components to Nuxt UI components and semantic colours, keeping the existing tests passing. Tests that select by role or text should not need to change; tests that select by raw Tailwind classes would.
- **Configuration:** fonts and icons must be configured to stay local, with the icon collection installed as a dependency.
- **Lock-in:** we depend on Nuxt UI's release cycle and conventions (the `ui` prop, theme slots). Upgrades are tracked like any other dependency.
