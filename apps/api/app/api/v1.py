"""Versioned routes. Authorization is enforced in the dependencies, not the UI."""

import csv
import io
from collections.abc import Iterator
from contextlib import nullcontext
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from ml.ingestion.catalog import DatasetCatalog
from ml.monitoring.performance import score_forecast
from ml.monitoring.store import MonitoringStore
from pipelines.store import PipelineRun, PipelineStore
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.api.deps import Db, require_roles
from app.api.schemas import (
    DeploymentBody,
    ForecastBody,
    InventoryBody,
    LoginBody,
    PerformanceBody,
    PipelineBody,
    RollbackBody,
    UserBody,
)
from app.core.config import Settings
from app.db.tables import (
    AuditEventRow,
    DeploymentRow,
    ForecastJobRow,
    ForecastRow,
    ForecastTask,
    InventoryRow,
    PipelineRequestRow,
    UserRow,
)
from app.services.deployments import DeploymentController
from app.services.forecast_jobs import CLOSED, specification
from app.services.identity import audit, create_user, login, logout, now_text, open_demo_session
from app.services.inventory import decide
from app.services.orchestration import PipelineRefused
from app.services.performance import PerformanceRefused, evaluate_latest
from app.services.performance import latest_report as latest_performance

router = APIRouter(prefix="/api/v1")

READ_ROLES = ("administrator", "ml_engineer", "business_analyst", "viewer")
EXPORT_ROLES = ("administrator", "ml_engineer", "business_analyst")
FORECAST_ROLES = EXPORT_ROLES
PIPELINE_ROLES = ("administrator", "ml_engineer")
RELEASE_ROLES = ("administrator",)
ADMIN_ROLES = ("administrator",)


def _error(status: int, code: str, detail: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "detail": detail})


def _settings(request: Request) -> Settings:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise _error(503, "misconfigured", "settings missing")
    return settings


def _page(total: int, limit: int, offset: int, items: list[object]) -> dict[str, object]:
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/auth/demo")
def demo_status(request: Request) -> dict[str, bool]:
    """Public flag. It does not reveal a password or a session."""
    return {"demo_mode": _settings(request).demo_mode}


@router.post("/auth/demo")
def demo_login(request: Request, response: Response, db: Db) -> dict[str, str]:
    """Start a read-only viewer session when demo mode is enabled."""
    settings = _settings(request)
    if not settings.demo_mode:
        raise _error(404, "not_found", "demonstration mode is off")
    return open_demo_session(db, request, response, settings, str(request.state.request_id))


@router.post("/auth/login")
def auth_login(body: LoginBody, request: Request, response: Response, db: Db) -> dict[str, str]:
    """Verify credentials and issue a session cookie and CSRF token."""
    return login(
        db,
        request,
        response,
        _settings(request),
        body.username,
        body.password,
        request.state.request_id,
    )


@router.post("/auth/logout")
def auth_logout(
    request: Request,
    response: Response,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, str]:
    """Revoke the current session and clear its cookie."""
    logout(db, request, response, user, str(request.state.request_id))
    return {"status": "logged_out"}


@router.get("/auth/me")
def auth_me(user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))]) -> dict[str, str]:
    """Identity for the signed-in session. The cookie is the credential."""
    return {"username": user.username, "role": user.role}


@router.get("/users")
def list_users(
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*ADMIN_ROLES))],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    """List application users as administrator."""
    del user
    total = int(db.scalar(select(func.count()).select_from(UserRow)) or 0)
    rows = db.scalars(select(UserRow).order_by(UserRow.username).limit(limit).offset(offset)).all()
    return _page(
        total,
        limit,
        offset,
        [{"id": row.id, "username": row.username, "role": row.role} for row in rows],
    )


@router.post("/users", status_code=201)
def post_user(
    body: UserBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*ADMIN_ROLES))],
) -> dict[str, str]:
    """Create a user with an explicit role as administrator."""
    created = create_user(db, body.username, body.password, body.role)
    audit(
        db,
        actor=user.username,
        action="create_user",
        target=created.username,
        request_id=str(request.state.request_id),
        outcome="allowed",
    )
    db.commit()
    return {"id": created.id, "username": created.username, "role": created.role}


