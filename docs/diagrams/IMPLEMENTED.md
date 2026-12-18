# Implemented diagrams

**Date:** 2026-11-30

These diagrams describe the code and `infrastructure/compose.yaml` as they exist. A node marked **prepared** has a Compose service or module and was not started in the Phase 09 or Phase 10 checks. A node marked **implemented** has been executed in a milestone test or a recorded local run.

## 1. System context

```mermaid
flowchart LR
    visitor["Operator or read-only visitor"] --> web["Next.js console\nimplemented"]
    web --> api["FastAPI\nimplemented"]
    api --> appdb["Application database\nimplemented"]
    api --> catalog["Dataset catalog SQLite\nimplemented"]
    api --> registry["MLflow file registry\nimplemented"]
    api --> flows["Prefect flows\nimplemented in-process"]
    prefectServer["Prefect server\nprepared"] -.-> flows
```

## 2. Container architecture

Profiles are the Compose profile names. Only `core` was started, and it was stopped afterward.

```mermaid
flowchart TB
    subgraph core["profile core — started in Phase 09"]
        postgres["postgres:18.7\nno host port"]
        migrate["migrate\nretailops-api:local"]
        api["api\n127.0.0.1:8000"]
        web["web\n127.0.0.1:3000"]
        migrate --> postgres
        api --> postgres
        web --> api
    end
    subgraph tracking["profile tracking — prepared"]
        mlflow["mlflow\nfile artifacts\nno host port"]
        mlflow --> postgres
    end
    subgraph artifacts["profile artifacts — prepared"]
        minio["minio\nno host port"]
        minioInit["minio-init"]
        minioInit --> minio
    end
    subgraph orchestration["profile orchestration — prepared"]
        prefect["prefect:3.9.5\nno host port"]
        prefect --> postgres
    end
    subgraph training["profile training — prepared"]
        worker["training-worker\nretailops-api:local"]
        worker --> prefect
    end
    subgraph monitoring["profile monitoring — prepared"]
        prometheus["prometheus\nno host port"]
        grafana["grafana\n127.0.0.1:13000"]
        prometheus --> api
        grafana --> prometheus
    end
```

Base Compose uses a local artifact volume. The isolated Phase 16 VM overlay proxies artifacts through MLflow to a project-specific versioned bucket.

## 3. Backend components

```mermaid
flowchart LR
    routes["apps/api/app/api/v1.py"] --> identity["identity sessions"]
    routes --> forecasts["forecast jobs"]
    routes --> inventory["inventory decisions"]
    routes --> deploy["DeploymentController"]
    routes --> monitor["monitoring store"]
    deploy --> registry["MlflowRegistry"]
    forecasts --> registry
    registry --> checksum["artifact checksum"]
```

## 4. Data engineering pipeline

```mermaid
flowchart LR
    raw["Raw files inside data root"] --> ingest["ml.ingestion"]
    ingest --> report["Catalog row and report"]
    report --> gate{"FAIL or QUARANTINED"}
    gate -->|yes| stop["Training entry refuses the version"]
    gate -->|no| features["Feature rows phase03.1"]
```

## 5. Feature engineering pipeline

```mermaid
flowchart LR
    panel["Long sales panel"] --> calendar["Calendar join"]
    calendar --> price["Price as-of origin"]
    price --> lags["Lags and shifted rolling windows"]
    lags --> direct["Direct rows for horizons 7, 14, 28"]
```

A feature that includes `y(T+1)` or an unshifted rolling window fails the leakage test.

## 6. Model training pipeline

```mermaid
flowchart LR
    rows["Trainable rows"] --> probe["5-tree finite MAE probe"]
    probe --> folds["Rolling-origin validation"]
    folds --> select["Select by mean validation WAPE, then MAE"]
    select --> holdout["Open the locked window after selection"]
    holdout --> refit["Refit the selected model"]
```

Candidates that run: naive, seasonal naive, LightGBM, XGBoost. Phase 12 also ran a separate offline Optuna experiment.

## 7. Model registry workflow

```mermaid
flowchart LR
    run["MLflow run"] --> gates["Acceptance gates"]
    gates -->|fail| rejected["decision rejected\nno champion alias"]
    gates -->|pass| challenger["alias challenger\npending_approval"]
    challenger --> human["Human approver"]
    human -->|approve| champion["alias champion"]
    human -->|reject| stay["champion unchanged"]
```

