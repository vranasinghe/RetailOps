# Technology decisions

**Status:** Phase 01 has locked the foundation API only. ML and infrastructure pins below are still planned, not installed.  
**Survey date:** 2026-11-30  
**Rule:** A pin that fails a later wheel or image check is changed in an ADR, not quietly.

## 1. Runtime

| Layer | Pin | Evidence | Notes |
|---|---|---|---|
| Python | 3.12 (`>=3.12,<3.13`) | ADR-0011. Phase 01 authorization. NumPy and XGBoost still require `>=3.12` when they are added. | Local interpreter used by uv is CPython 3.12.13. The shell default is 3.14.3 and is not the project runtime. |
| Environment tool | uv, lockfile `uv.lock` | Laptop uv is 0.10.8. PyPI survey listed 0.13.10. CI uses `astral-sh/setup-uv@v10.4.0`. | Foundation dependencies are locked. ML packages are not in the lockfile. |
| Node.js | 24.22.3 | nodejs.org release index, 11 November 2026, LTS "Krypton" | Node.js 26.13.1 is newer LTS and is deferred. ADR-0009. |
| PostgreSQL | 18.7, image `postgres:18.7` | Official Docker library tags; PostgreSQL 19.0 released 19 November 2026 | ADR-0003. Volume path is the PostgreSQL 18 layout. |

## 2. Application stack

Versions below are the PyPI or project-page versions observed on the survey date. They are the intended pins, not installed versions.

| Package | Version | Requires Python | Role |
|---|---|---|---|
| FastAPI | 0.150.0 | `>=3.11` | HTTP API. Prefect 3.9.5 requires `fastapi>=0.139,<0.151`, so the Phase 01 pin of 0.165.0 was narrowed in Phase 05. |
| Pydantic | 2.14.4 | `>=3.10` | Request and response models. |
| SQLAlchemy | 2.1.9 | `>=3.11` | ORM. Default PostgreSQL driver is psycopg 3. |
| Alembic | 1.20.1 | `>=3.10` | Migrations. Requires SQLAlchemy `>=2.0`. |
| psycopg | 3.3.9 | `>=3.10` | PostgreSQL driver. |
| pandas | 3.1.1 | `>=3.11` | Tabular transforms. |
| NumPy | 2.5.5 | `>=3.12` | Arrays. Sets the Python floor together with XGBoost. |
| PyArrow | 26.0.1 | `>=3.11` | Parquet. |
| Pandera | 0.36.0 | `>=3.10` | Dataframe validation. |
| DVC | 3.67.1 | `>=3.9` | Optional data tracking. |

## 3. Machine learning and MLOps

| Package | Version | Requires Python | Role |
|---|---|---|---|
| scikit-learn | 1.9.1 | `>=3.11` | Metrics and LightGBM sklearn extra. |
| LightGBM | 4.7.0 | `>=3.10` on the published package | Candidate model. Released 18 July 2026. |
| XGBoost | 3.4.1 | `>=3.12` | Candidate model. |
| Optuna | 5.1.0 | `>=3.10` | Optional tuning on backtests. |
| joblib | 1.6.0 | `>=3.10` | Local serialization helper where MLflow is not the store. |
| MLflow | 3.18.0 | `>=3.10` | Tracking and registry aliases. |
| Prefect | 3.9.5 | `>=3.11,<3.16` | Workflows. Pin server and client together. |
| Evidently | 0.7.23 | `>=3.10` | Drift and data reports. Released 11 September 2026. |
| Locust | 2.47.0 | `>=3.11` | API load tests in Milestone 09. |

Lint and types, used from Milestone 01:

| Tool | Version | Source |
|---|---|---|
| Ruff | 0.17.6 | PyPI |
| mypy | 2.4.1 | PyPI |

## 4. Frontend

| Package | Pin rule | Evidence |
|---|---|---|
| Next.js | 16.4.6 | GitHub release, 9 November 2026. Node `>=20.9`, TypeScript `>=5.1`. |
| React | 19.3 line shipped with Next.js 16.4 | nextjs.org blog for 16.4. Exact patch recorded at scaffold time. |
| Tailwind CSS | Version written by `create-next-app` for 16.4.6, observed as 4.3.3 in that release | Next.js 16.4.6 notes. npm `latest` may be 4.3.5. The lockfile wins. |
| shadcn/ui, Recharts, TanStack Query, React Hook Form, Zod | Added with the first feature that needs them | Not preinstalled in Milestone 00. |
| Vitest, React Testing Library, Playwright | Pinned from npm when the test harness is added | Versions are not guessed here. |