@router.get("/audit")
def list_audit(
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*ADMIN_ROLES))],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    """Page through administrator audit events."""
    del user
    total = int(db.scalar(select(func.count()).select_from(AuditEventRow)) or 0)
    rows = db.scalars(
        select(AuditEventRow).order_by(AuditEventRow.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return _page(
        total,
        limit,
        offset,
        [
            {
                "id": row.id,
                "actor": row.actor,
                "action": row.action,
                "target": row.target,
                "request_id": row.request_id,
                "outcome": row.outcome,
                "created_at": row.created_at,
            }
            for row in rows
        ],
    )


@router.get("/datasets")
def list_datasets(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    """Page through source, version and training eligibility in the local catalog."""
    del user
    catalog = _catalog(request)
    try:
        reports = catalog.list_reports() if catalog is not None else []
    finally:
        if catalog is not None:
            catalog.close()
    page = reports[offset : offset + limit]
    return _page(
        len(reports),
        limit,
        offset,
        [
            {
                "dataset_version": report.dataset_version,
                "outcome": report.outcome,
                "source": report.source,
                "profile": report.profile,
                "training_allowed": report.training_allowed,
                "license_note": report.license_note,
            }
            for report in page
        ],
    )


@router.get("/experiments")
def list_experiments(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """List experiments visible to the configured tracking client."""
    del user
    experiments = request.app.state.tracking.list_experiments()
    return {"items": experiments, "total": len(experiments)}


@router.get("/experiments/{name}/runs")
def list_experiment_runs(
    name: str,
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    """List runs for a named experiment."""
    del user
    runs = request.app.state.tracking.list_runs(name, limit)
    return {"items": runs, "total": len(runs)}


@router.get("/models")
def list_models(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """Inspect registry versions and the champion alias."""
    del user
    settings = _settings(request)
    versions = request.app.state.registry.list_versions(settings.registered_model)
    champion = request.app.state.registry.champion_version(settings.registered_model)
    return {
        "model_name": settings.registered_model,
        "champion_version": champion,
        "items": [
            {"version": item.version, "aliases": list(item.aliases), "run_id": item.run_id}
            for item in versions
        ],
    }


@router.get("/pipelines/runs")
def list_pipeline_runs(
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    """Pipeline requests made through the API, with the run row the flow wrote, if any."""
    del user
    total = db.scalar(select(func.count()).select_from(PipelineRequestRow)) or 0
    rows = db.scalars(
        select(PipelineRequestRow)
        .order_by(PipelineRequestRow.created_at.desc(), PipelineRequestRow.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    runs = _pipeline_runs(
        _settings(request), [(row.flow_name, row.idempotency_key) for row in rows]
    )
    items: list[object] = []
    for row in rows:
        run = runs.get((row.flow_name, row.idempotency_key))
        items.append(
            {
                "id": row.id,
                "flow_name": row.flow_name,
                "idempotency_key": row.idempotency_key,
                "request_status": row.status,
                "requested_by": row.requested_by,
                "created_at": row.created_at,
                "pipeline_run_id": None if run is None else run.id,
                "run_status": None if run is None else run.status,
                "prefect_flow_run_id": None if run is None else run.prefect_flow_run_id,
                "failure_reason": "pipeline failed" if run and run.failure_reason else None,
            }
        )
    return _page(int(total), limit, offset, items)


def _pipeline_runs(
    settings: Settings, keys: list[tuple[str, str]]
) -> dict[tuple[str, str], PipelineRun]:
    from pathlib import Path

    path = Path(settings.pipeline_db)
    if not keys or not path.exists():
        return {}
    store = PipelineStore(path)
    try:
        found: dict[tuple[str, str], PipelineRun] = {}
        for key in keys:
            run = store.get_by_key(*key)
            if run is not None:
                found[key] = run
        return found
    finally:
        store.close()


@router.post("/pipelines/runs", status_code=202)
def start_pipeline(
    body: PipelineBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*PIPELINE_ROLES))],
) -> dict[str, str]:
    """Record a request and, with the local runner, start the flow once per key."""
    existing = db.scalars(
        select(PipelineRequestRow).where(
            PipelineRequestRow.flow_name == body.flow_name,
            PipelineRequestRow.idempotency_key == body.idempotency_key,
        )
    ).first()
    if existing is not None:
        return {"id": existing.id, "status": "duplicate"}
    try:
        accepted = request.app.state.orchestration.accept(
            body.flow_name, body.idempotency_key, body.parameters
        )
    except PipelineRefused as exc:
        audit(
            db,
            actor=user.username,
            action="start_pipeline",
            target=body.flow_name,
            request_id=str(request.state.request_id),
            outcome=f"refused:{exc.code}",
        )
        db.commit()
        raise _error(exc.status, exc.code, exc.detail) from exc
    row = PipelineRequestRow(
        id=uuid4().hex,
        flow_name=body.flow_name,
        idempotency_key=body.idempotency_key,
        status=str(accepted.get("status", "accepted")),
        prefect_flow_run_id=accepted.get("prefect_flow_run_id"),
        requested_by=user.username,
        created_at=now_text(),
    )
    db.add(row)
    audit(
        db,
        actor=user.username,
        action="start_pipeline",
        target=body.flow_name,
        request_id=str(request.state.request_id),
        outcome=row.status,
    )
    db.commit()
    return {"id": row.id, "status": row.status}


@router.post("/forecasts", status_code=202)
def create_forecast(
    body: ForecastBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*FORECAST_ROLES))],
) -> dict[str, str]:
    """Submit a batch forecast and return the job identifier."""
    runner = request.app.state.forecast_runner
    try:
        version = runner.version()
    except Exception as exc:
        raise _error(503, "unavailable", "champion unavailable") from exc
    try:
        job, task = specification(body, _settings(request).registered_model, version, user.username)
    except ValueError as exc:
        raise _error(422, "invalid_forecast", "invalid date, selector or horizon") from exc
    # SQLite has one writer. Queue before checkout to avoid starving the
    # connection pool with competing transactions. PostgreSQL uses the unique key.
    guard = runner.sqlite_writer if db.get_bind().dialect.name == "sqlite" else nullcontext()
    with guard:
        return _enqueue(job, task, db, request, user)


def _enqueue(
    job: ForecastJobRow, task: ForecastTask, db: Db, request: Request, user: UserRow
) -> dict[str, str]:
    runner = request.app.state.forecast_runner
    fingerprint = task.fingerprint

    def existing() -> ForecastJobRow | None:
        return db.scalar(
            select(ForecastJobRow).join(ForecastTask).where(ForecastTask.fingerprint == fingerprint)
        )

    previous = existing()
    if previous:
        db.commit()
        return {"id": previous.id, "status": previous.status}
    if (
        db.scalar(select(func.count()).select_from(ForecastTask).where(ForecastTask.ready < CLOSED))
        or 0
    ) >= 500:
        db.rollback()
        raise _error(429, "queue_full", "forecast queue at capacity")
    try:
        db.add(job)
        db.flush()
        db.add(task)
        audit(
            db,
            actor=user.username,
            action="create_forecast",
            target=job.id,
            request_id=str(request.state.request_id),
            outcome="queued",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        previous = existing()
        if previous:
            return {"id": previous.id, "status": previous.status}
        raise
    runner.submit(job.id)
    return {"id": job.id, "status": "queued"}


@router.post("/forecast-series")
def single_series(
    body: ForecastBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*FORECAST_ROLES))],
    refresh: bool = False,
) -> dict[str, object]:
    """Score one product and store with the configured model."""
    try:
        result: dict[str, object] = request.app.state.forecast_runner.single(body, refresh)
        return result
    except ValueError as exc:
        raise _error(422, "invalid_series", "check dataset, origin and series") from exc
    except Exception as exc:
        raise _error(503, "unavailable", "forecast busy or unavailable") from exc


@router.get("/products")
def products(
    dataset_version: str,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, object]:
    """Page through products for the specified dataset."""
    runner = request.app.state.forecast_runner
    if not runner.lock.acquire(timeout=2):
        raise _error(503, "busy", "catalog busy")
    try:
        frame = runner.frame(dataset_version)
        if getattr(runner, "product_version", None) != dataset_version:
            runner.products = (
                frame[["item_id", "store_id", "cat_id"]]
                .drop_duplicates()
                .sort_values(["store_id", "item_id"])
            )
            runner.product_version = dataset_version
        return _page(
            len(runner.products),
            limit,
            offset,
            runner.products.iloc[offset : offset + limit].to_dict("records"),
        )
    except ValueError as exc:
        raise _error(422, "invalid_dataset", "dataset unavailable") from exc
    finally:
        runner.lock.release()


@router.get("/forecast-summary")
def summary(
    db: Db, user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))]
) -> dict[str, int]:
    """Count forecast jobs by state."""
    return {
        state: int(count)
        for state, count in db.execute(
            select(ForecastJobRow.status, func.count()).group_by(ForecastJobRow.status)
        )
    }


