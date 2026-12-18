# Pipelines

Prefect 3.9.5 runs the nine workflows. Flow code lives in `pipelines/flows` and calls the tested `ml` functions. Quality gates, holdout handling, and alias rules stay in `ml`.

The application table is SQLite at `data/pipelines/runs.sqlite` unless `RETAILOPS_PIPELINE_DB` points somewhere else. It stores the pipeline run id, the Prefect flow-run id, status, the artifact reference, and the failure reason. Task logs stay in Prefect. `GET /pipelines/runs/{id}/logs` reads them from `RETAILOPS_PREFECT_API_URL` when that variable is set, and otherwise from the Prefect API URL already configured in the process.

## Flows

| Flow | Name | What it does in this phase |
|---|---|---|
| P01 | `p01-ingestion` | Calls `ingest`. A `FAIL` or `QUARANTINED` outcome fails the task. |
| P02 | `p02-validation` | Loads the catalog row and refuses a version that training is not allowed to use. |
| P03 | `p03-features` | Builds direct rows at an origin seven days before the last trainable date. Feature pipeline version `phase03.1`. |
| P04 | `p04-training` | Calls `require_training_allowed` before `validate_candidates`. The holdout file is opened inside `finish_selected`, after selection. `approve` is not called. |
| P05 | `p05-evaluation` | Applies `configs/registry/acceptance.yaml` to the metrics file. A failed gate fails the task. Aliases are not moved. |
| P06 | `p06-forecast` | Loads the checked champion and scores one origin with `generate_forecast`. Aliases are not moved. |
| P07 | `p07-monitoring` | Builds an Evidently drift report for the released rows and stores it. It does not request retraining or move an alias. |
| P08 | `p08-retraining` | Requires a request id and a tracking store. Re-checks the dataset, trains every family, registers each version, and gates the selected one against the champion. A passing candidate becomes the challenger and waits for approval. Deployment is not invoked. A second start while one row is `running` returns that row. |
| P09 | `p09-deployment` | Reads the approval table. A missing or unapproved version fails. An approved version still fails because this flow does not activate a model. Activation is the administrator API. The flow does not move the champion alias. |

Timeouts on the flows are the architecture budgets: 30 minutes for P01–P03, 2 hours for P04–P05, 30 minutes for P06, 20 minutes for P07, 3 hours for P08, and 10 minutes for P09.

Tasks that can hit a transient IO failure use two retries with no delay. Dataset rejection, gate failure, and the unimplemented monitoring and activation stops do not retry. `transient_probe` is the task the retry test exercises: it fails once and then returns the attempt count.

## Idempotency and overlap

`pipelines.runner.execute` inserts one row per `(flow name, idempotency key)`. A second call returns the stored row and does not call the flow again, including when the stored row failed. Retraining also uses a single-flight check: a `running` P08 row is returned even when the new call has a different key.

P08 tries to occupy the Prefect global concurrency limit `retraining` with one slot. `python -m pipelines.cli ensure-infrastructure` creates that limit and the process work pool `retailops-process`. If the server cannot grant the slot, the flow logs that and continues under the application row lock. It still does not deploy.

The reconciler marks a `running` row failed when its recorded worker pid has exited. The failure reason names that pid. The previous champion artifact is not part of that update.

## Local server

```powershell
$env:PREFECT_HOME = "C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI\.prefect"
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"
uv run python -m pipelines.cli serve --host 127.0.0.1 --port 4200
```

In another shell, with the same `PREFECT_API_URL`:

```powershell
uv run python -m pipelines.cli ensure-infrastructure
uv run python -m pipelines.cli --database data/pipelines/runs.sqlite ingest --help
```

`serve` uses an argument list and does not replace the process image. The workspace path contains a space.

`infrastructure/compose.prefect.yaml` points Prefect at the `prefect` database on PostgreSQL 18.7 through `postgresql+asyncpg`. Phase 05 did not start that file and did not pull the image.

## Evidence configuration

`configs/pipelines/evidence.yaml` uses one fold, horizon 7, and two trees. Metrics printed from that file are for that configuration. They are not the Phase 03 six-fold run and they are not M5 results.
