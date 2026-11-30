# ADR-0013: File-backed MLflow artifacts in Phase 04

- **Status:** Accepted
- **Date:** 2026-11-30
- **Implementation status:** Applied. No object-store container is part of this phase.

## Context

ADR-0005 defers the S3-compatible server until a maintained image, a current release, and a compatible license are chosen. The archived MinIO community server and the removed `minio/minio` image remain out of the design.

Phase 04 needs a place to store run artifacts and model files. MLflow 3.18 can proxy those files from a directory on the tracking server.

## Decision

Phase 04 uses a directory for artifacts.

- Local development stores them under `data/mlflow/artifacts` and stores tracking metadata in SQLite at `data/mlflow/tracking.sqlite`.
- The prepared Compose file `infrastructure/compose.tracking.yaml` stores them on the Docker volume `mlflow-artifacts` and stores tracking metadata in PostgreSQL 18.7 database `mlflow`.
- No S3-compatible service is added. A later phase may add one only after a new ADR names the image, the license, and the artifact URI scheme.

## Consequences

- The local server and the Compose file can both serve artifacts through MLflow, so training clients do not receive object-store keys.
- Existing run URIs stay on the file or volume store. Moving them to object storage later is a migration, not a silent change of this file.
