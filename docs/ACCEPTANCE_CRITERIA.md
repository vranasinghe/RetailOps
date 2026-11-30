# Acceptance criteria

**Status:** Baseline contract. A milestone is complete only when every mandatory criterion for that milestone passes.  
**Date:** 2026-11-30

Results are recorded in `docs/milestones/MILESTONE_XX_REPORT.md` with the command and the observed output. A criterion without evidence is failed.

Legend: **M** mandatory, **S** should.

## Milestone 00 — Planning

| ID | Level | Criterion | Evidence |
|---|---|---|---|
| M00-01 | M | These files exist: `PROJECT_SCOPE.md`, `PRODUCT_REQUIREMENTS.md`, `SYSTEM_ARCHITECTURE.md`, `MLOPS_ARCHITECTURE.md`, `DATASET_STRATEGY.md`, `TECHNOLOGY_DECISIONS.md`, `DEVELOPMENT_ROADMAP.md`, `RISK_REGISTER.md`, `ACCEPTANCE_CRITERIA.md`, `MILESTONE_00_REPORT.md`. | File listing. |
| M00-02 | M | Architecture diagrams are labeled proposed or equivalent, and the report does not claim a running system. | Document review. |
| M00-03 | M | Technology pins cite a project page, PyPI, or official download page and the survey date. | Technology decisions. |
| M00-04 | M | No dependency install, no M5 download, no cloud resource, no Git commit. | Report plus workspace contents. |
| M00-05 | M | Risks R-01 through R-04 and unresolved decisions D-01 through D-03 are present. | Risk register. |
| M00-06 | M | ADRs exist for the modular monolith, Python version, PostgreSQL major, registry aliases, artifacts, forecasting method, dataset governance, Prefect, frontend runtime, and promotion approval. | `docs/adr`. |
| M00-07 | M | The report states Git status, test count, and benchmark count. | Milestone report. |
| M00-08 | S | A short README points at the planning set and states that implementation has not started. | `README.md`. |

## Phase 01 — Planning and foundation

This authorization is narrower than Milestone 01 below. Both tables stay. Phase 01 does not satisfy the Next.js, Compose, or Alembic rows.

| ID | Level | Criterion |
|---|---|---|
| P01-01 | M | Monorepo directories exist for `apps/api`, `apps/web`, `ml`, `pipelines`, `data`, `configs`, and `infrastructure`. Web, ML, and infrastructure contain no runnable product code. |
| P01-02 | M | Scope, product requirements, system architecture, MLOps architecture, dataset strategy, ADRs, risk register, and roadmap exist. |
| P01-03 | M | The locked environment reports Python 3.12.x and `requires-python` excludes 3.13 and newer. |
| P01-04 | M | `.gitignore` excludes `.env` and dataset artifacts. `.env.example` contains no real credential. |
| P01-05 | M | `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`, and `uv run pytest` exit 0. The report records the counts. |
| P01-06 | M | `/health/live` returns 200. `/health/ready` returns 200 when the database URL is empty and 503 when that URL cannot be reached, without echoing the URL. |
| P01-07 | M | `.github/workflows/ci.yml` runs the same checks on Python 3.12. |
| P01-08 | M | The lockfile does not contain LightGBM, XGBoost, MLflow, Prefect, or a frontend manifest. No M5 file is present. |
| P01-09 | S | `uv.lock` exists. |

## Milestone 01 — Foundation

| ID | Level | Criterion |
|---|---|---|
| M01-01 | M | Python version is 3.13 or the documented 3.12 fallback after a recorded wheel check. |
| M01-02 | M | `uv.lock` pins the runtime dependencies that Milestone 01 actually imports. |
| M01-03 | M | `GET /health/live` returns 200 without a database. `GET /health/ready` returns 503 when PostgreSQL is unreachable and 200 when it is up. |
| M01-04 | M | Alembic upgrade works on an empty database and a second upgrade reports already at head. |
| M01-05 | M | Next.js production build completes on Node.js 24.22.3. |
| M01-06 | M | Compose core profile starts PostgreSQL 18.7, API, and web, with ports bound to localhost. |
| M01-07 | M | Ruff, mypy, pytest, and the frontend typecheck run in CI configuration and locally, and the report lists pass counts. |
| M01-08 | M | `.env.example` has keys only. `.gitignore` excludes `.env`, data files, and model artifacts. |
| M01-09 | S | API container runs as non-root. |

## Milestone 02 — Data

| ID | Level | Criterion |
|---|---|---|
| M02-01 | M | Synthetic Profile A ingests twice and yields one dataset version. |
| M02-02 | M | Negative sales, duplicate keys, and a bad calendar join return `FAIL` or `QUARANTINED` and are refused by the training entry point. |
| M02-03 | M | Zero sales remain zero. A missing price remains null. |
| M02-04 | M | Path traversal outside the data root is rejected. |
| M02-05 | M | When the operator has supplied M5 files, the report includes real row counts, checksums, and a calendar date check. If the files are absent, the manual M5 check is recorded as blocked and the synthetic tests still pass. A blocked manual check prevents a full PASS. |
| M02-06 | M | Raw files are unchanged after processing (checksum stable). |
| M02-07 | S | DVC is configured and does not commit the data. |

