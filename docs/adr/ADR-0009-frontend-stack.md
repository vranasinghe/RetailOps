# ADR-0009: Next.js 16, React 19, and Node.js 24

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Implemented in `apps/web` on Next.js 16.4.6, React 19.3.0, and Tailwind CSS 4.3.3. The machine used for Phase 08 ran Node.js 24.16.0, not the 24.22.3 image named below.

## Context

The dashboard is a Next.js, React, and TypeScript application using Tailwind CSS, shadcn/ui, Recharts, TanStack Query, React Hook Form, and Zod. On 30 November 2026:

- Next.js stable is 16.4.6 (9 November 2026). Next.js 16 requires Node.js 20.9 or newer and TypeScript 5.1 or newer. Turbopack is the default build tool. The App Router is the current routing model.
- Next.js 16.4 ships with React 19.3. The exact React patch is pinned when the app is scaffolded in Milestone 01, from the npm registry, together with matching `@types/react`.
- `create-next-app` in the 16.4.6 line pins Tailwind CSS 4.3.3. The npm `latest` tag has also been reported at 4.3.5. Milestone 01 uses the version the official scaffolder writes, then records it in the lockfile.
- Node.js 26.13.1 is the newest LTS (11 November 2026). Node.js 24.22.3 and 22.23.5 are also LTS. Node.js 26 entered LTS this month. Next.js documents a minimum, not a test result on Node.js 26.

The visual design is specified: light content surface `#F8FAFC`, navy sidebar `#0F172A`, emerald accent `#059669`. Dark mode waits until the light theme is complete.

## Decision

- Scaffold `apps/web` with Next.js 16.4.6, the App Router, TypeScript, and the Tailwind version the official scaffolder selects.
- Run it on **Node.js 24.22.3** in Docker (`node:24.22.3`) and in CI.
- Add shadcn/ui, Recharts, TanStack Query, React Hook Form, and Zod only when the first page that needs them is built. Milestone 01 ships a shell and health view, not the ten product pages.
- The browser calls the FastAPI `/api/v1` origin configured by environment. It does not embed forecast numbers.
- Node.js 26 is an upgrade candidate after a documented `next build` on that runtime.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Node.js 26.13.1 | Newest LTS, but too new to assume Next.js 16.4 compatibility without a build. |
| Node.js 22 | Still LTS and safe. Node.js 24 has a longer remaining overlap with current Next.js releases and is already a year into its line. |
| Pages Router | The App Router is the documented default for new Next.js 16 apps. |
| A separate design system package | Unnecessary for one dashboard shell. |

## Consequences

- Milestone 08 owns the ten pages, accessibility, and browser tests.
- Frontend auth is a reflection of server permissions. Route guards are not the authorization boundary.