## 5. Infrastructure images

| Component | Intended pin | Survey evidence | Confirmation |
|---|---|---|---|
| PostgreSQL | `postgres:18.7` | Docker Official Images | Milestone 01 |
| Prometheus | 3.16.0 | prometheus.io download page, 4 November 2026 | Confirm Docker tag in Milestone 07 |
| Grafana | OSS 13.3.2 | grafana.com download page, 24 November 2026 | Confirm OSS image name in Milestone 07 |
| MLflow | Python image plus `mlflow==3.18.0` | PyPI | Milestone 04 |
| Prefect | Python image plus `prefect==3.9.5` | PyPI and Prefect 3.9 notes | Milestone 05 |
| MinIO | Not used | Community repo archived; Docker Hub image removed | ADR-0005 |

## 6. Compatibility matrix

| Pair | Result |
|---|---|
| Python 3.12 and the API pins | Locked and tested. CPython 3.12.13, FastAPI 0.150.0, Pydantic 2.14.4, psycopg 3.3.9. |
| Python 3.13 and the ML pins | Not the foundation runtime. Revisit with a wheel check before any upgrade. |
| Python 3.15 and LightGBM 4.7.0 | Unverified. Not the pin. |
| FastAPI 0.150 and Pydantic 2.14 | Compatible by FastAPI's `pydantic>=2.9` requirement. The 0.150 pin is the Prefect 3.9.5 ceiling. |
| SQLAlchemy 2.1.9 and Alembic 1.20.1 | Compatible. Alembic requires SQLAlchemy 2. |
| Prefect 3.9.5 and Python 3.13 | Inside `>=3.11,<3.16`. |
| MLflow registry stages and this design | Stages are deprecated. Aliases are the design. |
| Evidently drift tests and nulls | Drift tests drop nulls. Separate null checks are required. |
| PostgreSQL 18 volume and a PostgreSQL 17 compose file | Incompatible paths. Use the 18 layout. |
| Pandas 3 and tutorials that call `DataFrame.append` | `DataFrame.append` was removed in pandas 2.0. Use `concat`. |
| Next.js 16 middleware file | The upgrade guide moves deprecated `middleware` to `proxy`. New code uses the 16 convention. |

## 7. Security-related library choices

| Concern | Choice | When |
|---|---|---|
| Password hashing | Argon2id through a maintained binding | Milestone 06, pin recorded then |
| Session store | Server-side row in PostgreSQL, random session id | Milestone 06 |
| CSRF | Synchronizer token for cookie mutations | Milestone 06 |
| Model loading | MLflow artifact from the configured store, checksum checked | Milestone 04 and 06 |
| Upload path | Root jail and extension allowlist | Milestone 02 |

No token, password, or connection string is in this document.

## 8. Alternatives rejected at this stage

Recorded in the ADRs: microservices per module, Python 3.15 as the default, PostgreSQL 19 before a smoke test, MLflow stages, archived MinIO, recursive forecasting as the MVP strategy, vendoring M5, Prefect Cloud as a requirement, and Node.js 26 before a Next.js build.

## 9. Install policy

Phase 01 installed the foundation environment with uv into `.venv` and wrote `uv.lock`. Observed direct packages:

| Package | Locked version |
|---|---|
| fastapi | 0.150.0 |
| pydantic | 2.14.4 |
| pydantic-settings | 2.16.3 |
| uvicorn | 0.55.0 |
| psycopg | 3.3.9 |
| pytest | 9.2.0 |
| ruff | 0.17.6 |
| mypy | 2.4.1 |
| httpx2 | 2.16.2 |
| pandas | 3.1.1 |
| pandera | 0.36.0 |
| pyarrow | 26.0.1 |
| numpy | 2.5.5 |
| dvc | 3.67.1 |
| matplotlib | 3.11.2 |

Starlette pulled in by FastAPI 0.150.0 deprecates `httpx` for `TestClient` and asks for `httpx2`. The dev group uses `httpx2` 2.16.2.

Phase 05 added Prefect 3.9.5 and narrowed FastAPI. Phase 06 added direct pins for Alembic 1.20.1, SQLAlchemy 2.1.9, and argon2-cffi 25.1.0. Those versions are in `uv.lock`.

LightGBM 4.7.0, XGBoost 3.4.1, scikit-learn 1.9.1, and MLflow 3.18.0 are in the lockfile. Prefect stays out until its phase. Installing MLflow moved `python-dateutil` from 4.0.0 to 2.9.0.post0.