Stage-transition APIs are not called. The active version depends on the configured registry.

## 8. Model deployment workflow

```mermaid
flowchart LR
    request["POST /deployments\nrecords a request"] --> admin["Administrator activate"]
    admin --> check["Checksum and one-row prediction"]
    check -->|pass| alias["champion alias moves"]
    check -->|fail| restore["previous alias restored"]
    p09["Prefect p09-deployment"] --> refuse["Fails closed\nalias not moved"]
```

## 9. Monitoring architecture

```mermaid
flowchart LR
    api["API process"] --> promClient["prometheus-client exposition\nno product_id label"]
    windows["Released rows"] --> evidently["Evidently 0.7.23"]
    evidently --> store["Monitoring SQLite"]
    store --> console["Monitoring page"]
    promServer["Prometheus server\nprepared"] -.-> api
    grafana["Grafana JSON\nloaded once in Phase 07"] -.-> promServer
```

## 10. Continuous training workflow

```mermaid
flowchart LR
    drift["Two consecutive drift windows"] --> request["Retrain request"]
    request --> cooldown["24-hour cooldown and one active run"]
    cooldown --> p08["p08-retraining\ntrains and registers"]
    p08 --> gates["Gates against\nthe champion"]
    gates -->|pass| challenger["Challenger alias\npending approval"]
    gates -->|fail| rejected["Rejected"]
    challenger --> hold["Does not call approve\nchampion stays"]
```

## 11. Model rollback workflow

```mermaid
flowchart LR
    failed["Activation check fails"] --> previous["Gateway promotes the previous version"]
    previous --> cache["Champion cache restored"]
    operator["Administrator rollback call"] --> alias["Alias set to the requested version"]
```

The file-backed champion was not rolled back in a live drill. The MemoryRegistry test restored version 3 after a forced failure.

## 12. Database ER

The application tables are drawn in [docs/database/ER.md](../database/ER.md). Dataset reports, pipeline runs, MLflow, and Prefect stay outside that schema.

## 13. Authentication sequence

```mermaid
sequenceDiagram
    participant Browser
    participant API
    participant DB
    Browser->>API: POST /api/v1/auth/login
    API->>DB: Argon2id verify and session row
    API-->>Browser: HttpOnly cookie and csrf_token
    Browser->>API: POST mutation with x-csrf-token
    API-->>Browser: 200 or 403
```

When `RETAILOPS_DEMO_MODE` is true, `POST /api/v1/auth/demo` creates a session for `visitor`. Login, demo login and logout remain available. Other writes return `demo_read_only`.

## 14. Forecast generation sequence

```mermaid
sequenceDiagram
    participant Browser
    participant API
    participant Registry
    participant DB
    Browser->>API: POST /api/v1/forecasts
    API->>DB: job queued
    API-->>Browser: 202 and job id
    API->>Registry: load checked champion
    API->>DB: rows with model version and origin
```

Demonstration mode rejects this POST.

## 15. Docker deployment architecture

```mermaid
flowchart TB
    loop["127.0.0.1"] --> webPort["web:3000"]
    loop --> apiPort["api:8000"]
    loop --> grafanaPort["grafana:13000\nmonitoring profile"]
    webPort --> net["network retailops"]
    apiPort --> net
    net --> postgres["postgres\nunpublished"]
    net --> mlflow["mlflow\nunpublished"]
    net --> prefect["prefect\nunpublished"]
    net --> minio["minio\nunpublished"]
    net --> prom["prometheus\nunpublished"]
```

Volumes: `postgres-data`, `mlflow-artifacts`, `minio-data`, `prefect-data`, `prometheus-data`, `grafana-data`.

## 16. Current evidence and service boundaries

```mermaid
flowchart LR
  fixture[Seeded synthetic panel] --> replay[Static sales replay]
  simulator[Matched simulation paths] --> impact[Static impact report]
  replay --> console[Next.js]
  impact --> console
  console --> api[FastAPI]
  api --> queue[(Forecast tasks)]
  queue --> worker[Worker]
  worker --> registry[Verified MLflow model]
  registry --> bucket[VM overlay private S3]
  api --> reports[(Monitoring reports)]
  prom[Prometheus] --> api
  prom --> alert[Alertmanager]
  grafana[Grafana] --> prom
```

The API and optional workers must be configured against the same stores. Public alert delivery is disabled.
