"""Synthetic durable-queue, pagination and cache regression checks."""

from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from ml.forecasting.phase12.fixture import synthetic
from sqlalchemy import func, select
from tests.test_phase06 import MemoryRegistry, _app, _login

from app.db.tables import ForecastJobRow, ForecastRow, ForecastTask
from app.services import forecast_jobs
from app.services.forecast_jobs import ForecastRunner


@pytest.fixture
def setup(tmp_path: Path) -> tuple[Any, Any, dict[str, Any]]:
    report = synthetic(tmp_path / "data", 42)
    client = _app(tmp_path, MemoryRegistry())
    app = cast(FastAPI, client.app)
    app.state.settings.forecast_worker = "external"
    client.headers["x-csrf-token"] = _login(client, "ada", "administrator-pass")
    return (
        client,
        app.state,
        dict(dataset_version=report.dataset_version, origin="2023-01-27", horizons=[28, 7, 14]),
    )


URL = "/api/v1/forecasts"


def test_resume_and_pages(setup: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    client, state, body = setup
    monkeypatch.setattr(forecast_jobs, "CHUNK", 5)
    key = client.post(URL, json=body).json()["id"]
    assert client.post(URL, json={**body, "horizons": [7, 14, 28]}).json()["id"] == key
    path = f"{URL}/{key}"
    assert client.get(path).json()["status"] == "queued"
    new = ForecastRunner(state.sessions, state.settings, state.registry, state.champion_cache)
    assert new.once() and not new.once()
    first = client.get(path + "?limit=48").json()
    second = client.get(path + "?limit=48&offset=48").json()
    assert first["progress"] == dict(total=24, done=24, attempts=1, failure=None)
    assert first["has_more"] and not second["has_more"]
    rows = first["rows"] + second["rows"]
    assert len({(r["item_id"], r["store_id"], r["horizon"]) for r in rows}) == 72
    assert len(client.get(path + "/export").text.splitlines()) == 73
    assert client.post(path + "/cancel").status_code == 409
    assert (
        client.get(
            "/api/v1/products", params=dict(dataset_version=body["dataset_version"], limit=2)
        ).json()["total"]
        == 24
    )
    assert client.get("/api/v1/forecast-summary").json() == {"completed": 1}


def test_partial_failure_retry(setup: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    client, state, body = setup
    key = client.post(URL, json=body).json()["id"]
    runner = state.forecast_runner
    from ml.serving.forecast import generate_forecast as original

    calls = 0

    def flaky(*args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("private trace")
        return original(*args, **kwargs)

    monkeypatch.setattr(forecast_jobs, "generate_forecast", flaky)
    monkeypatch.setattr(forecast_jobs, "CHUNK", 12)
    assert runner.once()
    path = f"{URL}/{key}"
    failed = client.get(path).json()
    assert failed["status"] == "queued" and failed["rows"] == []
    assert failed["progress"]["done"] == 12 and "private" not in failed["error"]
    assert client.get(path + "/export").status_code == 409
    with state.sessions.begin() as db:
        db.get_one(ForecastTask, key).ready = 0
    assert runner.once()
    assert client.get(path).json()["status"] == "completed"
    with state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(ForecastRow)) == 72


def test_cancel_and_expired_claim(setup: Any) -> None:
    client, state, body = setup
    key = client.post(URL, json=body).json()["id"]
    assert client.post(f"{URL}/{key}/cancel").json()["status"] == "cancelled"
    assert not state.forecast_runner.once()
    another = client.post(URL, json=body).json()["id"]
    assert another != key
    with state.sessions.begin() as db:
        db.get_one(ForecastTask, another).attempts = 3
        db.get_one(ForecastJobRow, another).status = "running"
    assert state.forecast_runner.once()
    assert client.get(f"{URL}/{another}").json()["status"] == "failed"


def test_scope_and_versioned_cache(setup: Any) -> None:
    client, state, body = setup
    body.update(stores=["CA_1", "TX_1"], categories=["FOODS"], products=["FOODS_1_001"])
    key = client.post(URL, json=body).json()["id"]
    assert state.forecast_runner.once()
    rows = client.get(f"{URL}/{key}").json()["rows"]
    assert len(rows) == 6 and {r["store_id"] for r in rows} == {"CA_1", "TX_1"}
    url = "/api/v1/forecast-series"
    assert client.post(url, json=body).status_code == 422
    body.update(stores=["CA_1"])
    assert not client.post(url, json=body).json()["cached"]
    assert client.post(url, json=body).json()["cached"]
    assert not client.post(url + "?refresh=true", json=body).json()["cached"]
    state.registry.champion = "4"
    assert not client.post(url, json=body).json()["cached"]
    body.update(horizons=[1])
    assert not client.post(url, json=body).json()["cached"]
    assert client.post(URL, json={**body, "horizons": [35]}).status_code == 422
    assert client.post(URL, json={**body, "origin": "2023-02-30"}).status_code == 422


def test_upgrade(tmp_path: Path) -> None:
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    from alembic import command

    cfg = Config("alembic.ini")
    url = "sqlite:///" + (tmp_path / "changes.sqlite").as_posix()
    cfg.set_main_option("sqlalchemy.url", url)
    engine = create_engine(url)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0004")
    assert not inspect(engine).has_table("forecast_tasks")
    command.upgrade(cfg, "head")
    assert inspect(engine).has_table("forecast_tasks")
    assert any(
        i["name"] == "ix_forecast_page" for i in inspect(engine).get_indexes("forecast_rows")
    )
    engine.dispose()


def test_grouped_kernel_preserves_series_boundaries() -> None:
    import pandas as pd
    from ml.forecasting.features import history_features

    frame = pd.DataFrame(
        [
            {
                "item_id": f"i{i % 4}",
                "store_id": f"s{i // 4}",
                "date": day,
                "unit_sales": (i + day) % 7,
            }
            for i in range(15)
            for day in range(40 - i)
        ]
    ).sample(frac=1, random_state=42)
    reference = pd.concat(
        [
            history_features(group)
            for _, group in frame.groupby(["item_id", "store_id"], sort=False)
        ],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(history_features(frame), reference, check_exact=True)


def test_cancel_during_prediction_fences_writes(
    setup: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ml.serving.forecast import generate_forecast

    client, state, body = setup
    key = client.post(URL, json=body).json()["id"]
    path = f"{URL}/{key}"

    def interrupted(*args: Any, **kwargs: Any) -> Any:
        assert client.post(path + "/cancel").status_code == 200
        return generate_forecast(*args, **kwargs)

    monkeypatch.setattr(forecast_jobs, "generate_forecast", interrupted)
    assert state.forecast_runner.once()
    assert client.get(path).json()["status"] == "cancelled"
    with state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(ForecastRow)) == 0


def test_duplicate_race_and_claim(setup: Any) -> None:
    from concurrent.futures import ThreadPoolExecutor

    client, state, body = setup
    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(lambda _: client.post(URL, json=body).json()["id"], range(4)))
        assert len(set(ids)) == 1
        claims = list(pool.map(lambda _: state.forecast_runner.once(), range(4)))
        assert sum(claims) == 1
    assert client.get(f"{URL}/{ids[0]}").json()["status"] == "completed"


def test_access_and_empty_scope(setup: Any) -> None:
    client, state, body = setup
    key = client.post(URL, json={**body, "stores": ["missing"]}).json()["id"]
    assert state.forecast_runner.once()
    assert client.get(f"{URL}/{key}").json()["status"] == "failed"
    del client.headers["x-csrf-token"]
    assert client.post(URL, json=body).status_code == 403
    client.cookies.clear()
    client.headers["x-csrf-token"] = _login(client, "vic", "viewer-pass-ok")
    assert client.post("/api/v1/forecast-series", json=body).status_code == 403
    assert client.post(f"{URL}/{key}/cancel").status_code == 403


def test_refresh_reuses_inputs_but_rescores(setup: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    client, state, body = setup
    body.update(stores=["CA_1"], products=["FOODS_1_001"])
    url = "/api/v1/forecast-series"
    first = client.post(url, json=body).json()
    runner = state.forecast_runner
    key, features = next(iter(runner.features.items()))
    original = features.copy(deep=True)
    calls = []

    class Model:
        def predict(self, rows: Any) -> Any:
            calls.append(len(rows))
            rows["horizon"] = 99
            return {"prediction": [42.0] * len(rows)}

    monkeypatch.setattr(runner, "model", lambda version: Model())
    assert client.post(url, json=body).json()["rows"] == first["rows"]
    assert not calls
    result = client.post(url + "?refresh=true", json=body).json()
    assert calls == [3] and not result["cached"]
    assert runner.features[key] is features and features.equals(original)
    assert {row["prediction"] for row in result["rows"]} == {42.0}
    assert {row["horizon"] for row in result["rows"]} == {7, 14, 28}
    body["horizons"] = [1]
    assert client.post(url, json=body).status_code == 200
    assert len(runner.features) == 2


def test_ten_client_gate_rejects_changed_limits_and_latency() -> None:
    import json

    from scripts.check_phase14 import require_ten

    source = Path("docs/reports/MULTI_ACCOUNT_CONFIRMATION.json")
    report = json.loads(source.read_text(encoding="utf8"))
    require_ten(report)
    for key, wrong in (("accounts", 1), ("writes_per_minute", 2000), ("series", 24)):
        with pytest.raises(ValueError):
            require_ten({**report, key: wrong})
    row = next(r for r in report["measurements"] if r["route"] == "uncached")
    row.update(p95=1000, p99=2000)
    with pytest.raises(ValueError):
        require_ten(report)
