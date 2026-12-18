FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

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
