# RetailOps AI

End-to-end retail demand forecasting and inventory intelligence, built as a local MLOps system.

RetailOps versions a retail panel, trains chronological forecasts, tracks experiments, and serves an approved model through a role-aware API and console. Promotion of the champion alias stays behind a human approval. A read-only demonstration can open the console without granting write access.

This repository runs on a workstation. It is not a production deployment, and it has not been published to [venuja.online](https://venuja.online). The measured forecast scores use the synthetic smoke dataset `b3e3c82959344c99`. They are not M5 competition results.

## What it does

- Ingests a profiled dataset, rejects invalid files, and keeps the raw bytes unchanged.
- Builds direct forecast rows for horizons of 7, 14, and 28 days, with leakage checks on the features.
- Trains naive, seasonal naive, LightGBM, and XGBoost models and selects on rolling-origin validation.
- Logs runs to MLflow and moves the `champion` alias only after approval.
- Orchestrates nine Prefect flows. The deployment flow refuses to move the champion alias on its own.
- Serves forecasts, inventory decisions, drift status, and replay state from the API.
- Presents those responses in a Next.js console. Empty and error states stay empty.
- Offers a visitor session that can read the console and cannot change records.

On the synthetic smoke panel, Phase 03 recorded a holdout WAPE of 0.13295485140703583 across 15 series and three horizons. LightGBM version 3 is the champion on the tracking store used for that work. The figure and the alias are documented in the milestone reports. They are not a business result.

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

From the repository root:

```powershell
uv sync --python 3.12 --all-groups
Copy-Item .env.example .env
```

Leave the password fields empty unless you are starting Compose. Do not commit `.env`.

## Run the API and console

```powershell
uv run python -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

- `GET http://127.0.0.1:8000/health/live` returns 200.
- `GET http://127.0.0.1:8000/health/ready` returns 200 when `RETAILOPS_DATABASE_URL` is empty.
- The same readiness route returns 503 when that URL is set and PostgreSQL cannot be reached. The body does not include the URL.

In a second terminal:

```powershell
cd apps/web
npm install
npm run dev
```

Open `http://127.0.0.1:3000/login`. The dev server proxies `/api`, `/health`, and `/pipelines` to `http://127.0.0.1:8000`. Set `RETAILOPS_API_ORIGIN` before `npm run dev` when the API uses another port.

Application tables need a database URL and a migration. Both administrator variables must be set, or no administrator is created.

```powershell
$env:RETAILOPS_APP_DATABASE_URL = "sqlite:///data/app.sqlite"
uv run alembic -c alembic.ini upgrade head
$env:RETAILOPS_ADMIN_USERNAME = "operator"
$env:RETAILOPS_ADMIN_PASSWORD = "<local password>"
uv run python -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

## Read-only demonstration

Set `RETAILOPS_DEMO_MODE=true` and `RETAILOPS_APP_DATABASE_URL` before the API starts. The process creates a user named `visitor` with the role `viewer`. The password is random, is not printed, and is not returned. The login page shows **Enter the read-only demonstration**.

That session can read the console. Every other change, including an administrator write, returns `403` with code `demo_read_only`. Login, logout, and the demonstration session remain available. Leave the mode `false` on an operator workstation, and do not set an administrator password on a process you expose beyond your own machine.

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

Optional profiles are `tracking`, `artifacts`, `orchestration`, `training`, and `monitoring`. Their variables are in [infrastructure/README.md](infrastructure/README.md). MinIO is not the MLflow artifact store. The training worker also needs the orchestration profile. The core profile is the one that has been started and then stopped. The other profiles are prepared in Compose.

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
uv run pytest
```

In `apps/web`:

```powershell
npm test
npm run test:e2e
```

`npm run test:e2e` starts a disposable API on port 8010 and the console on port 3010. It uses an empty MLflow URI and does not move the file-backed champion.

The latest recorded counts are in [the Phase 10 report](docs/milestones/PHASE_10_REPORT.md): pytest 86 passed, Vitest 9 passed, and Playwright 2 passed. The GitHub Actions runs of 2026-11-30 failed on ruff, on `tsc` before route types existed, and on the `training` Compose profile. Those causes were fixed locally on 2026-12-14. The workflows have not run on GitHub since.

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

## Limitations

M5 files are not in this repository. Optuna was not run. The file-backed champion was not rolled back in a live drill. There is no backup job, and inference latency was not measured. The full list is in [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

No license file is included.
