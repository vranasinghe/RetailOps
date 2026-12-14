"""Score the latest completed forecast against sales that have been released."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from ml.ingestion.catalog import DatasetCatalog
from ml.monitoring.performance import evaluate_performance
from ml.monitoring.policy import load_policy
from ml.monitoring.store import MonitoringStore
from ml.monitoring.triggers import consider_retrain
from ml.training_gate import load_training_frame
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.tables import ForecastJobRow, ForecastRow

RETRAINING_FLOW = "p08-retraining"


@dataclass(frozen=True)
class PerformanceRefused(Exception):
    """The request cannot be scored. `code` maps to an API error code."""

    status: int
    code: str
    detail: str


def _latest_job(db: Session) -> ForecastJobRow | None:
    with_rows = select(ForecastRow.job_id).distinct()
    return db.scalar(
        select(ForecastJobRow)
        .where(ForecastJobRow.status == "completed", ForecastJobRow.id.in_(with_rows))
        .order_by(ForecastJobRow.created_at.desc())
        .limit(1)
    )


def _retraining_running(settings: Settings) -> bool:
    if not settings.pipeline_db or not Path(settings.pipeline_db).exists():
        return False
    from pipelines.store import PipelineStore

    store = PipelineStore(Path(settings.pipeline_db))
    try:
        return any(
            run.flow_name == RETRAINING_FLOW and run.status == "running"
            for run in store.list_runs()
        )
    finally:
        store.close()


def evaluate_latest(db: Session, settings: Settings, clock: str | None) -> dict[str, object]:
    """Score, persist, and act on the newest completed forecast job.

    Actual sales come from the job's dataset version, so only released rows are
    read. Without `clock` the last released day is used. A degraded window adds an
    alert and asks the retraining trigger, which needs consecutive windows and
    never moves the champion alias.
    """
    if not settings.monitoring_db:
        raise PerformanceRefused(409, "not_configured", "monitoring storage is not configured")
    job = _latest_job(db)
    if job is None:
        raise PerformanceRefused(404, "no_forecast", "no completed forecast job has rows")
    root = Path(settings.data_root)
    catalog = DatasetCatalog(root / "catalog" / "datasets.sqlite")
    try:
        report = catalog.get_by_version(job.dataset_version)
    finally:
        catalog.close()
    if report is None:
        raise PerformanceRefused(
            404, "no_dataset", f"dataset {job.dataset_version} of the forecast is missing"
        )
    released = load_training_frame(root, report)
    rows = db.scalars(select(ForecastRow).where(ForecastRow.job_id == job.id)).all()
    predictions = pd.DataFrame(
        {
            "item_id": [row.item_id for row in rows],
            "store_id": [row.store_id for row in rows],
            "target_date": [row.target_date for row in rows],
            "horizon": [row.horizon for row in rows],
            "prediction": [row.prediction for row in rows],
        }
    )
    actual_columns = ["item_id", "store_id", "date", "unit_sales"]
    if "cat_id" in released.columns:
        actual_columns.append("cat_id")
    as_of = clock or pd.Timestamp(released["date"].max()).date().isoformat()
    policy = load_policy(Path(settings.monitoring_policy))
    # Sales released after the forecast origin are the data a retrain would add.
    dates = pd.to_datetime(released["date"])
    new_rows = int(((dates > pd.Timestamp(job.origin)) & (dates <= pd.Timestamp(as_of))).sum())
    scored = evaluate_performance(
        predictions,
        released[actual_columns],
        clock=as_of,
        wape_threshold=policy.wape_threshold,
    )
    body: dict[str, object] = {
        **scored,
        "job_id": job.id,
        "origin": job.origin,
        "model_version": job.model_version,
        "dataset_version": job.dataset_version,
        "new_rows_since_origin": new_rows,
        "retraining": None,
    }
    store = MonitoringStore(Path(settings.monitoring_db))
    try:
        report_id = store.save_report("performance", body)
        if body["performance_degraded"] is True:
            metrics = body.get("metrics")
            wape = metrics.get("wape") if isinstance(metrics, dict) else None
            store.add_alert(
                report_id,
                "performance",
                f"forecast WAPE {wape} is above {policy.wape_threshold} "
                f"for job {job.id} at clock {as_of}",
            )
            body["retraining"] = consider_retrain(
                store,
                policy,
                reason="performance_degradation",
                new_rows=new_rows,
                already_running=_retraining_running(settings),
                manual_override=False,
            )
    finally:
        store.close()
    body["report_id"] = report_id
    return body


def latest_report(settings: Settings) -> dict[str, object] | None:
    if not settings.monitoring_db:
        return None
    store = MonitoringStore(Path(settings.monitoring_db))
    try:
        found = store.latest("performance")
    finally:
        store.close()
    if found is not None:
        found["report_id"] = found["id"]
    return found
