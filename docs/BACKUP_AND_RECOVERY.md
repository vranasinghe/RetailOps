# Backup and recovery

**Date:** 2026-11-30

## What is stored

| Store | Location in local use | Compose volume |
|---|---|---|
| Application tables | `RETAILOPS_APP_DATABASE_URL` | `postgres-data`, database `retailops` |
| Dataset catalog | Under the data root | Not a Compose volume |
| MLflow | `data/mlflow/tracking.sqlite` and file artifacts | `postgres-data` database `mlflow`, volume `mlflow-artifacts` |
| Pipeline runs | `data/pipelines/runs.sqlite` | Not moved by Compose |
| Monitoring reports | `RETAILOPS_MONITORING_DB` | Not a Compose volume |
| Prefect | Local server database when started | `postgres-data` database `prefect`, volume `prefect-data` |

## What was not built

No scheduled backup, no restore drill, and no object-lock policy. Phase 09 left volume `retailops_postgres-data` after `docker compose down` without `-v`. Deleting that volume was not authorized.

## Operator copy

Stop the writers first. Copy the SQLite files and the MLflow artifact directory, or dump the PostgreSQL databases with `pg_dump` from inside the postgres container. Restore by replacing those files or loading the dump into an empty database and running `alembic upgrade head` only when the dump is behind the migration head. Do not restore over a tracking database and then run `publish` if the goal is to keep champion version 3.

A copied file is a backup only after you have opened it and read a row. That check was not automated here.
