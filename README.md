# RetailOps AI

Retail planners need to decide how much to order when demand and delivery dates are uncertain. RetailOps AI connects chronological demand forecasts to constrained purchase recommendations, human review and model recovery.

**Validation maturity** | Local synthetic demonstration. No M5 benchmark, paid deployment or measured business ROI. Security findings still block release.

[Five-minute walkthrough](docs/DEMO_SCRIPT.md) | [Portfolio](docs/PORTFOLIO.md) | [OpenAPI](docs/API_DOCUMENTATION.md) | [Architecture](docs/diagrams/IMPLEMENTED.md) | [Evidence](docs/milestones/PHASE_19_REPORT.md)

![Synthetic inventory policy comparison in the console](docs/portfolio/screenshots/impact-desktop.png)

## What it does

- Ingests a profiled dataset, rejects invalid files, and keeps the raw bytes unchanged.
- Builds direct forecast rows for horizons of 7, 14, and 28 days, with leakage checks on the features.
- Trains naive, seasonal naive, LightGBM, and XGBoost models and selects on rolling-origin validation.
- Logs runs to MLflow and moves the `champion` alias only after approval.
- Orchestrates nine Prefect flows. The deployment flow refuses to move the champion alias on its own.
- Serves forecasts, inventory decisions, drift status, and replay state from the API.
- Presents those responses in a Next.js console. Empty and error states stay empty.
- Offers a visitor session that can read the console and cannot change records.

## Evidence and trade-offs

- The [early smoke experiment](docs/milestones/PHASE_03_REPORT.md) measured WAPE 13.30% on 15 synthetic series at three horizons. Its historical champion was LightGBM v3. A fresh installation has no guaranteed alias.
- The separate [Phase 12 experiment](docs/reports/phase12_synthetic/metrics.json) measured WAPE 41.47% and MAE 1.736 on 672 synthetic observations. Panel difficulty and evaluation protocols differ. [Model cards](docs/MODEL_CARD.md) explain the distinction.
- The [inventory simulation](docs/reports/BUSINESS_IMPACT_EVALUATION.md) evaluated nine policies across 2,376 paired synthetic runs. Normal demand cost fell 36.95% against the original heuristic and 1.45% against probabilistic ordering. In the surge scenario the proposed policy cost 1.98% more than probabilistic ordering. [Method and assumptions](docs/business/INVENTORY_SIMULATION_METHODOLOGY.md).
- The [isolated recovery drill](docs/milestones/PHASE_16_REPORT.md) restored a small encrypted snapshot through prediction in 58.844 seconds. [Monitoring and release controls](docs/operations/PHASE_17.md) cover Prometheus, Grafana and MLflow rollback.

## Architecture

Next.js and TypeScript call FastAPI. SQLAlchemy and Alembic manage application state in SQLite or PostgreSQL. Prefect orchestrates ingestion and training, MLflow versions models and an optional worker drains durable forecast jobs. Recommendations use feasible pack search, demand and lead scenarios and dated inventory. A reviewer decides whether to accept a recommendation. The application places no supplier orders.

[Sales replay screenshot](docs/portfolio/screenshots/replay-desktop.png) | [Mobile console](docs/portfolio/screenshots/replay-mobile.png) | [Engineering decisions](docs/adr/ADR-0015-portfolio-decisions.md)

## Layout

| Path | Responsibility |
|---|---|
| `apps/api` | FastAPI service, sessions, forecasts, inventory, and deployment controls |
| `apps/web` | Next.js console |
| `ml` | Ingestion, features, training, tracking, monitoring, replay, and serving |
| `pipelines` | Prefect flows |
| `infrastructure` | Dockerfiles and Compose profiles |
| `docs` | Architecture, runbooks, cards, and milestone evidence |
| `tests` | API, data, model, and failure-drill tests |

## Requirements