## Milestone 03 — Models

| ID | Level | Criterion |
|---|---|---|
| M03-01 | M | Leakage test fails when a feature includes `y(T+1)` or an unshifted rolling window. |
| M03-02 | M | Training-row features and serving-row features match on a fixture. |
| M03-03 | M | Naive, seasonal naive, LightGBM, and XGBoost all score Profile A on rolling-origin folds. |
| M03-04 | M | The selection splitter does not read the locked window. |
| M03-05 | M | Metrics handle an all-zero series without raising an uncaught exception. |
| M03-06 | M | Reported metrics come from the test run. No constant accuracy is checked in. |
| M03-07 | S | Optuna trial count equals the configured budget on a tiny fixture. |

## Milestone 04 — Tracking

| ID | Level | Criterion |
|---|---|---|
| M04-01 | M | A Profile A run appears in MLflow with the required tags and metrics. |
| M04-02 | M | `champion` and `challenger` aliases resolve to the intended versions. |
| M04-03 | M | A candidate worse than seasonal naive is rejected and does not receive `champion`. |
| M04-04 | M | Artifact checksum mismatch aborts load. |
| M04-05 | M | Stage-transition APIs are not called. A test or a code search shows that. |
| M04-06 | S | The S3 follow-up ADR is accepted before an object-store container is added. |

## Milestone 05 — Orchestration

| ID | Level | Criterion |
|---|---|---|
| M05-01 | M | Each of the nine flows completes on the synthetic profile or fails with a recorded, non-zero task state. Placeholder flows that print "ok" do not count. |
| M05-02 | M | A repeated idempotency key does not create a second dataset version or a second training run. |
| M05-03 | M | A second retraining start while one is running returns the active run. |
| M05-04 | M | Killing the worker mid-flow leaves a recoverable failed or resumable state, and the previous champion artifact is still loadable. |
| M05-05 | M | The API can list runs and fetch logs for a finished flow. |

## Milestone 06 — API and serving

| ID | Level | Criterion |
|---|---|---|
| M06-01 | M | The authorization matrix in the product requirements is tested for at least one allowed and one denied call per role family. |
| M06-02 | M | Login rate limit and CSRF rejection are tested. |
| M06-03 | M | Forecast generation returns a job and the prediction rows reference the champion version and origin date. |
| M06-04 | M | Inventory without on-hand data returns insufficient data. |
| M06-05 | M | Rollback restores the previous champion after a forced failed activation. |
| M06-06 | M | OpenAPI lists the implemented routes. |
| M06-07 | S | Migrations upgrade an existing Milestone 01 database as well as an empty one. |

## Milestone 07 — Monitoring and replay

| ID | Level | Criterion |
|---|---|---|
| M07-01 | M | A drift report contains reference window, current window, sample size, method, and threshold. |
| M07-02 | M | A forecast with no actual is shown as pending, including in the API payload. |
| M07-03 | M | Replay at time T cannot read a sale dated after T. A test tries and fails the query. |
| M07-04 | M | The nine replay scenarios run, and synthetic shocks are tagged. |
| M07-05 | M | Prometheus exposition has no `product_id` label. |
| M07-06 | M | A sustained-drift fixture creates a retrain request and does not change the champion alias. |
| M07-07 | S | Grafana dashboard JSON is in the repo and loads. |

## Milestone 08 — Dashboard

| ID | Level | Criterion |
|---|---|---|
| M08-01 | M | All ten navigation destinations render against the API, including empty and error responses. |
| M08-02 | M | No page contains a hardcoded metric that pretends to be a live model score. |
| M08-03 | M | Forecast chart distinguishes history and prediction. |
| M08-04 | M | Synthetic inventory is labeled. |
| M08-05 | M | Keyboard path can log in and reach forecasts. |
| M08-06 | S | Layout is usable at 1280 px and 390 px width. |

## Milestone 09 — QA

| ID | Level | Criterion |
|---|---|---|
| M09-01 | M | The report lists pytest, vitest, and Playwright counts: passed, failed, skipped. |
| M09-02 | M | Locust output includes hardware, profile, duration, request count, error rate, p50, p95, and p99. |
| M09-03 | M | Failure drills for database down, artifact mismatch, invalid dataset, and duplicate pipeline are executed and the observed behavior is written down. |
| M09-04 | M | Dependency and secret scans run. Findings are listed, including accepted ones. |
| M09-05 | M | A mandatory criterion in an earlier milestone that regressed fails this milestone. |

## Milestone 10 — Release

| ID | Level | Criterion |
|---|---|---|
| M10-01 | M | A new clone can follow the README to the core profile without undocumented steps. |
| M10-02 | M | Diagrams match the compose file and the package map. |
| M10-03 | M | The case study uses only metrics present in milestone reports. |
| M10-04 | M | Screenshots are from the running app or are marked as concepts. |
| M10-05 | M | Limitations and the scorecard cite evidence. Unbuilt items score zero. |

## Program rule

If any mandatory criterion for the active milestone fails, the milestone status is **FAIL**.  
If every mandatory criterion passes and a "should" criterion fails, the status is **CONDITIONAL PASS** and the gap is listed.  
If every mandatory and should criterion passes, the status is **PASS**.

Milestone 00 is scored with this rule in its report.
