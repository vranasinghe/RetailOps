# Phase 06 report

**Phase:** 06 — Backend and model serving  
**Date:** 2026-11-30  
**Status:** PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

The API now authenticates with Argon2id password hashes, server-side sessions, and a CSRF header. Role checks run in FastAPI dependencies. Forecast jobs return immediately and a background thread writes prediction rows with the champion version, dataset version, origin date, and feature-pipeline version. Inventory without on-hand data returns `insufficient_data`. A failed activation restores the previous champion in the registry gateway and the model cache. This process is not a production deployment. PostgreSQL 18.7 was not started.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. Nothing was committed or pushed. |
| Runtime | CPython 3.12.13 through `uv run` |
| API packages | FastAPI 0.150.0, Pydantic 2.14.4, SQLAlchemy 2.1.9, Alembic 1.20.1, argon2-cffi 25.1.0 |
| Application database in tests | SQLite, created by `Base.metadata.create_all` or by Alembic |
| PostgreSQL | Not created and not connected. `infrastructure/compose.tracking.yaml` and `infrastructure/compose.prefect.yaml` were not started. |
| Champion | `retailops-demand` alias `champion` was read after the suite as version `3`. |
| MLflow server | Not started. Scoring uses `sqlite:///data/mlflow/tracking.sqlite`. |
| Prefect server | Not started. `POST /api/v1/pipelines/runs` records a request and does not submit a flow. |

## 2. What was implemented

- Tables for users, sessions, login attempts, audit events, forecast jobs, forecast rows, inventory positions, deployment requests, and pipeline requests. Alembic `0001` creates them. Alembic `0002` adds `ix_forecast_rows_job`.
- Login stores an HttpOnly `retailops_session` cookie. Mutations require `x-csrf-token`. Five failures in 60 seconds from one client return 429 `rate_limited`. Passwords are Argon2id hashes. A user is seeded only when `RETAILOPS_ADMIN_USERNAME` and `RETAILOPS_ADMIN_PASSWORD` are both set.
- Dataset, experiment, and model routes read the catalog and MLflow through `DatasetCatalog`, `MlflowTracking`, and `MlflowRegistry`. An empty tracking URI returns an empty list.
- `POST /api/v1/forecasts` returns 202 and a job id. The worker loads the champion once per version, checks the feature columns, casts them to float64 so the logged signature accepts them, and stores each row with model version, dataset version, origin date, and feature-pipeline version `phase03.1`.
- Inventory suggestions use on-hand, lead time, safety stock, and forecast units. Any missing input returns `insufficient_data` and a null order quantity. The source string is stored as supplied. The formula is a lead-time cover plus safety stock. It is not an optimized policy and it does not claim savings.
- An administrator activation runs a checksum check and a one-row prediction, then sets the `champion` alias. A failed check promotes the previous version again and restores the cached model. Rollback is a separate administrator call. The Prefect deployment flow still does not move the alias and does not call `approve`.
- `GET /api/v1/monitoring/summary` returns `not_available`. Drift statistics are Milestone 07.
- `POST /api/v1/pipelines/runs` writes a `pipeline_requests` row with status `recorded` and a null Prefect flow-run id, including when `RETAILOPS_PREFECT_API_URL` is set. Flows are still started with `python -m pipelines.cli`. The `p06-forecast` flow now calls `generate_forecast`. `p07-monitoring` and `p09-deployment` still fail closed.

Route and role notes are in [docs/api/README.md](../api/README.md). The table diagram is in [docs/database/ER.md](../database/ER.md). OpenAPI is `GET /openapi.json`.

## 3. Evidence

`uv run ruff check .` passed. `uv run ruff format --check .` reported 279 files already formatted, and `uv run ruff format --check tests/test_pipelines.py` reported the pipeline test file already formatted after the last edit. `uv run mypy` reported `Success: no issues found in 87 source files`.

`uv run pytest -q` then reported `66 passed, 18 warnings in 117.39s`. The warnings are the existing MLflow predict type-hint warning, the SQLAlchemy `noload` deprecation, the Pandas range warning, and a Prefect log line emitted outside a flow-run id. They do not fail the suite.

