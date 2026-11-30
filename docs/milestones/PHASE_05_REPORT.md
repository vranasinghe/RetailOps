# Phase 05 report

**Phase:** 05 — Prefect workflow automation  
**Date:** 2026-11-30  
**Status:** PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

Nine Prefect 3.9.5 flows call the existing ingestion, validation, feature, training, evaluation, and registry-gate modules. Forecast serving, drift monitoring, and model activation fail with a recorded task state because those runtimes are later work. No flow calls `approve`. Champion alias version 3 was still loadable after the runs. Nothing was committed or pushed.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. |
| Runtime | CPython 3.12.13 through `uv run` |
| Prefect | 3.9.5 |
| FastAPI | Moved from 0.165.0 to 0.150.0. Prefect 3.9.5 requires `fastapi>=0.139,<0.151`, and no published 3.9 release accepts 0.165.0. |
| Dataset | Synthetic smoke `b3e3c82959344c99`, outcome `PASS` |
| Prefect server | `prefect server start` on `http://127.0.0.1:4200`. `GET /api/health` returned `true`. Home directory `.prefect`. |
| Execution | CLI processes ran the flows and reported them to that server. Work pool `retailops-process` is type `process`. Concurrency limit `retraining` is 1. |
| Docker | `infrastructure/compose.prefect.yaml` is prepared for `postgres:18.7` and database `prefect`. It was not started. PostgreSQL 18.7 was not smoke-tested. |
| Champion | Alias `champion` on `retailops-demand` remained version 3. `load_checked` returned a `PyFuncModel`. Challenger also remained version 3. |

The server logged one SQLite `database is locked` error from the telemetry heartbeat. Flow runs after that still reached Completed or Failed states.

## 2. What was implemented

- P01–P05 perform ingestion, validation, feature construction, training, and acceptance checks. Training calls `require_training_allowed` before any fit. The holdout file is opened only inside `finish_selected`.
- P06 reads the dataset and the champion alias, then raises `UnimplementedDependency` for Phase 06 forecast serving.
- P07 reads the dataset and window end, then raises `UnimplementedDependency` for Phase 06 drift monitoring. It does not start a deployment.
- P08 requires a request id, re-checks the dataset, rebuilds features, and records `deployment=not_invoked`. A second start during a running row returns that row. The flow also occupies the `retraining` limit when the server grants it.
- P09 reads the approval table and does not move the champion alias. Version 3 already has decision `approved` from Phase 04. The flow still fails because activation itself is not implemented.
- Run rows keep the pipeline id, Prefect flow-run id, status, artifact reference, and failure reason. Logs are read from Prefect.
- A dead worker pid is marked failed by `reconcile`. The reason includes the pid.
- `GET /pipelines/runs` and `GET /pipelines/runs/{id}/logs` are on the API. Health routes are unchanged.

## 3. Server execution

Server: `http://127.0.0.1:4200`, health body `true`. Dataset `b3e3c82959344c99`. Training config `configs/pipelines/evidence.yaml` (1 fold, horizon 7, 2 trees).

| Flow | Application run | Prefect flow run | Prefect state |
|---|---|---|---|
| p01-ingestion | `924ae3f3e94246a6b0011ece64a7cc88` | `bb057c00-4075-4373-a5bf-26a5b19d1f74` | Completed |
| p02-validation | `934e7b3c4c274651b5c0a6950011a50e` | `ba956109-073e-4412-a7f3-84772cf38828` | Completed |
| p03-features | `263a565aae804a129f2d1ed760e76ac5` | `c838717b-4fc8-48be-8f9e-1c8074f6c0c9` | Completed |
| p04-training | `32ec55fee6874112bca793b36d4addb8` | `3f399fcd-7a0d-414a-aff6-125d11d5b878` | Completed |
| p05-evaluation | `b8dcb805a6d941279631782b1561c4e0` | `2e3fde65-bcfb-4b05-876d-352d02cce71a` | Completed |
| p06-forecast | `5bdb506e546343038b206e3f48faa9a2` | `80545e92-03a0-499c-8477-a33235d529dd` | Failed |
| p07-monitoring | `04ac0d1ec2a849feafb3491a0143084a` | `aedb7d5b-57cf-476c-bd2b-b09d7fffc32e` | Failed |
| p08-retraining | `5477f66514a24da880a3b2272a219715` | `7d583393-1fe6-4a03-b3db-9f8430cff511` | Completed |
| p09-deployment | `74f8df3361a9451c8f48645ac3c429ac` | `c0335eb8-678e-48b4-8513-d2416e682780` | Failed |