- [uv](https://docs.astral.sh/uv/) with CPython 3.12. `requires-python` excludes 3.13 and newer.
- Node.js 24. The console on the development machine used 24.16.0. The web image pins `node:24.16.0-bookworm-slim`. ADR-0009 names 24.22.3.
- Docker Engine with Compose v2, only when you start the containers.

## Run the read-only demonstration

Use a disposable checkout with Python 3.12 and Node 24. Run from the repository root in PowerShell. Choose a new database path. No download or model registration is required for the synthetic views.

```powershell
uv sync --frozen --all-groups
New-Item -ItemType Directory -Force data | Out-Null
$env:RETAILOPS_APP_DATABASE_URL = "sqlite:///data/portfolio.sqlite"
$env:RETAILOPS_DEMO_MODE = "true"
uv run --frozen alembic -c alembic.ini upgrade head
uv run --frozen python -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

In another terminal from the repository root run

```powershell
Set-Location apps/web
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open [local login](http://127.0.0.1:3000/login) and enter the read-only demonstration. Use Sales replay and Business Impact even when the catalog and registry are empty. The API serves [interactive docs](http://127.0.0.1:8000/docs). The visitor session blocks operational writes. For operator testing use a separate DB with demo mode disabled and both administrator variables from [.env.example](.env.example) supplied securely. Keep secrets outside Git.

## Deployment and security

Keep services on loopback. Read the [security assessment](docs/security/SECURITY_ASSESSMENT.md), [VM plan](docs/deployment/CLOUD_DEPLOYMENT.md) and [restore runbook](docs/operations/BACKUP_AND_RESTORE.md) before changing exposure. No hosted demo is asserted.

## Containers

The `core` profile starts PostgreSQL 18.7, the API, and the console. The API and console bind to `127.0.0.1`. PostgreSQL publishes no host port.

```powershell
$env:RETAILOPS_POSTGRES_PASSWORD = "<local password>"
docker compose -f infrastructure/compose.yaml --profile core up --build
```

When `api` and `web` are healthy:

- `GET http://127.0.0.1:8000/health/live`
- `GET http://127.0.0.1:8000/health/ready` includes `"database": "ok"`
- `http://127.0.0.1:3000/login`

The web image bakes `RETAILOPS_API_ORIGIN=http://api:8000` at build time. A different API address requires a web image rebuild.

Stop the stack with:

```powershell
docker compose -f infrastructure/compose.yaml --profile core down
```

That leaves the named volume `retailops_postgres-data` in place. Add `-v` only when you intend to delete that data.

The default tracking profile uses local artifacts. The [isolated staging overlay](docs/deployment/LOCAL_DEPLOYMENT.md) uses a private object bucket. The monitoring profile adds Prometheus, Grafana and Alertmanager.

## Data, training, and the registry

Ingestion does not download M5. After you accept the Kaggle rules and download the files into `data/raw/m5/`, `uv run python -m ml.ingestion.cli ingest-m5 --data-root data --m5-dir data/raw/m5 --profile smoke --accepted-rules-on <date>` checks and ingests them. See [docs/DATASET_DOCUMENTATION.md](docs/DATASET_DOCUMENTATION.md).

```powershell
uv run python -m ml.ingestion.cli stage-smoke --data-root data --params params.yaml
uv run python -m ml.forecasting.cli --data-root data --config configs/models/phase03.yaml --output models/phase03 --figures docs/eda/phase03
```

Add `--tune --n-trials 20` to the training command to run the Optuna study first. See [docs/FORECASTING_GUIDE.md](docs/FORECASTING_GUIDE.md). `configs/models/phase03.yaml` points at dataset version `b3e3c82959344c99`. If `stage-smoke` creates a different version id, point the config at that id before training.

Tracking defaults to `data/mlflow/tracking.sqlite`. Do not run `publish` against a tracking database whose champion alias you need to keep. A fresh database can be published with an approver name you choose:

```powershell
uv run python -m ml.tracking.cli serve
uv run python -m ml.tracking.cli publish --tracking-uri http://127.0.0.1:5001 --approver <name>
```

`publish` logs the four forecast families and can move the champion alias on the tracking URI you pass. Read [the Phase 04 report](docs/milestones/PHASE_04_REPORT.md) before repeating it.

## Pipelines

```powershell
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"
uv run python -m pipelines.cli serve --host 127.0.0.1 --port 4200
uv run python -m pipelines.cli ensure-infrastructure
```

Flow names and the closed behavior of `p09-deployment` are in [pipelines/README.md](pipelines/README.md). Administrator activation is the API path that can move the champion alias. A failed activation restores the previous alias in the registry gateway under test.

## Tests

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run --frozen pytest -m "not real_m5"
```

In `apps/web`:

```powershell
npm test
npm run test:e2e
```

`npm run test:e2e` starts a disposable API on port 8010 and the console on port 3010. It uses an empty MLflow URI and does not move the file-backed champion.

See [current verification](docs/milestones/PHASE_19_REPORT.md) and the [test matrix](docs/TESTING_STRATEGY.md). The last verified Phase 15 PR failed security checks.

## Documentation

| Document | Purpose |
|---|---|
| [System architecture](docs/SYSTEM_ARCHITECTURE.md) | Containers and boundaries |
| [Implemented diagrams](docs/diagrams/IMPLEMENTED.md) | Diagrams that match the Compose file |
| [MLOps architecture](docs/MLOPS_ARCHITECTURE.md) | Lifecycle and promotion gates |
| [Data card](docs/DATA_CARD.md) | The synthetic panel |
| [Model card](docs/MODEL_CARD.md) | Champion version 3 |
| [Deployment guide](docs/DEPLOYMENT_GUIDE.md) | Local and Compose operation |
| [Security architecture](docs/SECURITY_ARCHITECTURE.md) | Sessions, roles, and demonstration mode |
| [Limitations](docs/LIMITATIONS.md) | What is not production-ready |
| [Case study](docs/PORTFOLIO_CASE_STUDY.md) | Metrics copied from milestone reports |
| [Demo script](docs/DEMO_SCRIPT.md) | Five-minute narration |
| [Scorecard](docs/audits/PHASE_10_SCORECARD.md) | Weighted audit, 78 / 100 |

Screenshots from the running console are in [docs/portfolio/screenshots](docs/portfolio/screenshots). The graphic mark is [docs/portfolio/thumbnail.svg](docs/portfolio/thumbnail.svg).

## Limitations and next steps

Validate on authorized historical inputs, calibrate uncertainty with actual outcomes, clear dependency blockers and rehearse multi-worker recovery before any pilot. See [limitations](docs/LIMITATIONS.md) and [contribution guidance](CONTRIBUTING.md). No public code license is confirmed. Dataset access and redistribution rights must be established separately.
