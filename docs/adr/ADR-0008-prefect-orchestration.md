# ADR-0008: Prefect 3.9 for workflow orchestration

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Implemented on Prefect 3.9.5. The local server uses SQLite. `infrastructure/compose.prefect.yaml` is prepared for the `prefect` database and was not started. FastAPI is pinned to `>=0.150,<0.151` because Prefect 3.9.5 cannot be installed beside FastAPI 0.165.0.

## Context

Nine workflows must be retried, timed out, logged, and protected from duplicate retraining. The brief names Prefect. Prefect 3.9.5 (24 November 2026) supports Python 3.11 through 3.15 and does not follow strict SemVer: a minor release can remove a deprecated API.

The self-hosted server defaults to SQLite. That is acceptable for a single-process experiment and weak for a compose stack that restarts.

## Decision

Pin **Prefect 3.9.5** for the server, worker, and flow code. Keep those three on the same version. Prefect's own compatibility rule is that a client may be older than the server and should not be newer.

Point the self-hosted server at the `prefect` database on PostgreSQL 18.7 when the MLOps profile is on.

The application database stores a pipeline run id, a Prefect flow-run id, status, and artifact references. It does not copy every task log. Logs are read from Prefect on demand.

Concurrency:

- A retraining flow uses a Prefect concurrency limit of 1 for the deployment name `retraining`.
- The API records an idempotency key. A second POST with the same key returns the existing run.
- Drift detection creates a retraining *request*. It does not deploy a model.

Flows live in `pipelines/flows` and call `ml` functions. Business rules such as quality gates stay in `ml` so they can be unit-tested without a Prefect server.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Prefect Cloud | Adds an account and a network dependency for a local portfolio demo. Self-hosted is the default. Cloud remains an operator choice later. |
| Celery plus cron | Another broker and no flow-run UI. The brief already selected Prefect. |
| GitHub Actions as the trainer | Fine for CI checks. Poor fit for a long-lived schedule and a pause/resume replay inside the product. |
| Prefect 2 | Superseded by the 3.x line. New work starts on 3.9. |

## Consequences

- Milestone 05 upgrades Prefect only by reading that minor's release notes and re-running the flow contract tests.
- A worker outage leaves the application run in `running` until a reconciler marks it failed or resumes it. That reconciler is in scope for Milestone 05.
