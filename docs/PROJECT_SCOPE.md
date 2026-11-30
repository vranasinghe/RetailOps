# Project scope

**Project:** RetailOps AI  
**Title:** End-to-end retail demand forecasting and inventory intelligence platform  
**Status:** Milestone 00 planning. Nothing in this document is implemented.  
**Date:** 2026-11-30  
**Portfolio:** https://venuja.online  
**Suggested repository name:** RetailOps-AI-MLOps-Platform

## 1. Purpose

RetailOps AI is a local, reproducible MLOps system for daily product-level demand forecasts and inventory decision support. The portfolio goal is to show the machine-learning lifecycle with evidence: versioned data, chronological evaluation, experiment tracking, controlled promotion, monitoring, and a dashboard that reads the running system.

The project is not a notebook that prints a single accuracy number, and it is not a dashboard with hardcoded charts.

## 2. Users

| User | Need |
|---|---|
| Retail and inventory managers | See demand, stockout risk, and reorder suggestions with the data source labeled. |
| Supply chain analysts | Compare stores, categories, and horizons. Export a forecast. |
| Data scientists and ML engineers | Train, compare, and register models without leaking future sales. |
| MLOps engineers | Run pipelines, inspect failures, promote, and roll back. |
| Administrators | Manage users, settings, and the audit log. |
| Viewers | Read dashboards they are allowed to open. |

## 3. In scope

The finished system, built across Milestones 01–10, includes:

1. Ingestion of the M5 sales, calendar, and price files after the operator accepts the dataset terms.
2. Schema and quality validation with outcomes `PASS`, `PASS_WITH_WARNINGS`, `FAIL`, and `QUARANTINED`.
3. Immutable raw storage, checksums, and dataset versions.
4. Deterministic dataset profiles for smoke tests, a CPU-friendly demo, a larger evaluation, and an optional full run.
5. Versioned features with lag, rolling, calendar, price, product, and store fields, shared by training and serving.
6. Naive and seasonal-naive baselines, LightGBM, and XGBoost.
7. Rolling-origin backtests and one locked holdout that is not used for model selection.
8. MLflow tracking and registry aliases `champion` and `challenger`.
9. Prefect workflows for ingest, validate, features, train, evaluate, forecast, monitor, retrain, and deploy/rollback.
10. A versioned FastAPI under `/api/v1` with authentication, authorization, and audit logs.
11. Forecast serving from the loaded champion, plus inventory suggestions when inventory inputs exist.
12. Drift and data-quality reports, Prometheus metrics, and Grafana dashboards.
13. A historical replay that never reveals future actuals before the replay clock.
14. A Next.js dashboard with the ten navigation areas in the brief.
15. Automated tests, CI, Docker Compose, and documentation that matches the code.

## 4. Out of scope for the MVP

- Kubernetes, Kafka, Terraform, Feast, and OpenTelemetry. They are optional later extensions.
- LSTM, Transformer, or other deep-learning forecasters.
- A claim of M5 WRMSSE leadership, revenue saved, or production uptime.
- Public cloud accounts, paid GPU training, or a deployment to venuja.online.
- Automatic champion replacement when a drift statistic moves.
- Redistribution of the M5 files.
- A mobile application and dark mode. Dark mode may follow the finished light theme.
- Multi-tenant billing and a public signup flow.

## 5. MLOps level this scope targets

Using the Google Cloud MLOps architecture description (continuous delivery and automation pipelines in machine learning):

https://docs.cloud.google.com/architecture/mlops-continuous-delivery-and-automation-pipelines-in-machine-learning

The target is **pipeline automation** (their Level 1) plus CI for the application and an approval gate before a model is released. Unattended continuous deployment of models (the far end of their Level 2) is intentionally excluded. See ADR-0010.

## 6. Assumptions

| ID | Assumption | If it is wrong |
|---|---|---|
| A1 | The operator can obtain the M5 files legally for local use. | Milestone 02's manual path waits. Synthetic tests still run. |
| A2 | Development happens on Windows with Docker Desktop. WSL2 is available for Linux-shaped containers. | Document PowerShell equivalents. Do not require a Linux host. |
| A3 | A laptop with 16 GB RAM can run the core profile and Profile B training one at a time. | Shrink Profile B or document the larger machine. |
| A4 | CPU training is enough for Profiles A and B. | Profile D stays optional. |
| A5 | One developer is the first administrator. | Seed script creates demo users from environment variables. |
| A6 | English UI copy is sufficient. | No i18n framework in the MVP. |
| A7 | Daily grain and horizons 7, 14, and 28 are the product. | Other grains need a new ADR. |

## 7. Repository boundary

The workspace today contains the master brief and these planning files. It is not a Git repository. Milestone 01 creates the monorepo skeleton, tooling, and the first commit **only if a commit is authorized**. This milestone does not initialize Git, because the execution instruction forbids an unapproved commit and Milestone 01 owns the engineering foundation.

The workspace path is under OneDrive (`C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`). That is a risk for Docker bind mounts and file locking (R-01). Moving the directory is an operator decision, not something this milestone does.

## 8. Success at the end of the program

The definition of done in the master brief is the program-level bar. Milestone 00 succeeds when the planning set is complete, sourced, and explicit about what is proposed. It does not succeed by claiming the platform runs.