@router.post("/forecasts/{job_id}/cancel")
def cancel(
    job_id: str,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*FORECAST_ROLES))],
) -> dict[str, str]:
    """Cancel a running or queued forecast as owner or administrator."""
    allowed = update(ForecastTask).where(ForecastTask.job_id == job_id, ForecastTask.ready < CLOSED)
    if user.role != "administrator":
        allowed = allowed.where(ForecastTask.owner == user.username)
    if not db.scalar(allowed.values(ready=CLOSED, fingerprint=None).returning(ForecastTask.job_id)):
        raise _error(409, "not_cancellable", "job closed or owned by another user")
    db.execute(
        update(ForecastJobRow)
        .where(ForecastJobRow.id == job_id)
        .values(status="cancelled", finished_at=now_text())
    )
    audit(
        db,
        actor=user.username,
        action="cancel_forecast",
        target=job_id,
        request_id=str(request.state.request_id),
        outcome="cancelled",
    )
    db.commit()
    return {"id": job_id, "status": "cancelled"}


@router.get("/forecasts/{job_id}")
def get_forecast(
    job_id: str,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, object]:
    """Inspect progress and page through completed prediction rows."""
    job = db.get(ForecastJobRow, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "detail": "forecast job not found"}
        )
    task = db.get(ForecastTask, job_id)
    rows = (
        db.scalars(
            select(ForecastRow)
            .where(ForecastRow.job_id == job_id)
            .order_by(ForecastRow.id)
            .offset(offset)
            .limit(limit + 1)
        ).all()
        if job.status == "completed"
        else []
    )
    return {
        "has_more": len(rows) > limit,
        "progress": dict(
            done=task.done, total=task.total, attempts=task.attempts, failure=task.failure
        )
        if task
        else None,
        "can_cancel": bool(
            task
            and task.ready < CLOSED
            and (task.owner == user.username or user.role == "administrator")
        ),
        "id": job.id,
        "status": job.status,
        "dataset_version": job.dataset_version,
        "origin": job.origin,
        "model_name": job.model_name,
        "model_version": job.model_version,
        "error": job.error,
        "rows": [
            {
                "item_id": row.item_id,
                "store_id": row.store_id,
                "origin_date": row.origin_date,
                "target_date": row.target_date,
                "horizon": row.horizon,
                "prediction": row.prediction,
                "model_version": row.model_version,
                "dataset_version": row.dataset_version,
                "feature_pipeline_version": row.feature_pipeline_version,
            }
            for row in rows[:limit]
        ],
    }


