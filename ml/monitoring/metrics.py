"""Prometheus instruments. Labels stay at route and pipeline grain."""

from __future__ import annotations

import time

import psutil
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

MISSING = Counter("retailops_missing_features_total", "Missing features")
CORRECTED = Counter("retailops_negative_corrections_total", "Negative corrections")
ACTIVE = Gauge("retailops_active_requests", "In-flight API requests")
TIMEOUTS = Counter("retailops_timeouts_total", "HTTP timeout responses")
INFERENCE = Histogram("retailops_inference_seconds", "Forecast batch latency")
PREDICTIONS = Counter("retailops_predictions_total", "Generated forecast rows")
DISK = Gauge("retailops_disk_used_ratio", "Disk usage at working directory")
_PROCESS = psutil.Process()
HTTP_REQUESTS = Counter(
    "retailops_http_requests_total",
    "HTTP requests by method, route template, and status class.",
    ("method", "route", "status_class"),
)
HTTP_LATENCY = Histogram(
    "retailops_http_request_duration_seconds",
    "HTTP latency by method and route template.",
    ("method", "route"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
PIPELINE_DURATION = Histogram(
    "retailops_pipeline_duration_seconds",
    "Pipeline duration by flow name.",
    ("pipeline_name",),
)
PIPELINE_FAILURES = Counter(
    "retailops_pipeline_failures_total",
    "Failed pipeline runs by flow name.",
    ("pipeline_name",),
)
MODEL_LOAD_FAILURES = Counter(
    "retailops_model_load_failures_total",
    "Champion load or health-check failures.",
)
FORECAST_FAILURES = Counter(
    "retailops_forecast_job_failures_total",
    "Forecast jobs that finished failed.",
)
PROCESS_CPU = Gauge("retailops_process_cpu_percent", "Process CPU percent.")
PROCESS_MEMORY = Gauge("retailops_process_memory_bytes", "Process resident memory.")


def status_class(code: int) -> str:
    """Collapse a status code to 2xx, 4xx, or 5xx."""
    if code >= 500:
        return "5xx"
    if code >= 400:
        return "4xx"
    return "2xx"


def observe_http(method: str, route: str, code: int, elapsed: float) -> None:
    """Record one request. The route argument is a template, not an item id."""
    if code in (408, 504):
        TIMEOUTS.inc()
    label = status_class(code)
    HTTP_REQUESTS.labels(method=method, route=route, status_class=label).inc()
    HTTP_LATENCY.labels(method=method, route=route).observe(elapsed)


def refresh_process() -> None:
    """Sample this process. No per-request or per-product series are created."""
    process = _PROCESS
    DISK.set(psutil.disk_usage(".").percent / 100)
    PROCESS_CPU.set(process.cpu_percent(interval=None))
    PROCESS_MEMORY.set(float(process.memory_info().rss))


def exposition() -> bytes:
    """Render the registry. Callers refresh process gauges first."""
    refresh_process()
    payload = generate_latest()
    return payload if isinstance(payload, bytes) else str(payload).encode()


def elapsed_since(started: float) -> float:
    return time.perf_counter() - started


CONTENT_TYPE = CONTENT_TYPE_LATEST
