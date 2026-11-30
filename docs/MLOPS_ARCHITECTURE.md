# MLOps architecture

**Status:** Tracking, registry gates, Prefect flows, forecast serving, and drift reports are implemented. Grafana 13.3.2 loaded the dashboard once and was stopped. Prometheus is scraped from `/metrics` in tests. PostgreSQL was not started. The Prefect deployment flow still does not move the champion alias.  
**Date:** 2026-11-30  
**Decisions:** ADR-0004, ADR-0005, ADR-0006, ADR-0008, ADR-0010

## 1. Lifecycle

```mermaid
flowchart LR
  ingest[Ingest] --> validate[Validate]
  validate --> features[Features]
  features --> train[Train baselines and candidates]
  train --> backtest[Backtest]
  backtest --> gates[Quality gates]
  gates -->|reject| keep[Keep champion]
  gates -->|pass| approval[Administrator approval]
  approval -->|approve| promote[Move champion alias]
  approval -->|reject| keep
  promote --> serve[Serve and monitor]
  serve --> request[Retrain request]
  request --> validate
```

This matches pipeline automation with a human release step. A monitoring alert can create `request`. It cannot take the `promote` branch.

## 2. What is logged

For every training run, MLflow 3.18 records:

| Item | Source |
|---|---|
| Run id | MLflow |
| Dataset version and checksum | Application dataset registry |
| Git commit | `git rev-parse HEAD` at process start, or `unknown` if the tree is not a repository. A dirty tree is tagged `git_dirty=true`. |
| Feature pipeline version | Constant in `ml` bumped when the feature definition changes |
| Model family, parameters, seed | Trainer |
| Train window, backtest window, horizon | Splitter |
| MAE, RMSE, WAPE, RMSSE, bias | Evaluator |
| Duration, artifact size, dependency versions | Trainer |
| Plots | Evaluator, stored as artifacts |

The locked-holdout metrics, when computed, are logged under a separate metric prefix `holdout_` after selection. They are not inputs to Optuna.

## 3. Registry workflow

```mermaid
flowchart TB
  run[Training run] --> reg[Register retailops-demand version]
  reg --> tags[Tag evaluation_status and dataset checksum]
  tags --> gate{Gates pass?}
  gate -->|no| reject[status rejected]
  gate -->|yes| pending[alias challenger and status pending_approval]
  pending --> human{Administrator}
  human -->|approve| champ[alias champion]
  human -->|reject| reject
```

The application table stores the decision even if MLflow is the alias store. If alias movement fails, the decision row stays `approval_recorded_alias_pending` and the old champion remains loaded. That state is an incident, not a silent success.

## 4. Quality gates

Initial policy, all configurable in `system_settings` and all recorded with the values used:

| Gate | Pass condition |
|---|---|
| Dataset | Version status is `PASS` or `PASS_WITH_WARNINGS`. |
| Features | Contract test and leakage test passed for the feature version. |
| Serialization | `mlflow.pyfunc` load and a single-row predict succeed. |
| Schema | Prediction frame has the documented columns and dtypes. |
| Baseline | Backtest WAPE is strictly better than seasonal naive on the same folds. |
| Backtest | Folds are chronological and exclude the locked window. |
| Regression | Each critical category's WAPE does not worsen by more than the configured limit versus the champion. Skipped when there is no champion. |
| Improvement | Overall WAPE improves by at least the configured delta versus the champion. Skipped when there is no champion. |
| Latency | Smoke batch p95 is within the configured budget on the named hardware. |
| Dependencies | Locked environment file hash matches the run tag. |

Critical categories start as `FOODS`, `HOBBIES`, and `HOUSEHOLD`, matching the M5 top categories. The limits are settings, not results.

## 5. Workflows

| ID | Name | Schedule | Idempotency |
|---|---|---|---|
| P01 | Ingestion | Manual, or when a file arrival is recorded | Content checksum |
| P02 | Validation | After a new dataset version | Dataset version id |
| P03 | Features | After validation passes | Dataset version + feature version |
| P04 | Training | Manual or approved retrain | Dataset version + config hash |
| P05 | Evaluation | After training | Run id |
| P06 | Forecast | Manual or daily cron once a champion exists | Origin date + model version + profile |
| P07 | Monitoring | Daily after the replay or after new actuals | Window end date |
| P08 | Retraining | Approved request only, concurrency 1 | Request id |
| P09 | Deploy and rollback | Approval action | Deployment id |