P03 built 15 feature rows at origin `2011-04-23`, feature pipeline `phase03.1`.

P04 selected `lightgbm` on this evidence configuration. Validation, n=15: MAE `1.7196084509641782`, RMSE `2.0835338724153956`, WAPE `0.5158825352892535`, RMSSE `0.5512610483631021`, bias `0.37112872407382314`. Holdout, n=15: MAE `2.0980708836299207`, RMSE `2.41284702611968`, WAPE `0.6170796716558591`, RMSSE `0.6712902560078239`, bias `0.2613315168850788`. These numbers are from two trees and one fold. They are not the Phase 03 six-fold metrics.

P06 failure reason: `forecast serving depends on Phase 06` and `champion_version=3`.

P07 failure reason: `drift monitoring depends on Phase 06` for `window_end=2011-04-30`.

P08 completed with `deployment=not_invoked`, `approval=not_requested`, and `event=concurrency_acquired name=retraining`.

P09 failure reason: `retailops-demand version 3 has decision approved` and `the champion alias was not moved`.

A second retraining start while `958710f6c73543e1a5ecd1d3a2addb04` was `in_flow` returned that same id with `reused: true` and status `running`. The process was then killed. Reconcile wrote: `worker process 21648 exited before the flow finished`.

`GET /pipelines/runs` returned 200. `GET /pipelines/runs/934e7b3c4c274651b5c0a6950011a50e/logs` returned `log_source=prefect`, 8 lines, and the sample `Beginning flow run 'sympathetic-pegasus' for flow 'p02-validation'`.

After these runs, champion version was still `3` and `load_checked("retailops-demand", "champion")` returned a `PyFuncModel`.

## 4. Commands and results

| Command | Exit | Observed result |
|---|---|---|
| `uv lock` / `uv sync --all-groups` | 0 | Installed `prefect==3.9.5` and `fastapi==0.150.0` |
| `uv run ruff check .` | 0 | `All checks passed!` |
| `uv run ruff format --check .` | 0 | `255 files already formatted` |
| `uv run mypy` | 0 | `Success: no issues found in 69 source files` |
| `uv run pytest -q` | 0 | `57 passed, 19 warnings in 90.79s` |
| Prefect health | 200 | Body `true` |
| Flow CLI against `http://127.0.0.1:4200/api` | states above | Nine flow runs plus the killed overlap run |

The warnings are the existing MLflow signature warning, a Prefect log-handler warning on the standalone retry task, a SQLAlchemy `noload` deprecation, and the Pandas 4 range warning. They do not fail the suite.

The new tests cover a completed ingest-to-evaluation chain, a `FAIL` dataset that never creates a model directory, a task that fails once and then succeeds, a second retraining start that returns the active row, forecast/monitoring/deployment failures that leave champion version 3 loadable, API list and log retrieval, and a killed worker pid that the reconciler marks failed.

## 5. Acceptance criteria

| ID | Result | Evidence |
|---|---|---|
| M05-01 | Pass | Each of P01–P09 has a Prefect state in section 3. Failed flows name the missing dependency or the refused activation. |
| M05-02 | Pass | `test_successful_ingestion_features_training_and_evaluation` repeats the ingestion key and the training key. The catalog count stays 1 and the second training call does not create a second output directory. |
| M05-03 | Pass | The second retraining start returned application run `958710f6c73543e1a5ecd1d3a2addb04` while it was running. |
| M05-04 | Pass | Reconcile recorded worker pid `21648` as failed. Champion version 3 still loaded. |
| M05-05 | Pass | The API listed runs and returned Prefect log lines for validation run `934e7b3c4c274651b5c0a6950011a50e`. |

## 6. Score

**PASS.** All five Phase 05 criteria are mandatory and each one passed.

Phase 06 was not started. The Prefect server was stopped after this evidence was collected.
