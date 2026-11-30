# Phase 09 architecture audit

Date: 2026-11-30. This describes the Compose file that was validated and the core profile that was started. Optional profiles were parsed and were not started.

```mermaid
flowchart LR
  browser[Browser on the host]
  web[web 127.0.0.1:3000]
  api[api 127.0.0.1:8000]
  pg[(postgres no host port)]
  browser --> web
  web -->|rewrite at image build| api
  api --> pg
```

| Service | Profile | Started in this phase | Host port |
|---|---|---|---|
| postgres 18.7 | core, tracking, orchestration | Yes. Became healthy. Stopped afterward. | None. `docker compose ps` showed `5432/tcp` only. |
| migrate | core | Yes. Exited 0 after `PYTHONPATH` included `apps/api` and the repository root. The first attempt exited 1 with `ModuleNotFoundError: No module named 'app'`. | None. |
| api | core | Yes. Healthy. `GET /health/live` returned `{"status":"live"}`. `GET /health/ready` returned `database: ok`. | The file publishes `127.0.0.1:8000`. That port was already held by Python 3.14 PID 31524, so the check used a temporary override on `127.0.0.1:8002`. The override file was removed. |
| web | core | Yes. Healthy. `GET /login` on the temporary port `127.0.0.1:3002` returned 200. | The file publishes `127.0.0.1:3000`. |
| mlflow | tracking | Image built. Container not started. | None. |
| minio | artifacts | Not pulled and not started. MLflow in this file still uses the `mlflow-artifacts` volume, not MinIO. | None. |
| prefect | orchestration | Not started. | None. |
| training-worker | training | Not started. It does not launch a training flow on its own. | None. |
| prometheus, grafana | monitoring | Not started. Grafana's command exits when the admin password is empty. | Grafana file binding is `127.0.0.1:13000`. |

Images built locally:

| Tag | User | Size in bytes |
|---|---|---|
| `retailops-api:local` | 10001 | 4614229703 before the final `PYTHONPATH` rebuild. The rebuild reused the same layers. |
| `retailops-web:local` | node | 383020769 |
| `retailops-mlflow:local` | 10001 | 1335532852 |

`docker compose -f infrastructure/compose.yaml` with every profile passed `config` after the optional passwords were allowed to be empty. Docker Engine was 29.8.2.

The volume `retailops_postgres-data` remains after `docker compose down`. It was not deleted. The password used for that volume was a process-local value, not a committed secret.

## Documentation consistency

These names from the brief's documentation list are not separate files in `docs/`: software requirements, data architecture, ML methodology, data card, model card, database design, security architecture, threat model, testing strategy, monitoring guide, retraining guide, backup and recovery, incident response, model rollback, limitations, and the portfolio case study. `docs/SYSTEM_ARCHITECTURE.md`, `docs/MLOPS_ARCHITECTURE.md`, `docs/DATA_DICTIONARY.md`, and `infrastructure/README.md` do exist. The diagrams in the older architecture documents were not redrawn in this phase. The diagram above matches `infrastructure/compose.yaml`.
