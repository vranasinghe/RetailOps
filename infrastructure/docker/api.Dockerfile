# Application image. Training and the API use the same build.
# Build from the repository root:
#   docker build -f infrastructure/docker/api.Dockerfile -t retailops-api:local .

FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd AS dependencies

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/retailops

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 python3.12 python3.12-venv && rm -rf /var/lib/apt/lists/*

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin retailops

COPY pyproject.toml uv.lock README.md alembic.ini ./
RUN --mount=type=bind,from=ghcr.io/astral-sh/uv:0.10.8@sha256:88234bc9e09c2b2f6d176a3daf411419eb0370d450a08129257410de9cfafd2a,source=/uv,target=/bin/uv uv sync --python /usr/bin/python3.12 --no-python-downloads --frozen --no-dev --no-install-project
FROM dependencies AS packaged
RUN find .venv -type d -name __pycache__ -prune -exec rm -rf {} +

FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd AS runtime
WORKDIR /opt/retailops
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 python3.12 python3.12-venv && rm -rf /var/lib/apt/lists/* && useradd --uid 10001 --create-home --shell /usr/sbin/nologin retailops
COPY --from=packaged /opt/retailops/.venv ./.venv
COPY alembic.ini ./
ENV PATH="/opt/retailops/.venv/bin:${PATH}"
COPY apps/api ./apps/api
COPY ml ./ml
COPY pipelines ./pipelines
RUN mkdir -p data && chown retailops:retailops data

# Refresh security fixes in the immutable base before dropping privileges.
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/*
USER 10001

ENV PYTHONPATH=/opt/retailops/apps/api:/opt/retailops

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD ["/opt/retailops/.venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"]

CMD ["uvicorn", "app.main:app", "--app-dir", "apps/api", "--host", "0.0.0.0", "--port", "8000"]
