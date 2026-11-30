"""Read-only demonstration mode."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.services.identity import create_user


def _application(tmp_path: Path, *, demo_mode: bool) -> FastAPI:
    url = "sqlite:///" + (tmp_path / "app.sqlite").as_posix()
    application = create_app(
        Settings(
            app_database_url=url,
            data_root=str(tmp_path / "data"),
            demo_mode=demo_mode,
            login_limit=2,
        )
    )
    Base.metadata.create_all(application.state.engine)
    if not demo_mode:
        database: Session = application.state.sessions()
        try:
            create_user(database, "ada", "administrator-pass", "administrator")
        finally:
            database.close()
    return application


def test_demo_session_is_absent_when_the_mode_is_off(tmp_path: Path) -> None:
    with TestClient(_application(tmp_path, demo_mode=False)) as client:
        status = client.get("/api/v1/auth/demo")
        assert status.status_code == 200
        assert status.json() == {"demo_mode": False}
        denied = client.post("/api/v1/auth/demo")
        assert denied.status_code == 404
        assert denied.json()["detail"]["code"] == "not_found"


def test_demo_session_is_a_viewer_and_mutations_are_rejected(tmp_path: Path) -> None:
    with TestClient(_application(tmp_path, demo_mode=True)) as client:
        status = client.get("/api/v1/auth/demo")
        assert status.json() == {"demo_mode": True}
        opened = client.post("/api/v1/auth/demo")
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["username"] == "visitor"
        assert body["role"] == "viewer"
        assert "password" not in body
        me = client.get("/api/v1/auth/me")
        assert me.status_code == 200
        assert me.json()["role"] == "viewer"
        forecast = client.post(
            "/api/v1/forecasts",
            json={"dataset_version": "none", "origin": "2011-04-23", "horizons": [7]},
            headers={"x-csrf-token": body["csrf_token"]},
        )
        assert forecast.status_code == 403
        assert forecast.json()["detail"]["code"] == "demo_read_only"
        assert "password" not in forecast.text


def test_demo_mode_rejects_an_administrator_write(tmp_path: Path) -> None:
    application = _application(tmp_path, demo_mode=True)
    with TestClient(application) as client:
        database: Session = application.state.sessions()
        try:
            create_user(database, "ada", "administrator-pass", "administrator")
        finally:
            database.close()
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "ada", "password": "administrator-pass"},
        )
        assert login.status_code == 200, login.text
        created = client.post(
            "/api/v1/users",
            json={"username": "extra", "password": "extra-pass-ok", "role": "viewer"},
            headers={"x-csrf-token": login.json()["csrf_token"]},
        )
        assert created.status_code == 403
        assert created.json()["detail"]["code"] == "demo_read_only"
        listed = client.get("/api/v1/users")
        assert listed.status_code == 200


def test_demo_sessions_are_rate_limited(tmp_path: Path) -> None:
    with TestClient(_application(tmp_path, demo_mode=True)) as client:
        assert client.post("/api/v1/auth/demo").status_code == 200
        assert client.post("/api/v1/auth/demo").status_code == 200
        limited = client.post("/api/v1/auth/demo")
        assert limited.status_code == 429
        assert limited.json()["detail"]["code"] == "rate_limited"
