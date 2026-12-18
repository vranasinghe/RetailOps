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

## Recovery procedures

For the isolated VM overlay use [encrypted backups and restoration](operations/BACKUP_AND_RESTORE.md) and the [incident checklist](operations/DISASTER_RECOVERY_RUNBOOK.md). The Phase 16 synthetic restore succeeded on a cached local host. Scheduling, off-site storage and large-data recovery still require verification.

For a file-backed workstation, stop all writers and take a consistent private copy of the database including any SQLite journals, catalog and artifact directories. Restore into a separate directory. Verify schema, record counts, digests and a known prediction before changing service configuration. Do not republish as a recovery step.
