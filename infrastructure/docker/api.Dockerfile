# Application image. Training and the API use the same build.
# Build from the repository root:
#   docker build -f infrastructure/docker/api.Dockerfile -t retailops-api:local .

FROM python:3.12.13-slim-bookworm AS runtime

COPY --from=ghcr.io/astral-sh/uv:0.10.8 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/retailops

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin retailops

COPY pyproject.toml uv.lock README.md alembic.ini ./
COPY apps/api ./apps/api
COPY ml ./ml
COPY pipelines ./pipelines

RUN uv sync --frozen --no-dev --no-install-project \
    && chown -R retailops:retailops /opt/retailops

USER 10001

ENV PYTHONPATH=/opt/retailops/apps/api:/opt/retailops

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD ["/opt/retailops/.venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"]

CMD ["uv", "run", "uvicorn", "app.main:app", "--app-dir", "apps/api", "--host", "0.0.0.0", "--port", "8000"]
