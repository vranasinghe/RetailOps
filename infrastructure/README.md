# Infrastructure

`compose.yaml` is the Phase 09 stack. It does not start a cloud account.

```powershell
$env:RETAILOPS_POSTGRES_PASSWORD = "<local password>"
docker compose -f infrastructure/compose.yaml --profile core up --build
```

Optional profiles, combined when a service needs another profile:

| Profile | Services |
|---|---|
| `core` | PostgreSQL, Alembic migrate, API, Next.js console |
| `tracking` | MLflow with a file artifact volume and the PostgreSQL `mlflow` database |
| `artifacts` | MinIO and a one-shot bucket `retailops-artifacts`. MinIO exits unless its root user and password are set. MLflow still stores artifacts on `mlflow-artifacts`, not in MinIO. |
| `orchestration` | Prefect server on the PostgreSQL `prefect` database |
| `training` | Process worker. Also pass `--profile orchestration`. The worker does not launch a training flow by itself. |
| `monitoring` | Prometheus and Grafana. Grafana exits unless `RETAILOPS_GRAFANA_ADMIN_PASSWORD` is set. |

The API image holds code only. Compose mounts `../data` into the container read-write and `../configs` read-only at `/opt/retailops`. The container therefore reads the same catalog, datasets, pipeline runs, and monitoring reports as the host. On Linux the container runs as user 10001, so `data/` must be writable by that user. `RETAILOPS_PIPELINE_RUNNER=local` lets the API start the allowed flows inside the container. The default `record` only stores requests.

PostgreSQL, MinIO, MLflow, Prefect, and Prometheus have no host port. The API is `127.0.0.1:8000`, the console is `127.0.0.1:3000`, and Grafana is `127.0.0.1:13000`.

`compose.tracking.yaml` and `compose.prefect.yaml` are the earlier prepared files. Phase 09 does not replace their history.

Windows, PowerShell, WSL2, and Linux use the same Compose file. Docker Desktop or another engine that implements Compose profiles is required. This repository was checked with Docker Engine 29.8.2.
