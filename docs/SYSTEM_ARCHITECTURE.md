# System architecture

**Status:** Target architecture. Phase 01 implements only the FastAPI process and its health routes. PostgreSQL, MLflow, Prefect, the web app, Prometheus, and Grafana are not running.  
**Date:** 2026-11-30  
**Decisions:** ADR-0001, ADR-0003, ADR-0005, ADR-0009, ADR-0010, ADR-0011

Diagrams below describe the system Milestone 01–08 are authorized to build. They are not a claim that those processes exist.

## 1. System context

```mermaid
flowchart LR
  subgraph people [People]
    manager[Manager and analyst]
    engineer[ML engineer]
    admin[Administrator]
  end

  subgraph retailops [RetailOps AI - proposed]
    web[Next.js dashboard]
    api[FastAPI modular monolith]
  end

  manager --> web
  engineer --> web
  admin --> web
  web -->|HTTPS JSON /api/v1| api
  api --> files[Local dataset files supplied by the operator]
  kaggle[Kaggle M5 download by the operator] --> files
```

The browser never receives database credentials, MLflow credentials, or object-store keys. Operators reach MLflow, Prefect, and Grafana only through compose ports bound to localhost, and those ports stay off the public interface.

## 2. Containers

```mermaid
flowchart TB
  web[apps/web Next.js]
  api[apps/api FastAPI]
  ml[ml package imported by api and flows]
  worker[Prefect worker]
  server[Prefect server]
  mlflow[MLflow tracking and registry]
  pg[(PostgreSQL 18.7)]
  vol[Artifact volume]
  prom[Prometheus]
  graf[Grafana]

  web --> api
  api --> ml
  api --> pg
  worker --> ml
  worker --> server
  worker --> mlflow
  server --> pg
  mlflow --> pg
  mlflow --> vol
  api --> mlflow
  prom --> api
  graf --> prom
```

Compose profiles:

| Profile | Processes | Purpose |
|---|---|---|
| `core` | PostgreSQL, API, web | Health checks and the dashboard shell |
| `mlops` | MLflow, Prefect server, Prefect worker | Training and registry |
| `observe` | Prometheus, Grafana | Latency and failure dashboards |

An S3-compatible process is added to `mlops` only after ADR-0005's follow-up ADR names a maintained server.

## 3. Backend modules

```mermaid
flowchart TB
  main[main.py router and middleware]
  main --> auth[auth]
  main --> users[users]
  main --> datasets[datasets]
  main --> forecasts[forecasts]
  main --> inventory[inventory]
  main --> experiments[experiments]
  main --> models[models]
  main --> pipelines[pipelines]
  main --> monitoring[monitoring]
  main --> deployments[deployments]
  main --> audit[audit]

  datasets --> mlval[ml.validation]
  forecasts --> infer[ml.inference]
  models --> registry[ml.registry]
  pipelines --> flows[pipelines.flows]
  inventory --> inv[ml inventory policy]
```

Rules:

- `apps/api` owns HTTP, transactions, and permissions.
- `ml` owns statistical code and has no FastAPI import.
- `pipelines` owns Prefect flow definitions and calls `ml`.
- Modules do not import another module's ORM models except through a public function.
- MLflow and Prefect are the systems of record for runs and flow attempts. PostgreSQL `retailops` stores references and business decisions.

## 4. Data engineering path

```mermaid
flowchart LR
  raw[data/raw immutable]
  ingest[ingest and checksum]
  long[daily fact table]
  valid[pandera validation]
  parquet[partitioned parquet]
  feat[feature table]
  raw --> ingest --> long --> valid --> parquet --> feat
  valid -->|FAIL or QUARANTINED| stop[training blocked]
```

Partitioning is by `store_id` once the row counts justify it. Profile A can stay a single parquet file. The layout is recorded in the dataset version so a reader does not guess.

## 5. Request path for a forecast

```mermaid
sequenceDiagram
  actor User
  participant Web
  participant API
  participant DB
  participant Model as Champion cache
  User->>Web: Request forecast
  Web->>API: POST /api/v1/forecasts/generate
  API->>API: Authorize and validate
  API->>DB: Create forecast job
  API-->>Web: 202 job id
  API->>Model: Batch predict at origin T
  Model-->>API: Predictions plus model version
  API->>DB: Store predictions
```

Small interactive requests may run inside the job worker immediately. The HTTP handler still returns after the job row is committed. The handler does not call `fit`.

## 6. Authentication sequence

```mermaid
sequenceDiagram
  actor User
  participant Web
  participant API
  participant DB
  User->>Web: Submit credentials
  Web->>API: POST /api/v1/auth/login
  API->>DB: Verify Argon2id hash
  API-->>Web: Set HttpOnly session cookie
  Web->>API: GET /api/v1/auth/me with cookie and CSRF token
  API->>DB: Load roles
  API-->>Web: User and permissions
```

Logout revokes the server-side session. A copied cookie stops working after expiry or revocation.

## 7. Persistence model

The logical groups in the brief (identity, retail, datasets, experiments, forecasts, pipelines, monitoring, deployments, audit) are the table families. Milestone 01 creates the migration toolchain and the first revision (extensions, `system_settings` if needed, and the health of an empty database). Domain tables land with the milestone that first writes them, so a migration is reviewed with its feature.

Conventions:

- Primary keys are UUID v7 or a sequential UUID generated by the database. The choice is fixed in the first migration and not mixed.
- Timestamps are `timestamptz` stored in UTC.
- Foreign keys and unique constraints are declared in migrations, not only in the ORM.
- Forecast prediction rows are indexed by `(forecast_run_id, store_id, product_id, target_date)`.
- Audit rows are append-only from the application role.

An ER diagram is produced with the first complete schema (Milestone 06) and updated when later tables appear. Drawing every column now would document a schema the code does not yet enforce.

## 8. Deployment view

```mermaid
flowchart TB
  operator[Operator on Windows or Linux]
  compose[Docker Compose]
  operator --> compose
  compose --> core[core profile]
  compose --> mlops[mlops profile]
  compose --> observe[observe profile]
```

One documented command starts the core profile. Cloud deploy, image registries, and DNS for venuja.online wait for explicit authorization. Nginx is introduced only if a single origin in front of web and API is required for the demo; until then the web app proxies `/api` in development.

## 9. Repository layout to create in Milestone 01

The brief's tree is the layout, with these adjustments:

| Path | Adjustment |
|---|---|
| `docs/` | Planning documents and ADRs already live here. |
| `data/raw` and `data/synthetic` | Git keeps `.gitkeep` and generators. Data files stay untracked. |
| `notebooks/` | Optional exploration. Not a production path. A notebook that disagrees with `ml` is not a source of truth. |
| Root `README.md` | Points at planning docs until Milestone 10 replaces it with reproduction steps. |

## 10. Compatibility notes that affect the design

- SQLAlchemy 2.1 speaks psycopg 3. Async database access is not required for the MVP, so the `asyncio` extra and greenlet are not taken unless a measured need appears.
- Pandas 3 is the data API. Code written against pandas 2 examples must be checked.
- Evidently 0.7 drift metrics skip nulls. Null-rate checks are a separate validation, not a drift chart.
- High-cardinality labels (product id, request id) are logs and database columns, not Prometheus labels.
