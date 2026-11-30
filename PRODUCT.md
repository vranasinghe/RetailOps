# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js App Router, TypeScript, Tailwind CSS, shadcn-style components, Recharts, Lucide, and TanStack Query in `apps/web`. The browser calls the existing FastAPI process. Confirmed by the Phase 08 request and ADR-0009.

## Users

Administrator, ML engineer, business analyst, and viewer. Each person uses one signed-in dashboard. The server enforces the role. The interface only hides actions the role cannot perform.

## Product Purpose

Show the live RetailOps API: forecasts, inventory decisions, datasets, pipelines, experiments, the model registry, monitoring, and deployments. Success is a page that matches the API, including empty and error responses.

## Positioning

The dashboard is an operator console for a forecasting system whose champion, metrics, and pipeline rows come from the API. It does not invent a score when the API has not produced one.

## Operating Context

Local demo. The API may have no application database, no stored forecast, and no monitoring report. Historical replay and synthetic inventory stay labeled as such.

## Capabilities and Constraints

Ten destinations: Overview, Demand Forecasts, Inventory Intelligence, Data Management, ML Pipelines, Experiments, Model Registry, Monitoring, Deployments, and Settings. Login uses the session cookie and CSRF header. PostgreSQL is not assumed to be running. Dark mode is out of scope until this light theme is in place.

## Brand Commitments

Name: RetailOps. Light content on `#F8FAFC`, white surfaces, navy sidebar `#0F172A`, emerald accent `#059669`. These colors are binding in the Phase 08 request and the source brief.

## Evidence on Hand

Backend behavior is in `docs/milestones/PHASE_06_REPORT.md` and `docs/milestones/PHASE_07_REPORT.md`. Champion evidence there is version 3 on the synthetic smoke dataset. The UI must not copy those numbers into the page as if they were a live query.

## Product Principles

- Show the API response, including pending and empty.
- Label synthetic inventory and replay.
- Keep authorization on the server.
- One shell for every page.
- Do not claim production readiness from the screen.

## Accessibility & Inclusion

Keyboard login and navigation are required. Text on the specified surfaces must meet contrast for body copy. Dialogs are named and dismissible from the keyboard.
