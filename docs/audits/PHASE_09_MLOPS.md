# Phase 09 MLOps audit

Application release and model release stay separate. The Compose API image does not call `approve` or move an alias. The training worker command is `prefect worker start`. It was not started.

The final suite included the existing pipeline tests for ingestion through evaluation, invalid data refusing training, a repeated idempotency key, a second retraining start, forecast and deployment failure without moving the champion, and a killed worker. They passed.

MLflow in Compose uses PostgreSQL database `mlflow` and the volume `mlflow-artifacts`. That service was not started. The image `retailops-mlflow:local` was built.

GitHub Actions workflows are in `.github/workflows/ci.yml` and `.github/workflows/container.yml`. This workspace is not a git repository, and the workflows were not executed on GitHub. Local substitutes were `ruff` on the new files, `mypy` on the five new or edited Python files, `pytest`, Vitest, Playwright, `npm run` was not repeated as a host production build because the web image build ran `npm run build`, `pip-audit`, `npm audit`, `scripts/scan_secrets.py`, `docker compose config`, and the three image builds.

No cloud deployment was configured.
