"""Security boundary regression tests use only the in-memory fixture registry."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import FastAPI
from ml.tracking.checksum import ArtifactChecksumError
from ml.tracking.registry import verified_version
from sqlalchemy import select
from tests.test_phase06 import MemoryRegistry, _app, _login

from app.core.http_security import WriteLimit
from app.db.tables import SessionRow


def test_session_expiry_and_transport(tmp_path: Path) -> None:
    client = _app(tmp_path)
    app = cast(FastAPI, client.app)
    app.state.settings.environment = "production"
    client.base_url = "https://testserver"
    credentials = dict(username="ada", password="administrator-pass")
    path = "/api/v1/auth/login"
    assert (
        client.post(path, json=credentials, headers={"origin": "https://other.example"}).status_code
        == 403
    )
    app.state.settings.allowed_origins = ["https://store.example"]
    reply = client.post(path, json=credentials, headers={"origin": "https://store.example"})
    assert reply.status_code == 200
    for flag in ("httponly", "secure", "samesite=lax"):
        assert flag in reply.headers["set-cookie"].lower()
    assert "max-age=" in reply.headers["strict-transport-security"]
    assert client.get("/api/v1/auth/me").status_code == 200
    with app.state.sessions.begin() as db:
        db.scalars(select(SessionRow)).one().expires_at = "2000-01-01T00:00:00+00:00"
    assert client.get("/api/v1/auth/me").status_code == 401


def test_framing_and_private_validation(tmp_path: Path) -> None:
    client = _app(tmp_path)
    cast(FastAPI, client.app).state.settings.max_body_bytes = 1024
    path = "/api/v1/auth/login"
    assert client.post(path, content=b"x" * 1025).status_code == 413
    assert client.post(path, content=iter([b"x" * 600, b"x" * 600])).status_code == 413
    assert (
        client.post(path, content=b"x", headers={"content-type": "text/plain"}).status_code == 415
    )
    response = client.post(
        path, json={"password": "private-value" * 21}, headers={"x-request-id": "a" * 90}
    )
    assert response.status_code == 422 and "private-value" not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert len(response.headers["x-request-id"]) == 32


def test_roles_and_limits(tmp_path: Path) -> None:
    client = _app(tmp_path, MemoryRegistry())
    cast(FastAPI, client.app).state.write_limit = WriteLimit(1)
    token = _login(client, "bea", "analyst-pass-ok")
    assert client.get("/api/v1/users").status_code == 403
    assert (
        client.post(
            "/api/v1/deployments", json={"version": "1"}, headers={"x-csrf-token": token}
        ).status_code
        == 403
    )
    client.cookies.clear()
    client.headers["x-csrf-token"] = _login(client, "ada", "administrator-pass")
    assert (
        client.post("/api/v1/deployments", json={"model_name": "other", "version": "1"}).status_code
        == 422
    )
    assert client.post("/api/v1/deployments", json={"version": "1"}).status_code == 429
    assert client.post("/api/v1/auth/logout").is_success
    assert client.get("/api/v1/auth/me").status_code == 401


def test_deployment_is_single_use_and_redacts_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = MemoryRegistry()
    client = _app(tmp_path, registry)
    client.headers["x-csrf-token"] = _login(client, "ada", "administrator-pass")
    path = "/api/v1/deployments"
    key = client.post(path, json={"version": "4"}).json()["id"]

    def refuse(*args: Any) -> None:
        raise RuntimeError("sensitive-connection-string")

    monkeypatch.setattr(registry, "verify_health", refuse)
    reply = client.post(f"{path}/{key}/activate")
    assert reply.json()["status"] == "failed"
    assert "sensitive-connection-string" not in reply.text
    assert client.post(f"{path}/{key}/activate").status_code == 409
    assert registry.champion == "3"


def test_reject_unbound_model_before_download(monkeypatch: pytest.MonkeyPatch) -> None:
    import mlflow

    monkeypatch.setattr(
        mlflow.artifacts, "download_artifacts", lambda **kw: pytest.fail("unexpected download")
    )
    with pytest.raises(ArtifactChecksumError):
        verified_version(SimpleNamespace(source="file:///untrusted", run_id="a" * 32, tags={}))


def test_ci_trust_boundary() -> None:
    import re

    import yaml

    for path in Path(".github/workflows").glob("*.yml"):
        source = path.read_text(encoding="utf-8")
        parsed = yaml.safe_load(source)
        assert parsed["permissions"] == {"contents": "read"}
        assert "pull_request_target" not in source and "continue-on-error" not in source
        for action in re.findall(r"uses: (\S+)", source):
            assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action)
        if "environment:" in source:
            assert "workflow_dispatch" in source and "refs/heads/main" in source


def test_pipeline_log_projection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pipelines.store import PipelineStore

    from app.api import pipelines

    client = _app(tmp_path)
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        row, _ = store.begin("example", "test", 1, single_flight=False)
    finally:
        store.close()
    monkeypatch.setattr(
        pipelines,
        "read_flow_logs",
        lambda _: [{"message": "token=private-value"}, {"message": "normal line"}],
    )
    _login(client, "vic", "viewer-pass-ok")
    path = f"/pipelines/runs/{row.id}/logs"
    viewer = client.get(path)
    assert viewer.status_code == 200 and "example" in viewer.text
    assert "private-value" not in viewer.text and "normal line" not in viewer.text
    client.cookies.clear()
    _login(client, "mia", "engineer-pass-ok")
    operator = client.get(path)
    assert "private-value" not in operator.text and "normal line" in operator.text


@pytest.mark.parametrize("header", ["origin", "content-type", "x-csrf-token"])
def test_ambiguous_mutation_headers(tmp_path: Path, header: str) -> None:
    client = _app(tmp_path)
    response = client.post(
        "/api/v1/auth/login", headers=[(header, "one"), (header, "two")], json={}
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "ambiguous_headers"


def test_release_gates_remain_blocking() -> None:
    workflows = Path(".github/workflows")
    ci = (workflows / "ci.yml").read_text()
    container = (workflows / "container.yml").read_text()
    stage = (workflows / "staging.yml").read_text()
    assert "--require-ten" in ci and "pip-audit==" in ci and "--ignore-vuln" not in ci
    for source in (container, stage):
        assert "--exit-code 1" in source and "--ignore-unfixed" not in source
        assert "python3 scripts/smoke_staging.py" in source
    assert stage.index("--exit-code 1") < stage.index("scripts/smoke_staging.py")
    assert '--commit "$GITHUB_SHA"' in stage
