FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates python3.12 python3.12-venv && rm -rf /var/lib/apt/lists/*
RUN python3.12 -m venv /opt/mlflow-venv
ENV PATH="/opt/mlflow-venv/bin:${PATH}"
RUN pip install --no-cache-dir "boto3==1.40.70" "mlflow==3.18.0" "psycopg[binary]==3.3.9" \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin mlflow \
    && mkdir -p /mlflow/artifacts \
    && chown -R mlflow:mlflow /mlflow

# Refresh security fixes in the immutable base before dropping privileges.
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/*
USER 10001
EXPOSE 5000
HEALTHCHECK --interval=15s --timeout=3s --start-period=30s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=2)"]