Each flow records a run id, task states, retries, timeout, and links to artifacts. Failure of P04 does not delete the previous champion. A second start with the same idempotency key returns the original flow run.

Suggested timeouts for Profile B, to be measured and then edited:

| Flow | Starting timeout |
|---|---|
| P01–P03 | 30 minutes |
| P04–P05 | 2 hours |
| P06 | 30 minutes |
| P07 | 20 minutes |
| P08 | 3 hours |
| P09 | 10 minutes |

These are budgets, not measurements.

## 6. Training pipeline inside P04

```mermaid
flowchart TB
  load[Load approved features] --> naive[Fit naive]
  naive --> snaive[Fit seasonal naive]
  snaive --> lgb[Fit LightGBM]
  lgb --> xgb[Fit XGBoost]
  xgb --> log[Log four runs]
```

Optuna, when enabled, wraps only LightGBM and XGBoost and only the backtest objective. The trial budget default is 10 for Profile A and 25 for Profile B. Profile D is manual.

## 7. Deployment and rollback

```mermaid
flowchart TB
  approve[Approval row] --> fetch[Fetch artifact by alias candidate]
  fetch --> hash{Checksum matches?}
  hash -->|no| abort[Abort and keep loaded model]
  hash -->|yes| smoke[Schema and smoke predict]
  smoke -->|fail| abort
  smoke -->|pass| swap[Swap cache pointer]
  swap --> health[Ready check]
  health -->|fail| restore[Reload previous champion]
  health -->|pass| done[Record deployment event]
```

Rollback is the same path with the previous version id. It does not retrain.

## 8. Monitoring

```mermaid
flowchart TB
  obs[New actuals or replay batch] --> dq[Data-quality checks]
  obs --> drift[Evidently data and prediction drift]
  obs --> perf[Accuracy if actuals exist]
  dq --> alerts[monitoring_alerts]
  drift --> alerts
  perf --> alerts
  api[API] --> prom[Prometheus]
  prom --> graf[Grafana]
```

Three separate statements are allowed in the UI:

| Evidence | Allowed statement |
|---|---|
| Feature distribution changed versus the reference window | Data drift detected |
| Prediction distribution changed | Prediction drift detected |
| MAE or WAPE worsened against arrived actuals | Performance degradation |

A distribution change is not labeled concept drift and is not labeled a performance failure. Seasonality is handled by comparing the same weekday mix, or by stating that the windows differ and the result is descriptive.

Reference window default: the training backtest period of the champion. Current window default: the last 28 replayed days. Both are stored on the report.

Infrastructure metrics: request rate, 5xx rate, p50/p95/p99 latency, process CPU and memory, pipeline duration, failed runs, model load failures, forecast job failures. Labels are `method`, `route` template, `status_class`, and `pipeline_name`.

## 9. Continuous training

```mermaid
flowchart TB
  trigger[Schedule, new data, confirmed degradation, sustained drift, or manual request] --> reason[Validate reason and cooldown]
  reason --> data{Enough new rows?}
  data -->|no| stop[Close request with insufficient_data]
  data -->|yes| busy{Retrain already running?}
  busy -->|yes| stop2[Return the active run]
  busy -->|no| train[P04 through P05]
  train --> ask[Request approval]
```

Cooldown default is 24 hours for automatic reasons. A manual administrator request can override the cooldown and that override is audited. One unstable day does not satisfy "confirmed degradation." The default confirmation is two consecutive monitoring windows beyond the threshold.

## 10. Historical replay

The replay engine is a clock plus a cursor on the daily fact table.

- Modes: daily step and weekly step.
- Controls: start date, speed, pause, resume.
- Determinism: the same start date, profile, and speed produce the same batch boundaries.
- At clock `T`, feature and training queries require `date <= T`.
- Actual-versus-predicted scoring uses rows whose dates are now on or before `T` and whose forecast origin was before those dates.

Scenarios 3, 4, and 5 in the brief (shift, validation failure, degradation) are produced by documented synthetic overlays on a copy of the series. The overlay id is stored on the replay run. The raw M5 files stay unchanged.

## 11. Separation of releases

| Release | Identifier |
|---|---|
| Application | Git tag `vX.Y.Z` and image tag |
| Dataset | Dataset version UUID and checksum |
| Model | Registered model version and alias |

An application release can ship with the same champion. A model release can ship without an application image change, as long as the feature contract version is supported by the running server. A contract mismatch fails the deployment smoke test.
