# API

The process serves OpenAPI at `GET /openapi.json` and the interactive page at `GET /docs`. The application description states that this process is not a production deployment.

Health routes stay unversioned. Product routes are under `/api/v1`. Cookie mutations require the `x-csrf-token` header returned by login. The session cookie is `retailops_session`, HttpOnly, SameSite `lax`.

Error bodies use `{"detail": {"code": "...", "detail": "..."}}`. List routes return `{items, total, limit, offset}`.

## Roles

| Action | Administrator | ML Engineer | Business Analyst | Viewer |
|---|---|---|---|---|
| Read forecasts, inventory, datasets, experiments, models, monitoring summary | Yes | Yes | Yes | Yes |
| Export a forecast | Yes | Yes | Yes | No |
| Start a pipeline or request a deployment | Yes | Yes | Yes | No |
| Create inventory positions | Yes | Yes | No | No |
| Approve activation, rollback, users, audit | Yes | No | No | No |

Login is public. Five failed attempts from one client inside 60 seconds return 429 `rate_limited` before the password is checked again.

## Routes

| Method | Path | Who |
|---|---|---|
| GET | `/health/live` | Public |
| GET | `/health/ready` | Public |
| POST | `/api/v1/auth/login` | Public |
| POST | `/api/v1/auth/logout` | Any signed-in role |
| GET, POST | `/api/v1/users` | Administrator |
| GET | `/api/v1/audit` | Administrator |
| GET | `/api/v1/datasets` | Any signed-in role |
| GET | `/api/v1/experiments` | Any signed-in role |
| GET | `/api/v1/experiments/{name}/runs` | Any signed-in role |
| GET | `/api/v1/models` | Any signed-in role |
| GET, POST | `/api/v1/pipelines/runs` | Read: any role. Start: administrator or ML engineer |
| POST | `/api/v1/forecasts` | Administrator, ML engineer, business analyst. Returns 202 and a job id |
| GET | `/api/v1/forecasts/{job_id}` | Any signed-in role |
| GET | `/api/v1/forecasts/{job_id}/export` | Administrator, ML engineer, business analyst |
| POST | `/api/v1/inventory` | Administrator or ML engineer |
| GET | `/api/v1/inventory/{item_id}/{store_id}` | Any signed-in role |
| GET | `/api/v1/monitoring/summary` | Any signed-in role. Includes the status of the latest performance score |
| GET | `/api/v1/monitoring/performance` | Any signed-in role. Latest stored score, or `pending` |
| POST | `/api/v1/monitoring/performance/evaluate` | Administrator or ML engineer. Body `{"clock": "YYYY-MM-DD"}`, clock optional |
| POST | `/api/v1/deployments` | Administrator or ML engineer. Status `requested` |
| POST | `/api/v1/deployments/{id}/activate` | Administrator |
| POST | `/api/v1/deployments/{id}/rollback` | Administrator |
| GET | `/pipelines/runs` | Any signed-in role. Phase 05 run table |
| GET | `/pipelines/runs/{id}/logs` | Any signed-in role. Reads Prefect when the API URL is set |

`POST /api/v1/pipelines/runs` records the request. It does not start a Prefect flow. Status is `recorded` and `prefect_flow_run_id` is null. Flows are still started with `python -m pipelines.cli`.

`POST /api/v1/monitoring/performance/evaluate` scores the newest completed forecast job against actual sales in that job's dataset version. Rows whose target date is after the clock are counted as pending. It returns 409 `not_configured` when `RETAILOPS_MONITORING_DB` is empty, and 404 `no_forecast` when no completed job has rows.

`POST /api/v1/forecasts` starts a background thread. The job row stores the dataset version, origin, horizons, and, once scoring finishes, the champion version and feature-pipeline version. Each prediction row stores the item, store, origin date, target date, horizon, prediction, model version, dataset version, and feature-pipeline version.

Activation checks the model checksum and a one-row prediction, then sets the `champion` alias. A failed check promotes the previous alias again and restores the cached model object. Header `x-force-health-failure: 1` is the test hook that forces that failure. Rollback is a separate administrator call and checks health before it promotes.

Demo users are created only when `RETAILOPS_ADMIN_USERNAME` and `RETAILOPS_ADMIN_PASSWORD` are both set. There is no password in the repository.
