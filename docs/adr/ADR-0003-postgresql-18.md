# ADR-0003: PostgreSQL 18.7 for application, MLflow, and Prefect metadata

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Application tables and Alembic revisions exist. Tests upgrade SQLite. PostgreSQL 18.7 has not been created or smoke-tested. Compose files remain unstarted.

## Context

PostgreSQL 19.0 was released on 19 November 2026. The official Docker tag `postgres:19.0` exists. SQLAlchemy 2.1 and Alembic 1.20 support modern PostgreSQL, but MLflow 3.18 and Prefect 3.9 have not been smoke-tested against PostgreSQL 19 in this workspace.

PostgreSQL 18 changed the image data directory. For 18 the image uses `/var/lib/postgresql/18/docker`, and the volume mount point is `/var/lib/postgresql`. A compose file written for PostgreSQL 17 paths will not come up cleanly on 18 or 19.

## Decision

Use the official image **`postgres:18.7`** for local and CI databases.

Create three logical databases on that one server:

| Database | Owner of truth |
|---|---|
| `retailops` | Application data, approvals, audit, forecast records |
| `mlflow` | MLflow tracking and registry metadata |
| `prefect` | Prefect server metadata when the MLOps profile is enabled |

The lightweight core profile starts PostgreSQL with `retailops` only. MLflow and Prefect databases are created when those profiles are enabled.

SQLAlchemy URLs use the explicit driver `postgresql+psycopg://`. SQLAlchemy 2.1 defaults a bare `postgresql://` URL to psycopg 3, and the explicit form keeps that choice visible. Alembic 1.20.1 requires SQLAlchemy 2.0 or newer.

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| PostgreSQL 19.0 | Eleven days old on the planning date. Revisit after a documented smoke test. |
| PostgreSQL 17 | Supported, but 18.7 is the current previous-major image and is the version whose volume layout we must learn anyway. |
| SQLite for the application | Conflicts with the requirement to use PostgreSQL, migrations, and concurrent services. SQLite remains acceptable only inside unit tests that do not claim PostgreSQL behavior. |
| A separate PostgreSQL container per tool | More memory for a local demo. Separate databases provide isolation without extra servers. |

## Consequences

- Volume documentation must use the PostgreSQL 18 path.
- Application tables do not duplicate MLflow or Prefect rows. Those systems are referenced by external ids.
- Moving to PostgreSQL 19 is a later, explicit migration, not an image-tag float.
