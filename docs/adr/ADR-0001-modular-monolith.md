# ADR-0001: Modular monolith with a small set of infrastructure services

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Proposed. No services exist yet.

## Context

RetailOps AI must cover ingestion, validation, training, registry, serving, monitoring, and a dashboard. The brief asks for clear boundaries and warns against adding technologies only to lengthen a portfolio list. A large microservice fleet would multiply deployment, auth, and failure modes before any model exists.

## Decision

Build one Python application and one Next.js application. Keep machine-learning code in an importable `ml` package with no HTTP framework. Keep workflow definitions in `pipelines`, which call the `ml` package. Run PostgreSQL, and later MLflow, Prefect, Prometheus, and Grafana, as separate processes in Docker Compose.

The FastAPI process is a modular monolith. Domain modules (`auth`, `datasets`, `forecasts`, `inventory`, `experiments`, `models`, `pipelines`, `monitoring`, `deployments`, `audit`) own their schemas and routes. They communicate through service functions and the database, not through ad hoc cross-imports of private helpers.

Compose profiles separate a lightweight core (`postgres`, `api`, `web`) from MLOps and observability profiles so local development and CI do not start the full stack.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| One process that also embeds the Next.js UI | Mixes Python and Node release cycles and makes frontend tests depend on the API runtime. |
| A microservice per domain module from day one | Splits transactions and local debugging before the domain model is proven. |
| Notebook-only research workspace | Cannot meet API, audit, registry, or dashboard requirements. |

## Consequences

- Cross-module database access goes through documented repositories.
- Long-running training is a Prefect flow or a background job, never a blocking HTTP request.
- Kubernetes, Kafka, Feast, Terraform, and OpenTelemetry stay out of the MVP. They can be reconsidered only after the core path is stable.
- Milestone 01 creates the directories. This ADR does not create them.
