# API

The process serves OpenAPI at `GET /openapi.json` and the interactive page at `GET /docs`. The application description states that this process is not a production deployment.

Health routes stay unversioned. Product routes are under `/api/v1`. Cookie mutations require the `x-csrf-token` header returned by login. The session cookie is `retailops_session`, HttpOnly, SameSite `lax`.

Error bodies use `{"detail": {"code": "...", "detail": "..."}}`. Standard paged catalog routes return `{items, total, limit, offset}`.

## Roles

| Action | Administrator | ML Engineer | Business Analyst | Viewer |
|---|---|---|---|---|
| Read forecasts, inventory, datasets, experiments, models, monitoring summary | Yes | Yes | Yes | Yes |
| Export a forecast | Yes | Yes | Yes | No |
| Start a pipeline or request a deployment | Yes | Yes | No | No |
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
| GET | `/api/v1/deployments` | Any signed-in role. History, newest first. Filters `model_name`, `status`; `limit`, `offset` |
| GET | `/api/v1/deployments/{id}` | Any signed-in role |
| POST | `/api/v1/deployments` | Administrator or ML engineer. Status `requested` |
| POST | `/api/v1/deployments/{id}/activate` | Administrator |
| POST | `/api/v1/deployments/{id}/rollback` | Administrator |
| GET | `/pipelines/runs` | Any signed-in role. Phase 05 run table |
| GET | `/pipelines/runs/{id}/logs` | Any signed-in role. Reads Prefect when the API URL is set |

`POST /api/v1/pipelines/runs` stores one request per flow name and idempotency key. A repeated key returns the stored id with status `duplicate` and starts nothing.

- With `RETAILOPS_PIPELINE_RUNNER=record` (the default), the status is `recorded` and nothing runs. Flows are then started with `python -m pipelines.cli`.
- With `RETAILOPS_PIPELINE_RUNNER=local`, the API starts `python -m pipelines.cli` as a child process and the status is `started`. The process writes to `data/pipelines/logs/<flow>-<key>.log`.

The local runner starts only these flows:

| Flow | Parameters |
|---|---|
| `p02-validation` | `dataset_version` |
| `p03-features` | `dataset_version` |
| `p04-training` | `dataset_version`. Output goes to `data/models/api/<key>` |
| `p06-forecast` | `dataset_version`, `origin` (YYYY-MM-DD) |
| `p07-monitoring` | `dataset_version`, `window_end` (YYYY-MM-DD) |
| `p08-retraining` | `dataset_version`. Needs `RETAILOPS_MLFLOW_TRACKING_URI`, or the API returns 409 `not_configured` |

Rules for a request under the local runner:
- The dataset version must be 16 lowercase hex characters.
- The key may use letters, digits, `.`, `_` and `-` only.
- Any other parameter is refused with 422 `invalid_parameter`. An unlisted flow gets 422 `unknown_flow`.
- Paths, the tracking store, and the training config (`RETAILOPS_TRAINING_CONFIG`) come from the API settings, never from the request.
- P01 (raw files), P05 (needs a metrics path) and P09 (activates nothing) are started from the CLI.

`GET /api/v1/pipelines/runs` lists the requests newest first. Each request shows the run the flow wrote to the pipeline store: `pipeline_run_id`, `run_status`, `prefect_flow_run_id` and `failure_reason`. These are null until the flow starts.

`POST /api/v1/monitoring/performance/evaluate` scores the newest completed forecast job against actual sales in that job's dataset version. Rows whose target date is after the clock are counted as pending. It returns 409 `not_configured` when `RETAILOPS_MONITORING_DB` is empty, and 404 `no_forecast` when no completed job has rows.

## Forecast work and results

`POST /api/v1/forecasts` queues a durable [batch job](../operations/FORECAST_WORKER.md). Specify dataset_version, origin (YYYY-MM-DD), and one to three horizons in days from 1 through 28. Optional stores, categories and products are lists of identifiers. Leave them empty to forecast the whole supported panel. Each filter matches any listed value and all supplied filters must match. A champion must be available at submission. The response may reuse an existing job. Inspect its status before polling.

- GET `/api/v1/forecasts/{id}?limit=48&offset=0` returns progress and a page of completed rows. Default 50, maximum 200. Continue while has_more is true. Each row includes identifiers, dates, horizon, prediction and model, dataset and feature versions.
- GET `/api/v1/forecasts/{id}/export` streams completed rows as CSV. POST `/api/v1/forecasts/{id}/cancel` stops publication for pending work owned by the caller or managed by an administrator.
- GET `/api/v1/products?dataset_version=VERSION&limit=50&offset=0` pages through distinct item-store-category entries in trainable history. Maximum page size 100. GET `/api/v1/forecast-summary` groups job counts by status.
- POST `/api/v1/forecast-series` accepts the same input with one store and product. Add `?refresh=true` to bypass prediction reuse. A busy worker can return 503. Use the batch route for large requests.

Authenticated sessions and the existing role rules apply. Include the session CSRF header on POST. The read-only demo denies forecast writes.

Activation checks the model checksum and a one-row prediction, then sets the `champion` alias. A failed check promotes the previous alias again and restores the cached model object. Header `x-force-health-failure: 1` is the test hook that forces that failure. Rollback is a separate administrator call and checks health before it promotes. A rollback is a deployment row of its own: `rollback_of` names the reversed deployment and `previous_champion` is the version it replaced. When the rollback succeeds, the reversed deployment's status changes from `active` to `superseded`; its version is kept.

Rollback errors:
- 409 `already_champion` when the requested version is already the champion.
- 409 `rollback_failed` when the health check fails. The champion is unchanged and the attempt is stored with status `failed`.

`tests/test_rollback_drill.py` runs activate and then rollback on a real MLflow registry. It reads the `champion` alias from MLflow after each step.

Administrator bootstrap requires both administrator settings. Demo mode independently seeds a viewer. Test credentials are disposable fixtures. See the [current contract](../API_DOCUMENTATION.md).
