# Phase 04 report

**Phase:** 04 — MLflow experiment tracking and model registry  
**Date:** 2026-11-30  
**Status:** PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

The four forecast families were logged to a local MLflow 3.18.0 tracking server. The dataset is still synthetic smoke `b3e3c82959344c99`. Naive and seasonal naive were rejected. LightGBM version 3 was approved as `champion`. Nothing was committed or pushed. Prefect was not added.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. Logged tags are `git_commit=unknown` and `git_dirty=true`. |
| Runtime | CPython 3.12.13 through `uv run` |
| MLflow | 3.18.0, with SQLAlchemy 2.1.9 and Alembic 1.20.1 pulled in by that install |
| Dataset | Catalog version `b3e3c82959344c99`, profile `smoke`, source `synthetic`, outcome `PASS` |
| Tracking server | `mlflow server` on `http://127.0.0.1:5001`, SQLite `data/mlflow/tracking.sqlite`, artifacts under `data/mlflow/artifacts` |
| Docker | `infrastructure/compose.tracking.yaml` is prepared for `postgres:18.7` and a file artifact volume. It was not started. |

Installing MLflow moved `python-dateutil` from 4.0.0 to 2.9.0.post0. The full test suite still passed after that change.

## 2. What was implemented

- Each of naive, seasonal naive, LightGBM, and XGBoost gets its own MLflow run in experiment `retailops-demand`.
- Logged fields include dataset version and checksum, Git identity, feature pipeline version `phase03.1`, code version `0.4.0`, parameters, validation metrics, holdout metrics on the selected model, chart files, artifact checksum, artifact size, and training duration.
- The local server is database-backed SQLite. `infrastructure/compose.tracking.yaml` and `infrastructure/mlflow/Dockerfile` prepare PostgreSQL database `mlflow` and a named volume for artifacts. ADR-0013 records that no object-store container is added.
- Registered model name: `retailops-demand`. Roles are the aliases `champion` and `challenger`. Stage transition APIs are not called.
- Gates cover dataset outcome, feature version, feature columns, leakage, serialization, prediction schema, the backtest window, comparison with seasonal naive, improvement over an incumbent, category WAPE, latency, and the lockfile hash. A failed gate is stored as `rejected` and does not receive `champion`.
- A passing selected model becomes `challenger` with decision `pending_approval`. `approve` records the approver and then moves `champion`. If the alias update fails, the decision stays `approval_recorded_alias_pending`. `reject` removes `challenger` when it points at that version and leaves `champion` in place.
- Approval rows are in `data/registry/approvals.sqlite`.

## 3. Commands and results

| Command | Exit | Observed result |
|---|---|---|
| `uv lock` / `uv sync --all-groups` | 0 | Installed `mlflow==3.18.0` |
| `uv run python -m ml.tracking.cli serve` | server stayed up | Uvicorn reported `Application startup complete` on `http://127.0.0.1:5001` |
| `uv run python -m ml.tracking.cli publish --tracking-uri http://127.0.0.1:5001 --approver phase04-local` | 0 | About 35 seconds. Printed `selected_model` `lightgbm`, `decision` `approved`, `champion` `3` |
| `uv run ruff check .` | 0 | `All checks passed!` |
| `uv run ruff format --check .` | 0 | `233 files already formatted` |
| `uv run mypy` | 0 | `Success: no issues found in 48 source files` |
| `uv run pytest -q` | 0 | `50 passed, 18 warnings in 68.56s` |

The server process was stopped after the run was queried. The SQLite file and artifacts remain on disk.

## 4. Logged LightGBM run

Run `e86204daf5254ae7ab330be1bd766009`, model version 3. Values were read back from the tracking server.

