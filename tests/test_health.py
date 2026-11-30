"""Foundation health-endpoint tests."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

_UNREACHABLE = "postgresql://retailops:not-a-real-secret@127.0.0.1:1/retailops"


def _client(database_url: str | None) -> TestClient:
    return TestClient(create_app(Settings(database_url=database_url)))


def test_liveness_is_ok_without_a_database() -> None:
    response = _client(None).get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "live"}


def test_readiness_is_ok_when_database_is_not_configured() -> None:
    response = _client(None).get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "not_configured"},
    }


def test_readiness_accepts_a_blank_database_url() -> None:
    response = _client("   ").get("/health/ready")
    assert response.status_code == 200
    assert response.json()["checks"]["database"] == "not_configured"


def test_readiness_fails_when_the_database_url_is_not_postgres() -> None:
    response = _client("mysql://localhost/retailops").get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "invalid_url"


def test_readiness_fails_when_postgres_is_unreachable() -> None:
    response = _client(_UNREACHABLE).get("/health/ready")
    body = response.text
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unreachable"},
    }
    assert "not-a-real-secret" not in body
    assert "127.0.0.1" not in body


def test_sqlalchemy_style_url_uses_the_same_unreachable_check() -> None:
    response = _client(
        "postgresql+psycopg://retailops:not-a-real-secret@127.0.0.1:1/retailops"
    ).get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "unreachable"
    assert "not-a-real-secret" not in response.text
