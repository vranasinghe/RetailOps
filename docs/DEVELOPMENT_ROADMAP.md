# Development roadmap

**Status:** Phase 01 (planning plus a minimal engineering foundation) is the active authorization.  
**Date:** 2026-11-30

## 1. Dependency graph

```mermaid
flowchart TB
  m00[M00 Planning]
  m01[M01 Foundation]
  m02[M02 Data]
  m03[M03 Models]
  m04[M04 MLflow]
  m05[M05 Prefect]
  m06[M06 API and serving]
  m07[M07 Monitoring and replay]
  m08[M08 Dashboard]
  m09[M09 QA]
  m10[M10 Release docs]

  m00 --> m01
  m01 --> m02
  m02 --> m03
  m03 --> m04
  m04 --> m05
  m01 --> m06
  m04 --> m06
  m05 --> m06
  m06 --> m07
  m06 --> m08
  m07 --> m08
  m08 --> m09
  m07 --> m09
  m09 --> m10
```

Milestone 06 can start its auth schema after Milestone 01, and it cannot finish forecast serving until Milestones 04 and 05 exist. The roadmap does not run those milestones in parallel inside one session. Each session implements one authorized milestone.

## 2. Milestone catalog

| Milestone | Deliverable | Depends on | Done when |
|---|---|---|---|
| 00 Planning | Scope, requirements, architecture, decisions, risks, acceptance tests, this roadmap | Master brief | Acceptance criteria M00 pass |
| 01 Foundation | Monorepo, uv lock, FastAPI health, Next.js shell, Compose core, Alembic on empty and upgraded databases, CI lint and unit smoke | 00 | M01 criteria |
| 02 Data | Ingest, Pandera, parquet, profiles, synthetic fixture, DVC config, data tests | 01 | M02 criteria |
| 03 Models | Features, baselines, LightGBM, XGBoost, backtests, leakage tests | 02 | M03 criteria |
| 04 Tracking | MLflow, registry aliases, gates, run logging | 03 | M04 criteria |
| 05 Orchestration | Nine flows, idempotency, failure recovery | 04 | M05 criteria |
| 06 Serving | Auth, RBAC, REST, inventory, deploy, rollback | 01, 04, 05 | M06 criteria |
| 07 Monitoring | Evidently, Prometheus, Grafana, replay, retrain requests | 06 | M07 criteria |
| 08 Dashboard | Ten pages on live APIs, light theme, states | 06, 07 | M08 criteria |
| 09 QA | Broader tests, Locust, security checks, failure drills | 08 | M09 criteria |
| 10 Release | Reproduction guide, diagrams checked against code, case study, honest limits | 09 | Definition of done |

## 3. Phase 01 scope

The operator authorized Phase 01 as planning plus a minimal foundation. That is narrower than the master brief's Milestone 01.

Included:

1. Keep the Milestone 00 planning set and record the Python 3.12 decision in ADR-0011.
2. Create the monorepo directories without domain implementations.
3. Add `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, and `.env.example`.
4. Add a FastAPI app with `/health/live` and `/health/ready`.
5. Add Ruff, Mypy, Pytest, and `.github/workflows/ci.yml`.
6. Write `docs/milestones/PHASE_01_REPORT.md` from actual command output.

Deferred until a later authorization:

- Next.js application
- Docker Compose, PostgreSQL server, Alembic
- `/metrics`
- Dataset download and model training
- Git commit or push

The folder remains under OneDrive (R-01). It was not moved.

## 4. Resource estimate

These are planning estimates for a local Docker Desktop host. They are not benchmarks.

| Workload | RAM | Time | CPU |
|---|---|---|---|
| Core profile idle | 2–4 GB | Startup under a few minutes | Low |
| Core plus MLflow and Prefect | 6–8 GB | Startup a few minutes | Low |
| Full stack including Grafana | 8–12 GB | Startup several minutes | Low |
| Profile A train | under 2 GB extra | a few minutes | 1 job |
| Profile B train, Optuna off | 4 GB extra | tens of minutes | 1 job |
| Profile D | 16 GB or more | hours | manual |

The development machine reported by the workspace is Windows 10.0.26300. RAM and CPU model were not measured in Milestone 00. Milestone 09 records them with any Locust run.

## 5. Commit policy

- One logical commit per milestone, only after the operator asks.
- No commit of `.env`, data files, model binaries, or notebook checkpoints.
- No push and no cloud resource.

## 6. Documentation timing

| Document in the brief's section 31 | Written with |
|---|---|
| Scope, architecture, MLOps, dataset strategy | Milestone 00 (this set) |
| API, database design, model card, data card | The milestone that creates the behavior |
| Security architecture, threat model, runbooks | Milestone 06 and 09, drafted earlier only as risks |
| Performance report | Milestone 09, from measured runs |
| Portfolio case study and screenshots | Milestone 10, from the running UI |

Diagrams are updated in the milestone that changes the design. A diagram that still says "proposed" after the code exists is a documentation defect.