@router.get("/forecasts/{job_id}/export")
def export_forecast(
    job_id: str,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*EXPORT_ROLES))],
) -> Response:
    """Download completed forecast rows in CSV format."""
    del user
    job = db.get(ForecastJobRow, job_id)
    if not job or job.status != "completed":
        raise _error(409, "not_ready", "completed job required")

    def chunks() -> Iterator[str]:
        fields = [
            "item_id",
            "store_id",
            "origin_date",
            "target_date",
            "horizon",
            "prediction",
            "model_version",
            "dataset_version",
        ]
        yield ",".join(fields) + "\n"
        last = ""
        while True:
            rows = db.scalars(
                select(ForecastRow)
                .where(ForecastRow.job_id == job_id, ForecastRow.id > last)
                .order_by(ForecastRow.id)
                .limit(500)
            ).all()
            if not rows:
                break
            last = rows[-1].id
            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerows([getattr(row, field) for field in fields] for row in rows)
            db.commit()
            yield buffer.getvalue()

    return StreamingResponse(
        chunks(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=forecasts.csv"},
    )


@router.post("/inventory", status_code=201)
def create_inventory(
    body: InventoryBody,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*PIPELINE_ROLES))],
) -> dict[str, str]:
    """Record an inventory position with source and as-of date."""
    del user
    row = InventoryRow(
        id=uuid4().hex,
        item_id=body.item_id,
        store_id=body.store_id,
        on_hand=body.on_hand,
        lead_time_days=body.lead_time_days,
        safety_stock=body.safety_stock,
        source=body.source,
        as_of=body.as_of,
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "source": row.source}


