"""Durable database queue. A claim's attempt number fences late workers."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd
from ml.forecasting.contract import FEATURE_PIPELINE_VERSION
from ml.forecasting.features import CategoryCodes
from ml.ingestion.catalog import DatasetCatalog
from ml.monitoring.metrics import FORECAST_FAILURES, INFERENCE, PREDICTIONS
from ml.serving.forecast import generate_forecast, prepare_forecast, score_forecast
from ml.training_gate import load_training_frame
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.api.schemas import ForecastBody
from app.core.config import Settings
from app.db.tables import ForecastJobRow as Job
from app.db.tables import ForecastRow as Row
from app.db.tables import ForecastTask as Task
from app.services.cache import ChampionCache
from app.services.identity import now_text
from app.services.registry import RegistryGateway

LEASE = 300
ATTEMPTS = 3
CHUNK = 64
CLOSED = 1e12
CONFIG = "batch-v1"


def normalize(body: ForecastBody) -> dict[str, list[str]]:
    date.fromisoformat(body.origin)
    groups = {"store_id": body.stores, "cat_id": body.categories, "item_id": body.products}
    if any(not v.strip() or len(v) > 64 for vs in groups.values() for v in vs):
        raise ValueError("invalid selector")
    if any(h < 1 or h > 28 for h in body.horizons):
        raise ValueError("invalid horizon")
    return {k: sorted(set(v)) for k, v in groups.items() if v}


def specification(body: ForecastBody, name: str, version: str, owner: str) -> tuple[Job, Task]:
    filters = json.dumps(normalize(body), sort_keys=True)
    horizons = ",".join(map(str, sorted(set(body.horizons))))
    key = [
        body.dataset_version,
        body.origin,
        horizons,
        name,
        version,
        filters,
        FEATURE_PIPELINE_VERSION,
        CONFIG,
    ]
    fingerprint = hashlib.sha256(json.dumps(key).encode()).hexdigest()
    job = Job(
        id=uuid4().hex,
        status="queued",
        dataset_version=body.dataset_version,
        origin=body.origin,
        horizons=horizons,
        model_name=name,
        model_version=version,
        feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        created_at=now_text(),
    )
    return job, Task(
        job_id=job.id, fingerprint=fingerprint, filters=filters, ready=time.time(), owner=owner
    )


def selected(
    frame: pd.DataFrame, origin: str, filters: dict[str, list[str]]
) -> tuple[pd.DataFrame, CategoryCodes]:
    dates = pd.to_datetime(frame.date)
    stamp = pd.Timestamp(origin)
    codes = CategoryCodes.fit(frame.loc[dates <= stamp])
    mask = dates == stamp
    for column, values in filters.items():
        mask &= frame[column].isin(values)
    keys = frame.loc[mask, ["item_id", "store_id"]].drop_duplicates()
    if keys.empty or len(keys) > 32000:
        raise ValueError("empty or oversized selection")
    return keys, codes


class ForecastRunner:
    def __init__(
        self,
        sessions: sessionmaker[Session],
        settings: Settings,
        registry: RegistryGateway,
        cache: ChampionCache,
    ) -> None:
        self.sessions = sessions
        self.settings = settings
        self.registry = registry
        self.cache = cache
        self.lock = threading.Lock()
        self.local = threading.Lock()
        self.sqlite_writer = threading.Lock()
        self.responses: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
        self.features: OrderedDict[str, pd.DataFrame] = OrderedDict()
        self.history: tuple[str, pd.DataFrame] | None = None

    def version(self) -> str:
        version = self.registry.champion_version(self.settings.registered_model)
        if not version:
            raise LookupError("champion unavailable")
        return version

    def model(self, version: str) -> Any:
        name = self.settings.registered_model

        def load() -> Any:
            loader = getattr(self.registry, "load_version", None)
            if loader:
                return loader(name, version)
            model = self.registry.load_champion(name)
            if self.version() != version:
                raise LookupError("champion changed")
            return model

        return self.cache.get(version, load)

    def frame(self, version: str) -> pd.DataFrame:
        if self.history and self.history[0] == version:
            return self.history[1]
        root = Path(self.settings.data_root)
        catalog = DatasetCatalog(root / "catalog" / "datasets.sqlite")
        try:
            report = catalog.get_by_version(version)
        finally:
            catalog.close()
        if report is None:
            raise ValueError("unknown dataset")
        if (
            report.parquet_trainable is None
            or (root / report.parquet_trainable).stat().st_size > 128 * 1024**2
        ):
            raise ValueError("missing or oversized training artifact")
        import pyarrow.parquet as pq  # type: ignore[import-untyped]

        if pq.ParquetFile(root / report.parquet_trainable).metadata.num_rows > 2_000_000:
            raise ValueError("dataset exceeds worker row limit")
        frame = load_training_frame(root, report)
        self.history = (version, frame)
        return frame

    def single(self, body: ForecastBody, refresh: bool) -> dict[str, Any]:
        if len(body.products) != 1 or len(body.stores) != 1:
            raise ValueError("select one item and store")
        version = self.version()
        job, task = specification(body, self.settings.registered_model, version, "")
        key = str(task.fingerprint)
        if not self.lock.acquire(timeout=2):
            raise TimeoutError
        try:
            hit = not refresh and key in self.responses
            if not hit:
                # Refresh always scores again. Only deterministic, versioned inputs are reused.
                features = self.features.get(key)
                if features is None:
                    frame = self.frame(job.dataset_version)
                    keys, codes = selected(frame, job.origin, json.loads(task.filters))
                    subset = frame.merge(keys, on=["item_id", "store_id"])
                    features = prepare_forecast(
                        subset, job.origin, sorted(set(body.horizons)), codes=codes
                    )
                    self.features[key] = features
                    if len(self.features) > 128:
                        self.features.popitem(last=False)
                self.features.move_to_end(key)
                rows = score_forecast(features, self.model(version))
                self.responses[key] = rows
                if len(self.responses) > 512:
                    self.responses.popitem(last=False)
            self.responses.move_to_end(key)
            return dict(
                cached=hit,
                model_version=version,
                dataset_version=job.dataset_version,
                rows=self.responses[key],
            )
        finally:
            self.lock.release()

    def submit(self, job_id: str) -> None:
        # External workers always discover work from the database.
        mode = self.settings.forecast_worker
        if mode == "local" or (mode == "auto" and self.settings.environment == "local"):
            if self.local.acquire(blocking=False):
                threading.Thread(target=self._drain, daemon=True).start()

    def _drain(self) -> None:
        try:
            while True:
                if self.once():
                    continue
                with self.sessions() as db:
                    if db.scalar(select(Task.job_id).where(Task.ready < CLOSED).limit(1)) is None:
                        break
                time.sleep(0.5)
        finally:
            self.local.release()
        with self.sessions() as db:
            if db.scalar(select(Task.job_id).where(Task.ready < CLOSED).limit(1)):
                self.submit("")

    def once(self) -> bool:
        with self.sessions.begin() as db:
            now = time.time()
            key = db.scalar(
                select(Task.job_id).where(Task.ready <= now).order_by(Task.ready).limit(1)
            )
            if not key:
                return False
            attempt = db.scalar(
                update(Task)
                .where(Task.job_id == key, Task.ready <= now)
                .values(ready=now + LEASE, attempts=Task.attempts + 1, done=0)
                .returning(Task.attempts)
            )
            if not attempt:
                return False
            job = db.get_one(Job, key)
            task = db.get_one(Task, key)
            if attempt > ATTEMPTS:
                task.ready = CLOSED
                task.fingerprint = None
                job.status = "failed"
                job.error = "attempt deadline exceeded"
                job.finished_at = now_text()
                return True
            job.status = "running"
            job.error = None
            db.execute(delete(Row).where(Row.job_id == key))
        offset = 0
        try:
            if (
                job.feature_pipeline_version != FEATURE_PIPELINE_VERSION
                or job.model_name != self.settings.registered_model
            ):
                raise ValueError("worker configuration mismatch")
            with self.lock:
                history = self.frame(job.dataset_version)
                keys, codes = selected(history, job.origin, json.loads(task.filters))
                model = self.model(job.model_version)
            horizons = list(map(int, job.horizons.split(",")))
            # Partition series once, keeping complete histories together.
            keys = keys.copy()
            keys["_chunk"] = range(len(keys))
            keys["_chunk"] //= CHUNK
            panel = history.merge(keys, on=["item_id", "store_id"])
            for part, subset in panel.groupby("_chunk", sort=True):
                offset = int(part) * CHUNK
                with self.sessions() as db:
                    if not db.scalar(
                        select(Task.job_id).where(
                            Task.job_id == key, Task.attempts == attempt, Task.ready < CLOSED
                        )
                    ):
                        return True
                with self.lock, INFERENCE.time():
                    predictions = generate_forecast(
                        subset, job.origin, horizons, model, codes=codes
                    )
                done = min(offset + CHUNK, len(keys))
                if len(predictions) != (done - offset) * len(horizons):
                    raise ValueError("incomplete forecast")
                PREDICTIONS.inc(len(predictions))
                with self.sessions.begin() as db:
                    active = db.scalar(
                        update(Task)
                        .where(
                            Task.job_id == key,
                            Task.attempts == attempt,
                            Task.ready < CLOSED,
                            Task.ready > time.time(),
                        )
                        .values(
                            done=done,
                            total=len(keys),
                            ready=CLOSED if done == len(keys) else task.ready,
                        )
                        .returning(Task.job_id)
                    )
                    if not active:
                        return True
                    db.execute(
                        insert(Row),
                        [
                            dict(
                                id=f"{key[:24]}{offset * len(horizons) + i:08x}",
                                job_id=key,
                                model_version=job.model_version,
                                dataset_version=job.dataset_version,
                                **p,
                            )
                            for i, p in enumerate(predictions)
                        ],
                    )
                    if done == len(keys):
                        db.execute(
                            update(Job)
                            .where(Job.id == key)
                            .values(status="completed", finished_at=now_text())
                        )
        except Exception as exc:
            with self.sessions.begin() as db:
                failure = f"{type(exc).__name__} at series offset {offset}"
                retry = attempt < ATTEMPTS and not isinstance(exc, (ValueError, MemoryError))
                values: dict[str, Any] = dict(
                    failure=failure, ready=time.time() + 2**attempt if retry else CLOSED
                )
                if not retry:
                    FORECAST_FAILURES.inc()
                    values["fingerprint"] = None
                if db.scalar(
                    update(Task)
                    .where(Task.job_id == key, Task.attempts == attempt, Task.ready < CLOSED)
                    .values(**values)
                    .returning(Task.job_id)
                ):
                    db.execute(
                        update(Job)
                        .where(Job.id == key)
                        .values(
                            status="queued" if retry else "failed",
                            error=failure,
                            finished_at=None if retry else now_text(),
                        )
                    )
        return True