Phase 06 tests in `tests/test_phase06.py`:

| Criterion | Test | Observed result |
|---|---|---|
| M06-01 | `test_each_role_has_one_allowed_and_one_denied_call` | Administrator listed users and was denied a user create without the CSRF header. Viewer was denied `/users` and forecast export, and could read the monitoring summary. Analyst could read the summary and was denied a pipeline start. ML engineer started a pipeline and was denied activation. |
| M06-02 | `test_login_rate_limit_and_csrf` | Five bad passwords returned 401. The sixth call returned 429 `rate_limited`. A user create without `x-csrf-token` returned 403 `csrf_rejected`. The same call with the token returned 201. |
| M06-03 | `test_forecast_job_records_champion_version_and_origin` | `POST /api/v1/forecasts` returned 202. The finished job's first row had `model_version` `3` and `origin_date` `2011-04-23`. The registry in that test is in-memory and starts at version 3. |
| M06-04 | `test_inventory_without_on_hand_is_insufficient` | A null on-hand value produced `insufficient_data`, source `synthetic`, and `order_quantity` null. |
| M06-05 | `test_failed_activation_restores_the_previous_champion` | Activation to version 4 stuck. A forced failure while moving to version 5 restored version 4. Rollback then set version 3. This used `MemoryRegistry`, so the file-backed champion was not moved by this test. |
| M06-06 | `test_openapi_lists_implemented_routes` | `/openapi.json` included the health, auth, dataset, experiment, model, pipeline, forecast, inventory, deployment, and monitoring paths. |
| M06-07 | `test_migrations_upgrade_an_empty_database_and_an_existing_revision` | An empty SQLite file upgraded to `head` and had `users` plus `ix_forecast_rows_job`. A second file upgraded to `0001` had `users` and did not have that index, then upgraded to `head` and did. Milestone 01 had no application tables, so the empty database is that earlier schema. The engine was SQLite. |

`test_real_champion_scores_one_origin_without_moving_the_alias` loaded alias `champion` through `load_checked`, scored origin `2011-04-23` at horizon 7, and read the alias as version `3` before and after. A direct client read after the suite also printed `3`.

`test_forecast_monitoring_and_deployment_fail_without_moving_champion` completed `p06-forecast` with `model_version` `3`, origin `2011-04-23`, and a positive row count. Monitoring still failed on drift. Deployment still failed with `champion alias was not moved`.

No request latency, error rate, or business-savings number was measured.

## 4. Acceptance

| ID | Result | Evidence |
|---|---|---|
| M06-01 | Pass | Role test above. One allowed and one denied call for each of the four roles. |
| M06-02 | Pass | Rate-limit and CSRF test above. |
| M06-03 | Pass | Forecast job returned 202. Rows carried champion version `3` and origin `2011-04-23`. |
| M06-04 | Pass | Missing on-hand returned `insufficient_data`. |
| M06-05 | Pass | Forced activation failure restored the previous gateway champion, then rollback selected version `3`. |
| M06-06 | Pass | OpenAPI document contains the implemented paths. |
| M06-07 | Pass | Alembic upgraded an empty SQLite database and a database at revision `0001`. |

Mandatory criteria M06-01 through M06-06 pass. Should criterion M06-07 passes on SQLite. Score: **PASS**.

## 5. What this does not show

- PostgreSQL 18.7 was not smoke-tested. A SQLite migration does not prove the PostgreSQL server, the `retailops` database, or the Compose files.
- The API does not start Prefect flows. A configured Prefect URL does not change that.
- Drift, replay, and Prometheus metrics are Milestone 07. The monitoring route says so.
- The real champion file was not activated or rolled back. Those operations were tested through `MemoryRegistry`.
- Inventory numbers in the test were supplied by the test and labeled `synthetic`. There is no store on-hand feed.
- No production readiness, uptime, or forecast-accuracy claim follows from this run.
