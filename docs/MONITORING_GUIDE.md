# Monitoring guide

**Date:** 2026-11-30, performance section added 2026-12-14

## Reports

`GET /api/v1/monitoring/drift` returns the latest stored report: reference window, current window, sample size, method, and threshold when a report exists. A forecast with no actual is `pending` in the API payload. Phase 07 is the evidence (`docs/milestones/PHASE_07_REPORT.md`).

The console monitoring page reads those routes. Synthetic shocks are labeled. Historical replay is labeled separately.

## Forecast performance

`POST /api/v1/monitoring/performance/evaluate` takes the newest completed forecast job and matches each row with the actual sale for its item, store, and target date. Actual sales come from the job's dataset version, so only released rows are read. Without a `clock` the last released day is used; a target date after the clock is counted in `pending_rows` and is not scored.

The stored report has MAE, RMSE, WAPE, and forecast bias for all scored rows, plus WAPE by store, by category, and by horizon. It also records the scored window, the model version, and the dataset version. `GET /api/v1/monitoring/performance` returns the latest stored report, and the console monitoring page shows it.

WAPE above `wape_threshold` in `configs/monitoring/policy.yaml` (0.8) marks the window `performance_degraded`. A degraded window adds a `performance` alert and asks the retraining trigger with reason `performance_degradation`. The trigger counts consecutive degraded performance reports, so one bad window returns `not_confirmed` and the second returns `requested`. The `min_new_rows` check uses the sales released after the forecast origin. The cooldown and active-run checks still apply, and the champion alias does not move.

Scoring is run by an API call. No schedule runs it yet.

## Metrics

The API exposes Prometheus text on `/metrics` through `prometheus-client` 0.24.1. The exposition has no `product_id` label. The Compose file `infrastructure/prometheus/prometheus.compose.yml` scrapes `api:8000`. The local file `infrastructure/prometheus/prometheus.yml` still targets `127.0.0.1:8000`. The Prometheus server container was not started.

## Grafana

Dashboard JSON `retailops-ops` is in the repository. Phase 07 loaded it in Grafana 13.3.2 on port 13000 and then removed the container `retailops-grafana-p07`. The Compose monitoring profile was not started in Phase 09.

## Retraining signal

Two consecutive drift windows, or two consecutive degraded performance windows, can store a retraining request. The request does not change the champion alias. A 24-hour cooldown and an active-run check apply. See `docs/RETRAINING_GUIDE.md`.
