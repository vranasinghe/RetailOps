# Phase 07 report

**Phase:** 07 — Monitoring, historical replay, and continuous training  
**Date:** 2026-11-30  
**Status:** PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

Replay releases rows only up to a simulated clock. Evidently 0.7.23 compares a 28-day current window with the previous 28 days. Accuracy stays pending until the actual day is on or before that clock. A sustained-drift fixture records a retraining request and leaves the champion alias at version 3. Grafana 13.3.2 loaded the dashboard and was then removed. This process is not a production deployment. PostgreSQL was not started, and the Prometheus server was not started.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. Nothing was committed or pushed. |
| Runtime | CPython 3.12.13 through `uv run` |
| Evidently | 0.7.23. Import needs a one-function shim because pandas 3.1.1 removed `infer_dtype_from_object`. The shim uses `pandas.api.types.pandas_dtype(value).type`. No newer 0.7 release contains the upstream fix. |
| pandas | 3.1.1, unchanged |
| Prometheus client | 0.24.1. Process gauges use psutil 7.2.2. |
| Grafana | Image `grafana/grafana:13.3.2` started on port 13000, loaded dashboard uid `retailops-ops`, then `docker rm -f retailops-grafana-p07` removed it. |
| Prometheus server | Not started. `infrastructure/prometheus/prometheus.yml` is the scrape file. |
| Champion | Tests read alias `champion` on `retailops-demand` as version `3` after the retraining request. Promotion and rollback in this phase used an in-memory registry. |
| Synthetic labeling | Every replay scenario sets `synthetic_scenario` and `synthetic_overlay`. Shocked series also set `synthetic_shock`. |

## 2. What was implemented

- `ReplayEngine` advances by day or week, pauses, and returns rows with `date <= clock`. `sale_on` raises `FutureSalesBlocked` for a later day.
- Nine scenarios are overlays on a copy: stable, seasonal increase, distribution shift, validation failure, performance degradation, candidate retraining, successful promotion, rejected candidate, and failed deployment. The source frame is not rewritten.
- Data-quality checks count nulls, schema gaps, duplicate keys, negative sales, staleness, and a new category. Drift uses Evidently `DataDriftPreset` with Wasserstein distance and threshold `0.1`. A distribution change is stored as data drift or prediction drift. `concept_drift_claimed` is false.
- Forecast scoring returns `pending` when actuals are missing or dated after the clock, and `scored` only for released actuals.
- Reports, alerts, acknowledgements, and retraining decisions are stored in SQLite. Automatic retraining waits for two consecutive windows, respects a 24-hour cooldown, and refuses a second run. A manual override is stored as its own requested row. None of these paths call `approve` or change the file-backed champion.
- `/metrics` exposes request rate, latency, status class, process CPU, process memory, pipeline, model-load, and forecast series. Labels are method, route template, status class, and pipeline name.
- The Grafana dashboard is `infrastructure/grafana/dashboards/retailops.json`.

## 3. Evidence

`uv run ruff check .` passed. `uv run ruff format --check .` reported 295 files already formatted. `uv run mypy` reported `Success: no issues found in 102 source files`.

`uv run pytest -q` reported `76 passed, 38 warnings in 127.75s`. New warnings come from Evidently, Plotly, and Litestar while the drift report imports. They do not fail the suite.

One direct drift run on the labeled shift overlay, as of `2011-04-21`, returned:

| Field | Value |
|---|---|
| Shock | `level_shift_last_14_days` |
| Method | `wasserstein` |
| Threshold | `0.1` |
| Sample size | `28` |
| Reference window | `2011-02-25` through `2011-03-24` |
| Current window | `2011-03-25` through `2011-04-21` |
| Weekday counts | 4 of each weekday in both windows (`same_weekday_counts`) |
| Data drift | `True` |
| Prediction drift | `True` |
| Concept drift claimed | `False` |

Grafana `GET /api/health` returned version `13.3.2` and `"database": "ok"`. `GET /api/dashboards/uid/retailops-ops` returned slug `retailops-operations` and url `/d/retailops-ops/retailops-operations`, created `2026-11-30T15:29:16Z`. The container was removed after that read.

## 4. Acceptance

| ID | Result | Evidence |
|---|---|---|
| M07-01 | Pass | The shift report stores both windows, sample size 28, method `wasserstein`, and threshold 0.1. |
| M07-02 | Pass | `score_forecast` and `GET /api/v1/monitoring/performance` return `pending` when actuals are absent. A target date after the clock stays pending. A released actual returns `scored`. |
| M07-03 | Pass | `sale_on("2011-02-04")` raises `FutureSalesBlocked` while the clock is `2011-02-03`. The visible frame does not contain that date. The same query succeeds after one advance. |
| M07-04 | Pass | All nine scenario names run. Each visible frame is tagged `synthetic:<name>`. Weekend, level-shift, negative-sales, and zero-prediction shocks are present. |
| M07-05 | Pass | `/metrics` after `GET /health/live` contains `retailops_http_requests_total` and `route="/health/live"`. The body does not contain `product_id`. |
| M07-06 | Pass | One drift report returns `not_sustained`. A second returns `requested` with `changes_champion` false. The MLflow alias stayed version `3`. One performance flag returns `not_confirmed`. An active run returns `active_run`. A second automatic request inside 24 hours returns `cooldown`. A manual override returns `requested`. |
| M07-07 | Pass | Grafana 13.3.2 loaded uid `retailops-ops` from the repository JSON. |

A failed dataset outcome makes `evaluate_gates` return `passed` false, and that path does not promote. An in-memory activation to version 4, a forced failure toward version 5, and a rollback leave that registry on version 3. The file-backed champion was not the registry under test.

Mandatory criteria M07-01 through M07-06 pass. Should criterion M07-07 passes. Score: **PASS**.

## 5. What this does not show

- PostgreSQL 18.7 was not smoke-tested. Monitoring history in the tests is SQLite.
- The Prometheus server did not scrape the API. The test read the process exposition directly.
- Grafana ran only long enough to load the dashboard, then the container was removed.
- The successful promotion and the failed activation used `MemoryRegistry`. They did not change alias version 3.
- The drift numbers above are from a repeating synthetic series with a labeled +12 level shift. They are not M5 and they are not a production drift rate.
- No latency target, uptime, or business-savings claim follows from this run.
