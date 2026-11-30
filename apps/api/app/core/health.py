"""Liveness and readiness checks.

Phase 01 does not run PostgreSQL. Readiness is healthy when no database URL
is configured. A configured URL must accept a short connection or readiness fails.
"""

from dataclasses import dataclass
from urllib.parse import urlparse

import psycopg

from app.core.config import Settings

_POSTGRES_SCHEMES = frozenset({"postgresql", "postgres"})


@dataclass(frozen=True)
class CheckResult:
    """Outcome of the readiness probe."""

    ready: bool
    checks: dict[str, str]


def liveness_payload() -> dict[str, str]:
    """Report that the process can answer HTTP."""
    return {"status": "live"}


def normalize_database_url(url: str) -> str:
    """Accept either a psycopg URL or the SQLAlchemy driver form."""
    prefix = "postgresql+psycopg://"
    if url.startswith(prefix):
        return "postgresql://" + url.removeprefix(prefix)
    return url


def readiness(settings: Settings) -> CheckResult:
    """Check dependencies that this phase actually requires."""
    raw_url = (settings.database_url or "").strip()
    if raw_url == "":
        return CheckResult(ready=True, checks={"database": "not_configured"})

    normalized = normalize_database_url(raw_url)
    parsed = urlparse(normalized)
    if parsed.scheme not in _POSTGRES_SCHEMES or parsed.hostname is None:
        return CheckResult(ready=False, checks={"database": "invalid_url"})

    try:
        with psycopg.connect(normalized, connect_timeout=2) as connection:
            row = connection.execute("SELECT 1").fetchone()
    except psycopg.Error:
        return CheckResult(ready=False, checks={"database": "unreachable"})

    if row is None or row[0] != 1:
        return CheckResult(ready=False, checks={"database": "unexpected_response"})
    return CheckResult(ready=True, checks={"database": "ok"})
