# Isolated staging on one Docker host

Use Linux containers, Compose 2.24.4+ with override tags, Python 3.12, uv and a free localhost pair 3000/8000. From a clean checkout run

```sh
uv sync --frozen --all-groups
docker build -t retailops-api:p16 -f infrastructure/docker/api.Dockerfile .
docker build -t retailops-mlflow:p16 -f infrastructure/mlflow/Dockerfile .
docker build -t retailops-web:phase15 --build-arg RETAILOPS_API_ORIGIN=http://api:8000 -f infrastructure/docker/web.Dockerfile apps/web
.venv/bin/python infrastructure/drill.py
```

Windows uses .venv\Scripts\python.exe. The drill creates random staging and restore projects, generates transient credentials, trains on three synthetic rows, checks the web page, migrates PostgreSQL, tests registry access and removes its own disposable volumes. Keep real data out of the checkout. Never run the drill against live volumes. For a persistent local deployment follow the environment guide. The older standalone Compose files do not provide this storage configuration.
