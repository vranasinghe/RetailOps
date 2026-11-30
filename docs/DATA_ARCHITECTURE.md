# Data architecture

**Date:** 2026-11-30

Raw files stay inside the data root. Ingestion writes a catalog SQLite database and a report. It does not rewrite the raw file. Feature rows for pipeline `phase03.1` are derived at a forecast origin from lags, a calendar join, and an as-of price.

The application database holds users, sessions, login attempts, audit events, forecast jobs, forecast rows, inventory positions, deployment requests, and pipeline request rows. Dataset versions, model versions, and Prefect run ids are strings, not foreign keys into MLflow or Prefect. See [docs/database/ER.md](database/ER.md).

Pipeline execution state is a separate SQLite file, default `data/pipelines/runs.sqlite`. Monitoring reports use `RETAILOPS_MONITORING_DB` when set.

MLflow tracking on this workstation is `data/mlflow/tracking.sqlite` with file artifacts. Compose can point MLflow at PostgreSQL database `mlflow` and volume `mlflow-artifacts`. That Compose service was not started. MinIO is a prepared bucket and is not the artifact backend.

Column definitions for the observation panel are in [docs/DATA_DICTIONARY.md](DATA_DICTIONARY.md).
