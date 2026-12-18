# Deployment guide

For the private CI rehearsal with a restricted database role, follow the [remediation report](reports/RELEASE_REMEDIATION.md). This profile is disposable and has no published ports.

For isolated object storage use [Phase 16 staging](deployment/LOCAL_DEPLOYMENT.md). See the [cloud plan](deployment/CLOUD_DEPLOYMENT.md) and [current operations guide](operations/PHASE_17.md). The base Compose instructions below cover the earlier workstation profile.

**Date:** 2026-11-30  
**Scope:** A workstation. No cloud account, image registry, or DNS change is required or performed.

## Local process

Follow the root `README.md` from `uv sync` through the API and the console. That path does not need Docker. Readiness stays `not_configured` until `RETAILOPS_DATABASE_URL` points at a reachable PostgreSQL server.

Application tables need `RETAILOPS_APP_DATABASE_URL` and `alembic upgrade head`. Alembic reads that variable before `alembic.ini`.

## Compose core

```powershell
$env:RETAILOPS_POSTGRES_PASSWORD = "<local password>"
docker compose -f infrastructure/compose.yaml --profile core up --build
```

Expected services: `postgres`, `migrate`, `api`, `web`. Health checks are `pg_isready` for PostgreSQL, `/health/live` for the API, and `/login` for the web image. Ports `8000` and `3000` bind to `127.0.0.1`. If either port is already taken, stop the other process or change the host port in a local override that you do not commit. Phase 09 found Python 3.14 already listening on port 8000 and used a temporary override on 8002 and 3002. That override file was deleted. The committed file still uses 8000 and 3000.

`RETAILOPS_DEMO_MODE` defaults to `false` in the API service. Set it to `true` only for a read-only demonstration, and leave `RETAILOPS_ADMIN_USERNAME` and `RETAILOPS_ADMIN_PASSWORD` empty on that process.

## Other profiles

| Profile | Services | Extra environment |
|---|---|---|
| tracking | mlflow, and postgres from core | Postgres password |
| artifacts | minio, minio-init | `RETAILOPS_MINIO_ROOT_USER`, `RETAILOPS_MINIO_ROOT_PASSWORD` |
| orchestration | prefect, and postgres | Postgres password |
| training | training-worker | Also start orchestration. The worker does not launch a training flow by itself. |
| monitoring | prometheus, grafana | `RETAILOPS_GRAFANA_ADMIN_PASSWORD` |

Phase 09 built `retailops-api:local`, `retailops-web:local`, and `retailops-mlflow:local`. It started only the core profile. MinIO and Prometheus tags were not pull-verified. If a later start fails on a tag, replace the tag from a successful pull rather than treating the profile as running.

## What this guide does not do

It does not push an image, create a hosted database, or attach a domain. Those steps need a separate authorization.
