# Monitoring guide

**Date:** 2026-11-30

## Reports

`GET /api/v1/monitoring/drift` returns the latest stored report: reference window, current window, sample size, method, and threshold when a report exists. A forecast with no actual is `pending` in the API payload. Phase 07 is the evidence (`docs/milestones/PHASE_07_REPORT.md`).

The console monitoring page reads those routes. Synthetic shocks are labeled. Historical replay is labeled separately.

## Metrics

The API exposes Prometheus text on `/metrics` through `prometheus-client` 0.24.1. The exposition has no `product_id` label. The Compose file `infrastructure/prometheus/prometheus.compose.yml` scrapes `api:8000`. The local file `infrastructure/prometheus/prometheus.yml` still targets `127.0.0.1:8000`. The Prometheus server container was not started.

## Grafana

Dashboard JSON `retailops-ops` is in the repository. Phase 07 loaded it in Grafana 13.3.2 on port 13000 and then removed the container `retailops-grafana-p07`. The Compose monitoring profile was not started in Phase 09.

## Retraining signal

Two consecutive drift windows can store a retraining request. The request does not change the champion alias. A 24-hour cooldown and an active-run check apply. See `docs/RETRAINING_GUIDE.md`.
