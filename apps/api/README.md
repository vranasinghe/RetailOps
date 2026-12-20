# API

Phase 01 ships the FastAPI process in `app/`.

Implemented routes:

- `GET /health/live`
- `GET /health/ready`

Later phases add the domain modules under `app/modules/`: auth, users, datasets, forecasts, inventory, experiments, models, pipelines, monitoring, deployments, and audit. Those packages are not created until they have real behavior.

Run from the repository root:

```powershell
uv run python -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```
