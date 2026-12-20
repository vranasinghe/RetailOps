"""Contract checks for published portfolio evidence."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from scripts.portfolio19 import fixture, replay

from app.core.config import Settings
from app.main import create_app


def test_schema_and_errors() -> None:
    offline = TestClient(create_app(Settings(app_database_url="")))
    assert offline.post("/api/v1/auth/login", json={}).status_code == 503
    client = TestClient(create_app(Settings(app_database_url="sqlite:///:memory:")))
    schema = client.get("/openapi.json").json()
    assert schema == json.loads(Path("docs/api/openapi.json").read_text())
    for methods in schema["paths"].values():
        assert all(entry.get("description") for entry in methods.values())
    post = schema["paths"]["/api/v1/forecasts"]["post"]
    assert post["security"] == [{"Session": [], "Csrf": []}]
    response = client.post("/api/v1/auth/login", json={})
    assert response.status_code == 422
    assert (
        response.json()
        == schema["paths"]["/api/v1/auth/login"]["post"]["responses"]["422"]["content"][
            "application/json"
        ]["example"]
    )


def test_fixture_matches_console() -> None:
    assert fixture() == json.loads(Path("apps/web/src/lib/replay.json").read_text())


def test_replay_has_no_future_input() -> None:
    units = list(range(420))
    result = replay(units)
    mutated = replay(units[:-28] + [999] * 28)
    assert result["actual"] != mutated["actual"]
    for field in ("history", "point", "radius"):
        assert result[field] == mutated[field]
    assert result["point"] == units[385:392] * 4


def test_failed_alias_write_stays_pending() -> None:
    from unittest.mock import Mock, patch

    import pytest
    from ml.tracking import registry

    store = Mock()
    row = store.latest_for_version.return_value
    row.decision = "pending_approval"
    row.gate_report = {"passed": True}
    client = Mock()
    from mlflow.exceptions import MlflowException

    client.set_registered_model_alias.side_effect = MlflowException("offline")
    with (
        patch.object(registry, "_client", return_value=client),
        patch.object(registry, "alias_version", side_effect=["2", "1", "1"]),
        pytest.raises(registry.PromotionRefused, match="was not moved"),
    ):
        registry.approve("model", "2", "reviewer", store)
    assert store.update_decision.call_args.args[1] == "approval_recorded_alias_pending"
    client.set_model_version_tag.assert_not_called()


def test_reject_ineligible_candidate_before_alias_writes() -> None:
    from unittest.mock import Mock, patch

    import pytest
    from ml.tracking import registry

    store = Mock()
    row = store.latest_for_version.return_value
    row.decision = "pending_approval"
    row.gate_report = {"passed": False}
    with patch.object(registry, "_client") as client:
        with pytest.raises(registry.PromotionRefused, match="approver"):
            registry.approve("model", "2", " ", store)
        with pytest.raises(registry.PromotionRefused, match="gate report"):
            registry.approve("model", "2", "reviewer", store)
        row.gate_report = {"passed": True}
        with (
            patch.object(registry, "alias_version", return_value="3"),
            pytest.raises(registry.PromotionRefused, match="current challenger"),
        ):
            registry.approve("model", "2", "reviewer", store)
        client.assert_not_called()
    store.update_decision.assert_not_called()
