"""Closed-loop HTTP load matrix against a disposable loopback Uvicorn server."""

import argparse
import asyncio
import itertools
import json
import math
import secrets
import socket
import tempfile
import threading
import time
from collections import Counter
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
import psutil
import uvicorn
from ml.forecasting.features import numeric_feature_columns
from scripts.profile_phase14 import profile
from sqlalchemy import event, func, select

from app.core.config import Settings
from app.db.base import Base
from app.db.tables import ForecastJobRow, ForecastRow
from app.main import create_app
from app.services.identity import create_user
from app.services.replenishment.engine import plan
from app.services.replenishment.inputs import Plan


class Fixture:
    def __init__(self, model: Any) -> None:
        self.model = model

    def champion_version(self, name: str) -> str:
        return "fixture-lgbm-42"

    def load_champion(self, name: str) -> "Fixture":
        return self

    def predict(self, frame: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({"prediction": self.model.predict(frame[numeric_feature_columns()])})


async def matrix(
    root: Path, rounds: int, groups: int = 1, *, capacity: bool = False, accounts: int = 1
) -> dict[str, Any]:
    result, report, frame, model = profile(root, groups)
    result["series"] = 24 * groups
    password = secrets.token_hex(18)
    settings = Settings(
        app_database_url="sqlite:///" + (root / "load.sqlite").as_posix(),
        data_root=str(root),
        forecast_worker="external",
        admin_username="bench",
        admin_password=password,
        demo_mode=False,
        forecast_warmup=True,
        monitoring_db="",
        pipeline_db=str(root / "runs.sqlite"),
        pipeline_runner="record",
    )
    # The local driver shares one account across all clients and route sweeps.
    if capacity:
        settings.writes_per_minute = 2000
    if accounts not in (1, 10) or (capacity and accounts != 1):
        raise ValueError("capacity mode requires one account")
    result["accounts"] = accounts
    result["writes_per_minute"] = settings.writes_per_minute
    result["workload"] = "single-account-capacity" if capacity else "configured-rate-limit"
    app = create_app(settings, registry=Fixture(model))
    engine = app.state.engine
    Base.metadata.create_all(engine)
    peak = [0]

    @event.listens_for(engine, "checkout")
    def checkout(*args: Any) -> None:
        peak[0] = max(peak[0], engine.pool.checkedout())

    body = dict(
        dataset_version=report.dataset_version,
        origin=str(pd.Timestamp(frame.date.max()).date()),
        horizons=[7, 14, 28],
    )
    one = dict(**body, stores=["CA_1"], products=["FOODS_1_001"])
    inventory = dict(
        item_id="FOODS_1_001",
        store_id="CA_1",
        source="simulated",
        model_version="scenario",
        as_of=body["origin"],
        on_hand=4,
        supplier=dict(supplier_id="test", lead_days=2, maximum=100, available=True),
        review_days=5,
        budget=10000,
        capacity=200,
        forecast_sd=1,
        costs=dict(unit=10),
        daily_forecast=[3] * 7,
    )
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    url = "http://127.0.0.1:" + str(sock.getsockname()[1])
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        for _ in range(200):
            if server.started:
                break
            await asyncio.sleep(0.05)
        async with AsyncExitStack() as stack:
            clients = [
                await stack.enter_async_context(
                    httpx.AsyncClient(base_url=url, trust_env=False, timeout=30)
                )
                for _ in range(accounts)
            ]
            client = clients[0]
            for number, peer in enumerate(clients[1:], start=1):
                username = f"bench{number}"
                with app.state.sessions() as db:
                    create_user(db, username, password, "administrator")
                reply = await peer.post(
                    "/api/v1/auth/login", json=dict(username=username, password=password)
                )
                peer.headers["x-csrf-token"] = reply.raise_for_status().json()["csrf_token"]
            token = (
                (
                    await client.post(
                        "/api/v1/auth/login", json=dict(username="bench", password=password)
                    )
                )
                .raise_for_status()
                .json()["csrf_token"]
            )
            client.headers["x-csrf-token"] = token
            api = "/api/v1/"
            runner = app.state.forecast_runner
            process = psutil.Process()
            batch = []
            for filters in (
                {},
                {"stores": ["CA_1", "TX_1"]},
                {"categories": ["FOODS"]},
                {"products": ["FOODS_1_001"]},
                {"stores": ["TX_1"]},
            ):
                key = (
                    (await client.post(api + "forecasts", json={**body, **filters}))
                    .raise_for_status()
                    .json()["id"]
                )
                start = time.perf_counter()
                if not runner.once():
                    raise RuntimeError("missing work")
                duration = time.perf_counter() - start
                with app.state.sessions() as db:
                    job = db.get_one(ForecastJobRow, key)
                    if job.status != "completed":
                        raise RuntimeError(job.error)
                    count = db.scalar(
                        select(func.count())
                        .select_from(ForecastRow)
                        .where(ForecastRow.job_id == key)
                    )
                batch.append(
                    dict(
                        filters=filters, rows=count, seconds=duration, rss=process.memory_info().rss
                    )
                )
            result["batch"] = batch
            sample = Plan.model_validate(inventory)
            start = time.perf_counter()
            for _ in range(100):
                if plan(sample)["status"] != "recommended":
                    raise RuntimeError("inventory failed")
            result["inventory_100_s"] = time.perf_counter() - start
            (await client.post(api + "forecast-series", json=one)).raise_for_status()
            endpoints = [
                ("health", "/health/live", None),
                ("products", api + "products?dataset_version=" + report.dataset_version, None),
                ("cached", api + "forecast-series", one),
                ("uncached", api + "forecast-series?refresh=true", one),
                ("submit", api + "forecasts", body),
                ("inventory", api + "replenishment/preview", inventory),
                ("dashboard", api + "forecast-summary", None),
            ]
            measurements = []
            horizons = itertools.combinations(range(1, 29), 3)

            async def measure(users: int, label: str, path: str, payload: Any) -> None:
                peak[0] = 0
                sizes: list[int] = []
                statuses: Counter[str] = Counter()
                latencies: list[float] = []
                rss = [process.memory_info().rss]

                async def watch() -> None:
                    while True:
                        rss.append(process.memory_info().rss)
                        await asyncio.sleep(0.01)

                async def user(peer: httpx.AsyncClient) -> None:
                    for _ in range(rounds):
                        data = (
                            {**body, "horizons": next(horizons)} if label == "submit" else payload
                        )
                        start = time.perf_counter()
                        try:
                            response = await peer.request(
                                "POST" if data else "GET", path, json=data
                            )
                            sizes.append(len(response.request.content))
                            status = str(response.status_code)
                            if response.is_success:
                                parsed = response.json()
                                if label in {"cached", "uncached"} and (
                                    parsed["cached"] != (label == "cached")
                                    or len(parsed["rows"]) != 3
                                ):
                                    status = "invalid"
                                if label == "inventory" and parsed["status"] != "recommended":
                                    status = "invalid"
                                if label == "products" and parsed["total"] != 24 * groups:
                                    status = "invalid"
                            statuses[status] += 1
                        except httpx.HTTPError as exc:
                            statuses[type(exc).__name__] += 1
                        latencies.append((time.perf_counter() - start) * 1000)

                monitor = asyncio.create_task(watch())
                cpu = sum(process.cpu_times()[:2])
                start = time.perf_counter()
                await asyncio.gather(*(user(clients[i % accounts]) for i in range(users)))
                elapsed = time.perf_counter() - start
                monitor.cancel()
                latencies.sort()
                n = len(latencies)
                errors = n - statuses["200"] - statuses["202"]
                row = dict(
                    users=users,
                    route=label,
                    requests=n,
                    seconds=elapsed,
                    rps=n / elapsed,
                    errors=errors,
                    error_pct=100 * errors / n,
                    status=dict(statuses),
                    cpu_pct=100 * (sum(process.cpu_times()[:2]) - cpu) / elapsed,
                    peak_rss=max(*rss, process.memory_info().rss),
                    connections=peak[0],
                    body_bytes_max=max(sizes, default=0),
                    **{f"p{q}": latencies[math.ceil(n * q / 100) - 1] for q in (50, 95, 99)},
                )
                measurements.append(row)
                print(users, label, round(row["p95"]), errors, flush=True)

            for users in [10] if rounds == 20 else [1, 10, 25, 50, 100]:
                for label, path, payload in endpoints:
                    await measure(users, label, path, payload)
            result.update(rounds=rounds, measurements=measurements)
            return result
    finally:
        server.should_exit = True
        thread.join(10)
        engine.dispose()
        sock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--groups", type=int, default=1, choices=[1, 10])
    parser.add_argument("--rounds", type=int, choices=[1, 2, 20], default=2)
    parser.add_argument(
        "--capacity",
        action="store_true",
        help="Local fixture only: allow 2000 writes per minute for the shared account",
    )
    parser.add_argument("--accounts", type=int, choices=[1, 10], default=1)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        evidence = asyncio.run(
            matrix(
                Path(folder),
                args.rounds,
                args.groups,
                capacity=args.capacity,
                accounts=args.accounts,
            )
        )
        with args.out.open("x", encoding="utf8") as handle:
            json.dump(evidence, handle, indent=2)
            handle.write("\n")
