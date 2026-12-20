"""Isolated synthetic pipeline and SQLite query-plan probes."""

import json
import platform
import sqlite3
import statistics
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from unittest.mock import patch

import psutil
from lightgbm import LGBMRegressor
from ml.forecasting.features import CategoryCodes, build_direct_rows, numeric_feature_columns
from ml.forecasting.phase12.fixture import synthetic
from ml.ingestion.pipeline import transform_sales
from ml.training_gate import load_training_frame


def query_plan() -> dict[str, Any]:
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE forecast_rows(id TEXT PRIMARY KEY, job_id TEXT, prediction REAL)")
        db.executemany(
            "INSERT INTO forecast_rows VALUES (?,?,?)",
            ((str(i), str(i // 100), 1.0) for i in range(50000)),
        )
        sql = "SELECT * FROM forecast_rows WHERE job_id='310' ORDER BY id LIMIT 50"
        out = {}
        for stage in ("before", "after"):
            plan = db.execute("EXPLAIN QUERY PLAN " + sql).fetchall()
            samples = []
            for _ in range(101):
                start = time.perf_counter()
                db.execute(sql).fetchall()
                samples.append(1000 * (time.perf_counter() - start))
            out[stage] = dict(plan=plan, median_ms=statistics.median(samples))
            if stage == "before":
                db.execute("CREATE INDEX ix_forecast_page ON forecast_rows(job_id,id)")
        return out


def profile(root: Path, groups: int = 1) -> tuple[dict[str, Any], Any, Any, Any]:
    process = psutil.Process()
    results: dict[str, Any] = dict(
        system=platform.platform(),
        cpu=platform.processor(),
        logical=psutil.cpu_count(),
        ram=psutil.virtual_memory().total,
    )

    def measure(key: str, fn: Any, *args: Any, **kwargs: Any) -> Any:
        stop = threading.Event()
        samples = [process.memory_info().rss]

        def watch() -> None:
            while not stop.wait(0.01):
                samples.append(process.memory_info().rss)

        thread = threading.Thread(target=watch)
        thread.start()
        start = time.perf_counter()
        cpu = sum(process.cpu_times()[:2])
        try:
            return fn(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            stop.set()
            thread.join()
            results[key] = dict(
                seconds=elapsed,
                cpu_pct=100 * (sum(process.cpu_times()[:2]) - cpu) / elapsed,
                peak_rss=max(*samples, process.memory_info().rss),
            )

    with patch(
        "ml.ingestion.pipeline.transform_sales",
        lambda *a, **kw: measure("transform", transform_sales, *a, **kw),
    ):
        report = measure("fixture_and_ingest", synthetic, root, 42, store_groups=groups)
    frame = measure("read", load_training_frame, root, report)
    features = measure(
        "features",
        build_direct_rows,
        frame,
        horizons=[7, 14, 28],
        calendar=frame,
        codes=CategoryCodes.fit(frame),
        sales_for_targets=frame,
    )
    model = LGBMRegressor(n_estimators=30, n_jobs=1, random_state=42, verbosity=-1)
    measure("train", model.fit, features[numeric_feature_columns()], features.target)
    results.update(
        ingest_s=report.duration_seconds,
        version=report.dataset_version,
        rows=len(frame),
        training_rows=len(features),
        frame_bytes=int(frame.memory_usage(deep=True).sum()),
        parquet_bytes=(root / report.parquet_trainable).stat().st_size,
        disk_bytes=sum(p.stat().st_size for p in root.rglob("*") if p.is_file()),
        query=query_plan(),
    )
    return results, report, frame, model


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(profile(Path(folder))[0], indent=2))