| Field | Value |
|---|---|
| `dataset_version` | `b3e3c82959344c99` |
| `dataset_source` | `synthetic` |
| `dataset_outcome` | `PASS` |
| `dataset_checksum` | `c39a3c52e5109cfb5439bc8f8bc3da37d8c67a17a3dcd25fc309bdade1992030` |
| `git_commit` | `unknown` |
| `git_dirty` | `true` |
| `feature_pipeline_version` | `phase03.1` |
| `code_version` | `0.4.0` |
| `training_duration_seconds` | `4.2631843000417575` |
| `artifact_bytes` | `208249.0` |
| validation WAPE | `0.22279742025442464` |
| validation MAE | `0.8337244348836594` |
| validation RMSE | `1.332009018053694` |
| validation RMSSE | `0.3665409167110161` |
| validation forecast bias | `0.05433859188275501` |
| `holdout_wape` | `0.13295485140703583` |
| `holdout_mae` | `0.5081829876002258` |
| `parent_champion_version` | `none` |
| `evaluation_status` | `approved` |

Parameters on the run: `n_folds=6`, `horizons=7,14,28`, `n_estimators=40`, `learning_rate=0.08`, `random_state=42`. Chart artifacts under `charts/` are `sales_daily.png`, `seasonality_weekday.png`, `category_sales.png`, `price_distribution.png`, `validation_wape.png`, and `holdout_forecast.png`.

Validation WAPE for the other families, from the same publish: naive `0.8526359611151517`, seasonal naive `0.8526359611151517`, XGBoost `0.2468774166725185`. These match the Phase 03 validation table.

## 5. Registry decisions

| Version | Family | Run | Gates | Registry result |
|---|---|---|---|---|
| 1 | naive | `fdcacef30ebb46c99d264675118e5e8c` | failed | `rejected` |
| 2 | seasonal_naive | `e3e3c118c14b4c45894a48cf9feee90c` | failed | `rejected` |
| 3 | lightgbm | `e86204daf5254ae7ab330be1bd766009` | passed | `champion` and `challenger` after approval by `phase04-local` |
| 4 | xgboost | `252a5e295b51406f95217f61510cab70` | passed | `eligible`. It was not the selected candidate, so it did not become `challenger`. |

`get_model_version_by_alias` returned version `3` for both `champion` and `challenger`. Approving the current challenger does not clear that alias, so both names point at version 3.

## 6. Acceptance criteria

| ID | Level | Result | Evidence |
|---|---|---|---|
| M04-01 | M | Pass | The Profile A publish wrote four runs. The LightGBM run above has the dataset, Git, feature-pipeline, parameter, metric, duration, and chart records. |
| M04-02 | M | Pass | Server query: `champion` version `3`, `challenger` version `3`. `test_logged_run_has_metrics_and_aliases_follow_approval` checks alias movement on a temporary store. |
| M04-03 | M | Pass | Versions 1 and 2 were rejected. `test_candidate_worse_than_the_baseline_does_not_become_champion` checks that a worse candidate has no `champion` alias. |
| M04-04 | M | Pass | `test_logged_run_has_metrics_and_aliases_follow_approval` changes `artifact_sha256` and `load_checked` raises `ArtifactChecksumError`. |
| M04-05 | M | Pass | `test_stage_transition_api_is_not_used` reads `ml/**/*.py` and requires the stage-transition name to be absent. |
| M04-06 | S | Pass | ADR-0013 is accepted. `infrastructure/compose.tracking.yaml` has PostgreSQL and a file volume, and no object-store service. |

## 7. Decisions

- Local development uses SQLite because PostgreSQL was not started. The Compose file is the PostgreSQL configuration for a later manual start.
- Artifact files are proxied by the tracking server from a directory. MinIO is not used.
- The selected training candidate is the only version that can become `challenger`. Another model that passes the gates stays `eligible`.
- The first champion has no incumbent, so the improvement gate records `no incumbent`.
- Human approval is the `--approver` argument on the publish command. The name used for this evidence run is `phase04-local`.

## 8. Limitations

- Scores remain the synthetic smoke scores. They are not an M5 result.
- Git cannot record a commit until this workspace is a repository.
- The measured latency sample that satisfied the 5000 ms budget was not stored as its own metric.
- After approval, `challenger` still points at the champion version.
- The Compose file was not started, so PostgreSQL 18.7 was not smoke-tested with this MLflow install.
- Workflow orchestration was not implemented.

## 9. Recommended next milestone

Phase 05 can add Prefect only after this registry result is accepted. Training flows should call the existing publish and approval functions, and a failed flow should leave version 3 as `champion`.