@router.get("/inventory/{item_id}/{store_id}")
def inventory_decision(
    item_id: str,
    store_id: str,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """Read the position and its replenishment decision for one item and store."""
    del user
    row = db.scalar(
        select(InventoryRow)
        .where(InventoryRow.item_id == item_id, InventoryRow.store_id == store_id)
        .order_by(InventoryRow.as_of.desc())
    )
    if row is None:
        decision = decide(
            item_id=item_id,
            store_id=store_id,
            on_hand=None,
            lead_time_days=None,
            safety_stock=None,
            source="missing",
            daily_demand=None,
        )
    else:
        daily_demand = _latest_daily_demand(db, item_id, store_id)
        decision = decide(
            item_id=item_id,
            store_id=store_id,
            on_hand=row.on_hand,
            lead_time_days=row.lead_time_days,
            safety_stock=row.safety_stock,
            source=row.source,
            daily_demand=daily_demand,
        )
    return {
        "item_id": decision.item_id,
        "store_id": decision.store_id,
        "source": decision.source,
        "status": decision.status,
        "order_quantity": decision.order_quantity,
        "reason": decision.reason,
    }


def _latest_daily_demand(db: Db, item_id: str, store_id: str) -> float | None:
    """Mean one-day prediction from the newest completed job that scored this series.

    Older jobs are not added in, and failed jobs are ignored.
    """
    latest_job = db.scalar(
        select(ForecastJobRow.id)
        .join(ForecastRow, ForecastRow.job_id == ForecastJobRow.id)
        .where(
            ForecastJobRow.status == "completed",
            ForecastRow.item_id == item_id,
            ForecastRow.store_id == store_id,
        )
        .order_by(ForecastJobRow.created_at.desc())
        .limit(1)
    )
    if latest_job is None:
        return None
    mean = db.scalar(
        select(func.avg(ForecastRow.prediction)).where(
            ForecastRow.job_id == latest_job,
            ForecastRow.item_id == item_id,
            ForecastRow.store_id == store_id,
        )
    )
    return None if mean is None else float(mean)


@router.get("/monitoring/summary")
def monitoring_summary(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """Latest drift report, or an explicit statement that none has been stored."""
    del user
    latest = _latest_report(request)
    stored = latest_performance(_settings(request))
    performance_status = "pending" if stored is None else str(stored.get("status", "pending"))
    if latest is None:
        return {
            "status": "no_report",
            "performance": performance_status,
            "detail": "No monitoring report has been stored.",
        }
    return {
        "status": "available",
        "performance": performance_status,
        "scenario": latest.get("scenario"),
        "synthetic": latest.get("synthetic"),
        "data_drift_detected": latest.get("data_drift_detected"),
        "prediction_drift_detected": latest.get("prediction_drift_detected"),
        "concept_drift_claimed": False,
    }


@router.get("/monitoring/drift")
def monitoring_drift(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """Read the latest stored drift report."""
    del user
    latest = _latest_report(request)
    if latest is None:
        raise _error(404, "no_report", "no drift report has been stored")
    return {
        "reference_window": latest.get("reference_window"),
        "current_window": latest.get("current_window"),
        "sample_size": latest.get("sample_size"),
        "method": latest.get("method"),
        "threshold": latest.get("threshold"),
        "weekday_alignment": latest.get("weekday_alignment"),
        "data_drift_detected": latest.get("data_drift_detected"),
        "prediction_drift_detected": latest.get("prediction_drift_detected"),
        "concept_drift_claimed": False,
        "synthetic": latest.get("synthetic"),
        "scenario": latest.get("scenario"),
    }


@router.get("/monitoring/performance")
def monitoring_performance(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """The latest stored score. Pending until a forecast has been scored on released sales."""
    del user
    stored = latest_performance(_settings(request))
    if stored is None:
        return score_forecast(None, None, clock="")
    return stored


@router.post("/monitoring/performance/evaluate")
def evaluate_monitoring_performance(
    body: PerformanceBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*PIPELINE_ROLES))],
) -> dict[str, object]:
    """Score the newest completed forecast, store it, and ask for retraining when degraded."""
    clock = None if body.clock is None else body.clock.isoformat()
    try:
        scored = evaluate_latest(db, _settings(request), clock)
    except PerformanceRefused as refused:
        raise _error(refused.status, refused.code, refused.detail) from refused
    audit(
        db,
        actor=user.username,
        action="evaluate_performance",
        target=str(scored["report_id"]),
        request_id=str(request.state.request_id),
        outcome=str(scored["status"]),
    )
    db.commit()
    return scored


@router.get("/monitoring/alerts")
def monitoring_alerts(
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, object]:
    """List alerts in the configured monitoring store."""
    del user
    store = _monitoring_store(request)
    if store is None:
        return {"items": [], "total": 0, "limit": 50, "offset": 0}
    try:
        items = store.list_alerts()
    finally:
        store.close()
    return {"items": items, "total": len(items), "limit": 50, "offset": 0}


@router.post("/monitoring/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: str,
    request: Request,
    user: Annotated[UserRow, Depends(require_roles(*PIPELINE_ROLES))],
) -> dict[str, str]:
    """Record acknowledgement of a monitoring alert."""
    store = _monitoring_store(request)
    if store is None:
        raise _error(404, "no_report", "monitoring storage is not configured")
    try:
        updated = store.acknowledge(alert_id, user.username)
    finally:
        store.close()
    if not updated:
        raise _error(404, "not_found", "open alert not found")
    return {"id": alert_id, "status": "acknowledged"}


def _monitoring_store(request: Request) -> MonitoringStore | None:
    settings = _settings(request)
    if not settings.monitoring_db:
        return None
    from pathlib import Path

    return MonitoringStore(Path(settings.monitoring_db))


def _latest_report(request: Request) -> dict[str, object] | None:
    store = _monitoring_store(request)
    if store is None:
        return None
    try:
        return store.latest("drift")
    finally:
        store.close()


@router.post("/deployments", status_code=202)
def request_deployment(
    body: DeploymentBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*PIPELINE_ROLES))],
) -> dict[str, str]:
    """Request review of a configured model version without activating it."""
    if body.model_name != _settings(request).registered_model:
        raise _error(422, "unknown_model", "use the configured registry model")
    row = DeploymentRow(
        id=uuid4().hex,
        model_name=body.model_name,
        version=body.version,
        previous_champion=None,
        status="requested",
        health_detail=None,
        requested_by=user.username,
        decided_by=None,
        note=None,
        created_at=now_text(),
    )
    db.add(row)
    audit(
        db,
        actor=user.username,
        action="request_deployment",
        target=row.id,
        request_id=str(request.state.request_id),
        outcome="requested",
    )
    db.commit()
    return {"id": row.id, "status": row.status}


