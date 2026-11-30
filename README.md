# RetailOps AI

End-to-end retail demand forecasting and inventory intelligence, run locally.

This repository is a local MLOps system. It is not a production deployment, and it is not published to venuja.online. The forecast numbers in the milestone reports come from the synthetic smoke dataset `b3e3c82959344c99`. They are not M5 competition scores.

## What you need

- [uv](https://docs.astral.sh/uv/) and CPython 3.12. This project rejects 3.13 and newer in `requires-python`.
- Node.js 24.16.0 was used for the console on this machine. ADR-0009 names 24.22.3 for the container base image. The web Dockerfile pins `node:24.16.0-bookworm-slim`.
- Docker Engine with Compose v2, only if you start the containers. Phase 09 used Docker Engine 29.8.2.

From the repository root:

```powershell
uv sync --python 3.12 --all-groups
```

## Local API and console

Copy the example environment and leave the password fields empty unless you are starting Compose.

```powershell
Copy-Item .env.example .env
```

Start the API on the loopback interface. An empty `RETAILOPS_DATABASE_URL` makes readiness report `database: not_configured`.

```powershell
uv run uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

- `GET http://127.0.0.1:8000/health/live` returns 200.
- `GET http://127.0.0.1:8000/health/ready` returns 200 when the database URL is empty, and 503 when that URL is set and PostgreSQL cannot be reached. The body does not include the URL.

In a second terminal:

```powershell
cd apps/web
npm install
npm run dev
```

Open `http://127.0.0.1:3000/login`. The dev server proxies `/api`, `/health`, and `/pipelines` to `http://127.0.0.1:8000`. Set `RETAILOPS_API_ORIGIN` before `npm run dev` if the API is on another port.

The application database stays empty until you set both `RETAILOPS_APP_DATABASE_URL` and a user. Example for a local SQLite file:

```powershell
$env:RETAILOPS_APP_DATABASE_URL = "sqlite:///data/app.sqlite"
uv run alembic -c alembic.ini upgrade head
$env:RETAILOPS_ADMIN_USERNAME = "operator"
$env:RETAILOPS_ADMIN_PASSWORD = "<local password>"
uv run uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

Both administrator variables must be set or no administrator is created. Do not commit that password.

## Read-only demonstration

Set `RETAILOPS_DEMO_MODE=true` and set `RETAILOPS_APP_DATABASE_URL` before the API starts. The process creates a user named `visitor` with the role `viewer` and a random password that is not printed and is not returned by the API. The login page shows **Enter the read-only demonstration**. That session can read the console. Every other change, including an administrator write, returns `403` with code `demo_read_only`. Login, logout, and the demonstration session itself remain available. Leave the mode `false` for an operator workstation. Do not set an administrator password on a process you expose beyond your own machine.

## Core containers

PostgreSQL, the API, and the console are the `core` profile. The API and console bind to `127.0.0.1` only. PostgreSQL publishes no host port.

```powershell
$env:RETAILOPS_POSTGRES_PASSWORD = "<local password>"
docker compose -f infrastructure/compose.yaml --profile core up --build
```

Wait until `api` and `web` are healthy. Then:

- `GET http://127.0.0.1:8000/health/live`
- `GET http://127.0.0.1:8000/health/ready` with `"database": "ok"`
- `http://127.0.0.1:3000/login`

The web image bakes `RETAILOPS_API_ORIGIN=http://api:8000` at build time. Changing the API address requires a web image rebuild.

Stop the stack with `docker compose -f infrastructure/compose.yaml --profile core down`. That command leaves the named volume `retailops_postgres-data` in place. Do not add `-v` unless you intend to delete that data.

Optional profiles are `tracking`, `artifacts`, `orchestration`, `training`, and `monitoring`. Their extra variables are in [infrastructure/README.md](infrastructure/README.md). MinIO is not the MLflow artifact store. The training worker also needs the orchestration profile. Phase 09 built the API, web, and MLflow images and started only the core profile.

## Dataset, training, and the registry

The ingestion command does not download M5.

```powershell
uv run python -m ml.ingestion.cli stage-smoke --data-root data --params params.yaml
uv run python -m ml.forecasting.cli --data-root data --config configs/models/phase03.yaml --output models/phase03 --figures docs/eda/phase03
```

On a new checkout, `configs/models/phase03.yaml` still points at dataset version `b3e3c82959344c99`. If `stage-smoke` creates a different version id, point the config at that id before training.

Tracking uses SQLite at `data/mlflow/tracking.sqlite` unless you pass another URI. Do not run `publish` against an existing tracking database if you need to keep the current champion. On this workspace the alias `champion` for `retailops-demand` is version 3. A fresh tracking database can be published with an approver name you choose:

```powershell
uv run python -m ml.tracking.cli serve
uv run python -m ml.tracking.cli publish --tracking-uri http://127.0.0.1:5001 --approver <name>
```

`publish` logs the four forecast families and can move the champion alias on the tracking URI you pass. It does not approve itself if you stop before the approval step; the Phase 04 command above includes the approver and did move version 3 to `champion` on this machine. Read [the Phase 04 report](docs/milestones/PHASE_04_REPORT.md) before repeating it.

## Prefect

```powershell
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"
uv run python -m pipelines.cli serve --host 127.0.0.1 --port 4200
uv run python -m pipelines.cli ensure-infrastructure
```

Flow names are in [pipelines/README.md](pipelines/README.md). P09 records an approved version and still refuses to move the champion alias. Administrator activation is the API path that can move it, and a failed activation restores the previous alias in the registry gateway under test.

## Checks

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

## Documents

| Document | Purpose |
|---|---|
| [Deployment guide](docs/DEPLOYMENT_GUIDE.md) | Local and Compose operation |
| [Implemented diagrams](docs/diagrams/IMPLEMENTED.md) | Diagrams that match this tree and `infrastructure/compose.yaml` |
| [Limitations](docs/LIMITATIONS.md) | What is not production-ready |
| [Case study](docs/PORTFOLIO_CASE_STUDY.md) | Metrics copied from milestone reports |
| [Portfolio text](docs/PORTFOLIO.md) | Description prepared for venuja.online and not published |
| [Demo script](docs/DEMO_SCRIPT.md) | Five-minute narration |
| [Scorecard](docs/audits/PHASE_10_SCORECARD.md) | Weighted audit |
| [Phase 10 report](docs/milestones/PHASE_10_REPORT.md) | Release evidence |

The source brief remains at `RetailLOps AI.md`.
