"""Read bounded aggregate snapshots without writing to operational stores."""

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from prometheus_client import CollectorRegistry, Gauge, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError


def snapshot(state: Any) -> bytes:
    registry = CollectorRegistry()

    def emit(key: str, value: Any) -> None:
        if isinstance(value, (float, int)):
            Gauge("retailops_" + key, key, registry=registry).set(value)

    try:
        with state.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            emit("db_up", 1)
            if hasattr(state.engine.pool, "checkedout"):
                emit("db_checked_out", state.engine.pool.checkedout())
            total, approved = conn.execute(
                text(
                    "SELECT count(*),sum(case when lower(state)='approved' then 1 "
                    "else 0 end) FROM inventory_recommendations"
                )
            ).one()
            emit("recommendations", total)
            emit(
                "below_safety_stock",
                conn.execute(
                    text("SELECT count(*) FROM inventory_positions WHERE on_hand <= safety_stock")
                ).scalar(),
            )
            if total:
                emit("approval_ratio", approved / total)
    except (SQLAlchemyError, AttributeError):
        if registry.get_sample_value("retailops_db_up") is None:
            emit("db_up", 0)
    version = getattr(getattr(state, "champion_cache", None), "version", None)
    if version and version.isdecimal():
        emit("active_version", int(version))
    for kind, location in (
        ("reports", state.settings.monitoring_db),
        ("runs", state.settings.pipeline_db),
    ):
        path = Path(location)
        if not path.is_file():
            continue
        try:
            db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)
            try:
                if kind == "runs":
                    for flow, metric in (
                        ("p01-ingestion", "ingestion_seconds"),
                        ("p03-features", "features_seconds"),
                    ):
                        record = db.execute(
                            "SELECT (julianday(updated_at)-julianday(created_at))*86400 "
                            "FROM pipeline_runs WHERE flow_name=? AND status='completed' "
                            "ORDER BY updated_at DESC LIMIT 1",
                            (flow,),
                        ).fetchone()
                        if record:
                            emit(metric, record[0])
                    emit(
                        "validation_failures",
                        db.execute(
                            "SELECT count(*) FROM pipeline_runs "
                            "WHERE flow_name='p02-validation' AND status='failed'"
                        ).fetchone()[0],
                    )
                    emit(
                        "failed_runs",
                        db.execute(
                            "SELECT count(*) FROM pipeline_runs WHERE status='failed'"
                        ).fetchone()[0],
                    )
                    continue
                for category in ("drift", "performance"):
                    row = db.execute(
                        "SELECT body FROM reports WHERE kind=? ORDER BY created_at DESC LIMIT 1",
                        (category,),
                    ).fetchone()
                    if not row:
                        continue
                    body = json.loads(row[0])
                    if category == "performance":
                        for key in ("coverage", "pending_rows", "missing_rows"):
                            emit(key, body.get(key))
                        for key in ("wape", "forecast_bias"):
                            emit(key, body.get("metrics", {}).get(key))
                    else:
                        emit("missing_sales_ratio", body.get("data_quality", {}).get("null_rate"))
                        emit("drift_ratio", body.get("data_drift", {}).get("drifted_share"))
                        for key in ("demand", "prediction", "price"):
                            emit(key + "_psi", body.get("psi", {}).get(key))
                        if not body.get("synthetic", True) and body.get("latest_timestamp"):
                            emit("dataset_age_seconds", time.time() - body["latest_timestamp"])
            finally:
                db.close()
        except (sqlite3.Error, ValueError, TypeError, AttributeError):
            emit(kind + "_read_error", 1)
    marker = Path(state.settings.data_root) / "backup.success"
    if marker.is_file():
        emit("backup_timestamp_seconds", marker.stat().st_mtime)
    return generate_latest(registry)