@router.post("/deployments/{deployment_id}/activate")
def activate_deployment(
    deployment_id: str,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*RELEASE_ROLES))],
) -> dict[str, str | None]:
    """Run health checks and activate a pending deployment as administrator."""
    row = db.get(DeploymentRow, deployment_id)
    if row is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "detail": "deployment not found"}
        )
    controller = DeploymentController(request.app.state.registry, request.app.state.champion_cache)
    if row.status != "requested" or row.model_name != _settings(request).registered_model:
        raise _error(409, "invalid_deployment", "pending configured model required")
    force = not _settings(request).secure and request.headers.get("x-force-health-failure") == "1"
    try:
        if _settings(request).secure:
            request.app.state.registry.require_candidate(row.model_name, row.version)
        previous = controller.activate(row.model_name, row.version, force_fail=force)
        row.previous_champion = previous or None
        row.status = "active"
        row.health_detail = "health check passed"
        row.decided_by = user.username
        outcome = "active"
    except Exception:
        row.previous_champion = request.app.state.registry.champion_version(row.model_name)
        row.status = "failed"
        row.health_detail = "model health check failed"
        row.decided_by = user.username
        outcome = "failed"
    audit(
        db,
        actor=user.username,
        action="activate_deployment",
        target=row.id,
        request_id=str(request.state.request_id),
        outcome=outcome,
    )
    db.commit()
    return {
        "id": row.id,
        "status": row.status,
        "previous_champion": row.previous_champion,
        "health_detail": row.health_detail,
    }


