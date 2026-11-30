# Phase 09 report

**Phase:** 09 — DevOps, quality assurance, and security  
**Date:** 2026-11-30  
**Status:** PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

The counts below are from commands run in this workspace. This process is not a production deployment. No paid cloud resource was created.

## 1. Baseline and final counts

Baseline, before the Phase 09 tests were collected: `uv run pytest -q` reported `77 passed, 38 warnings in 123.38s`. Failed: 0. Skipped: 0.

Final suite, after the CI fixture and failure drills: `uv run pytest -q` reported `82 passed, 38 warnings in 106.25s`. Failed: 0. Skipped: 0.

Vitest 3.2.4 in `apps/web`: 2 files, `8 passed`. Failed: 0. Skipped: 0.

Playwright: `2 passed` in 22.5s. Failed: 0. Skipped: 0. Projects were Chromium at 1280×800 and 390×844.

`uv run ruff check` and `uv run ruff format --check` were run on the new Python files after one import fix. `uv run mypy` on those five files reported `Success: no issues found in 5 source files`. The full-repository ruff and mypy commands were not repeated.

## 2. What was added

- `infrastructure/compose.yaml` with profiles `core`, `tracking`, `artifacts`, `orchestration`, `training`, and `monitoring`.
- Dockerfiles for the API, the Next.js console, and MLflow. The API and MLflow images run as uid 10001. The web image runs as `node`.
- Persistent volumes, one user-defined network, health checks, memory and CPU limits, and localhost bindings for the API, web, and Grafana. PostgreSQL, MinIO, MLflow, Prefect, and Prometheus publish no host port.
- `.github/workflows/ci.yml` and `.github/workflows/container.yml`. They were not executed on GitHub.
- `tests/fixtures/ci/` with fifteen synthetic items and three days.
- `tests/test_phase09_drills.py`, `tests/perf/locustfile.py`, and `scripts/scan_secrets.py`.
- Alembic reads `RETAILOPS_APP_DATABASE_URL` when it is set.

The startup command is in `infrastructure/README.md`.

## 3. Containers that actually ran

Docker Engine 29.8.2. `docker compose config` succeeded for every profile.

Images:

| Tag | Bytes |
|---|---:|
| `retailops-api:local` | 4614229703 |
| `retailops-web:local` | 383020769 |
| `retailops-mlflow:local` | 1335532852 |

The core profile pulled `postgres:18.7`. Postgres became healthy with no host port. The first migration exited 1 because `app` was not importable. After `PYTHONPATH=/opt/retailops/apps/api:/opt/retailops`, migration exited 0. The API became healthy. On the temporary host ports `8002` and `3002`, live returned `{"status":"live"}`, ready returned `{"status":"ready","checks":{"database":"ok"}}`, and `/login` returned 200. Host port 8000 was already taken by Python 3.14 PID 31524, so the committed Compose file was left on `127.0.0.1:8000` and `127.0.0.1:3000`.

The containers were stopped with `docker compose down`. The volume `retailops_postgres-data` was left in place.

Tracking, artifacts, orchestration, training, and monitoring containers were not started.

## 4. Performance

Locust 2.47.0, 5 users, 30 seconds, health endpoints only, on a LENOVO 82WK with a 13th Gen Intel Core i9-13900HX and 31.75 GB RAM. Aggregated console result: 1060 requests, 0 failures, p50 3 ms, p95 5 ms, p99 8 ms. The CSV for the same run records 1057 requests and the same percentiles. Detail is in `docs/audits/PHASE_09_PERFORMANCE.md`. Inference latency was not measured.

## 5. Scans

Secret scan: no high-confidence credential patterns.

Python virtualenv: `diskcache` 5.6.3, `PYSEC-2026-2447`, printed twice, with no fix version. It is pulled in by `dvc-data` in the development group.

npm: 3 vulnerabilities, all under Vitest and tinypool. Accepted as test-only for this phase.

Docker Scout 1.25.0 on `retailops-web:local`: 13 vulnerable packages and 37 high or critical vulnerabilities. The API and MLflow images were not scanned.

## 6. Acceptance

| ID | Result | Evidence |
|---|---|---|
| M09-01 | Pass | pytest 82 passed, 0 failed, 0 skipped. Vitest 8 passed, 0 failed, 0 skipped. Playwright 2 passed, 0 failed, 0 skipped. |
| M09-02 | Pass | Locust output includes the machine, the health profile, 30 seconds, request count, 0.00% errors, p50, p95, and p99. |
| M09-03 | Pass | Database down, checksum mismatch, invalid CI fixture, and a duplicate pipeline key were executed. The observations are in `docs/audits/PHASE_09_FAILURE_RECOVERY.md`. |
| M09-04 | Pass | Secret scan, pip-audit, npm audit, and Docker Scout ran. Findings are listed, including the accepted Vitest advisories. |
| M09-05 | Pass | The final pytest suite and the Playwright journey passed. The file-backed champion alias was still version 3. No failed mandatory check from an earlier suite was observed in those runs. |

## 7. Production blockers

- The API image is about 4.6 GB.
- The web image has 37 high or critical Scout findings. They were not patched.
- `diskcache` 5.6.3 has PYSEC-2026-2447 and no fix version was printed.
- MinIO is not the MLflow artifact backend.
- Prefect, Prometheus, Grafana, and the training worker were not started.
- GitHub Actions did not run.
- PostgreSQL backups and object-storage backups were not taken.
- A live rollback of the file-backed champion was not performed.
- Several documents named in the brief's documentation list are still absent. The list is in `docs/audits/PHASE_09_ARCHITECTURE.md`.

Audit write-ups: `docs/audits/PHASE_09_ARCHITECTURE.md`, `PHASE_09_DATA_INTEGRITY.md`, `PHASE_09_ML_METHODOLOGY.md`, `PHASE_09_MLOPS.md`, `PHASE_09_SECURITY.md`, `PHASE_09_ACCESSIBILITY.md`, `PHASE_09_PERFORMANCE.md`, `PHASE_09_FAILURE_RECOVERY.md`, and `PHASE_09_WORKFLOW.md`.