@router.post("/deployments/{deployment_id}/rollback")
def rollback_deployment(
    deployment_id: str,
    body: RollbackBody,
    request: Request,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*RELEASE_ROLES))],
) -> dict[str, str | None]:
    """Restore an earlier version as champion. The rollback is its own deployment row."""
    original = db.get(DeploymentRow, deployment_id)
    if original is None:
        raise _error(404, "not_found", "deployment not found")
    registry = request.app.state.registry
    if original.model_name != _settings(request).registered_model:
        raise _error(409, "invalid_deployment", "configured model required")
    current = registry.champion_version(original.model_name)
    if current == body.version:
        raise _error(409, "already_champion", f"version {body.version} is already the champion")
    row = DeploymentRow(
        id=uuid4().hex,
        model_name=original.model_name,
        version=body.version,
        previous_champion=current,
        status="requested",
        health_detail=None,
        requested_by=user.username,
        decided_by=user.username,
        note=f"rollback of deployment {original.id}",
        created_at=now_text(),
        rollback_of=original.id,
    )
    controller = DeploymentController(registry, request.app.state.champion_cache)
    try:
        if _settings(request).secure and (
            body.version != original.previous_champion
            or original.status != "active"
            or original.version != current
        ):
            raise ValueError("rollback requires the previous champion")
        controller.rollback(original.model_name, body.version)
    except Exception as exc:
        row.status = "failed"
        row.health_detail = "model health check failed"
        db.add(row)
        audit(
            db,
            actor=user.username,
            action="rollback",
            target=original.id,
            request_id=str(request.state.request_id),
            outcome="failed",
        )
        db.commit()
        raise _error(409, "rollback_failed", "model health check failed") from exc
    row.status = "rolled_back"
    row.health_detail = "health check passed"
    if original.status == "active":
        original.status = "superseded"
    db.add(row)
    audit(
        db,
        actor=user.username,
        action="rollback",
        target=original.id,
        request_id=str(request.state.request_id),
        outcome="rolled_back",
    )
    db.commit()
    return {
        "id": row.id,
        "status": row.status,
        "version": row.version,
        "previous_champion": row.previous_champion,
        "rollback_of": original.id,
    }


def _deployment(row: DeploymentRow) -> dict[str, str | None]:
    return {
        "id": row.id,
        "model_name": row.model_name,
        "version": row.version,
        "previous_champion": row.previous_champion,
        "status": row.status,
        "health_detail": row.health_detail,
        "requested_by": row.requested_by,
        "decided_by": row.decided_by,
        "note": row.note,
        "rollback_of": row.rollback_of,
        "created_at": row.created_at,
    }


@router.get("/deployments")
def list_deployments(
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
    model_name: str | None = Query(default=None, max_length=128),
    status: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, object]:
    """Deployment history, newest first. Rollbacks are rows of their own."""
    del user
    query = select(DeploymentRow)
    counted = select(func.count()).select_from(DeploymentRow)
    if model_name is not None:
        query = query.where(DeploymentRow.model_name == model_name)
        counted = counted.where(DeploymentRow.model_name == model_name)
    if status is not None:
        query = query.where(DeploymentRow.status == status)
        counted = counted.where(DeploymentRow.status == status)
    total = db.scalar(counted) or 0
    rows = db.scalars(
        query.order_by(DeploymentRow.created_at.desc(), DeploymentRow.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return _page(int(total), limit, offset, [_deployment(row) for row in rows])


@router.get("/deployments/{deployment_id}")
def get_deployment(
    deployment_id: str,
    db: Db,
    user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))],
) -> dict[str, str | None]:
    """Read a deployment decision by identifier."""
    del user
    row = db.get(DeploymentRow, deployment_id)
    if row is None:
        raise _error(404, "not_found", "deployment not found")
    return _deployment(row)


def _catalog(request: Request) -> DatasetCatalog | None:
    from pathlib import Path

    path = Path(_settings(request).data_root) / "catalog" / "datasets.sqlite"
    if not path.exists():
        return None
    return DatasetCatalog(path)
