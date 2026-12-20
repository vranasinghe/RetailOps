"""FastAPI application factory."""

import logging
import re
import secrets
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from ml.monitoring.metrics import ACTIVE, elapsed_since, observe_http
from sqlalchemy import select
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app import __version__
from app.api.router import router
from app.api.schema import RetailAPI
from app.core.config import Settings, get_settings
from app.core.http_security import HttpSecurity, WriteLimit
from app.db.session import make_engine, make_sessions
from app.db.tables import UserRow
from app.services.cache import ChampionCache
from app.services.forecast_jobs import ForecastRunner
from app.services.identity import VISITOR_USERNAME, create_user
from app.services.orchestration import LocalProcessOrchestration, RecordingOrchestration
from app.services.registry import MlflowRegistry, MlflowTracking

logger = logging.getLogger("retailops.api")


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach a correlation id. The password and body are not logged."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        incoming = request.headers.get("x-request-id") or uuid.uuid4().hex
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", incoming):
            incoming = uuid.uuid4().hex
        request.state.request_id = incoming
        logger.info("request_id=%s method=%s", incoming, request.method)
        response = await call_next(request)
        response.headers["x-request-id"] = incoming
        return response


_DEMO_WRITES = {
    "/api/v1/auth/login",
    "/api/v1/auth/logout",
    "/api/v1/auth/demo",
}


class DemoReadOnlyMiddleware(BaseHTTPMiddleware):
    """Reject changes while the public demonstration is enabled."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        settings = getattr(request.app.state, "settings", None)
        if (
            isinstance(settings, Settings)
            and settings.demo_mode
            and request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.url.path not in _DEMO_WRITES
        ):
            return JSONResponse(
                status_code=403,
                content={
                    "detail": {
                        "code": "demo_read_only",
                        "detail": "demonstration mode rejects changes",
                    }
                },
            )
        return await call_next(request)


class MetricsMiddleware(BaseHTTPMiddleware):
    """Record route-template latency. The scrape path is not counted."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        started = time.perf_counter()
        if request.url.path == "/metrics":
            return await call_next(request)
        code = 500
        with ACTIVE.track_inprogress():
            try:
                response = await call_next(request)
                code = response.status_code
                return response
            finally:
                template = getattr(request.scope.get("route"), "path", None) or "unmatched"
                method = (
                    request.method
                    if request.method
                    in {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}
                    else "OTHER"
                )
                observe_http(method, str(template), code, elapsed_since(started))


def create_app(
    settings: Settings | None = None,
    *,
    registry: object | None = None,
    tracking: object | None = None,
    orchestration: object | None = None,
) -> FastAPI:
    """Build the API. Tests pass settings directly so they do not read `.env`."""
    resolved = get_settings() if settings is None else settings

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("api_start environment=%s", resolved.environment)
        _seed_admin(_app, resolved)
        _seed_visitor(_app, resolved)
        runner = getattr(_app.state, "forecast_runner", None)
        if runner and not resolved.demo_mode:
            if resolved.forecast_warmup:
                try:
                    runner.model(runner.version())
                except Exception:
                    logger.warning("forecast warmup unavailable")
            if resolved.forecast_worker == "local" or (
                resolved.forecast_worker == "auto" and resolved.environment == "local"
            ):
                runner.submit("")
        yield
        logger.info("api_stop environment=%s", resolved.environment)

    application = RetailAPI(
        title="RetailOps AI",
        version=__version__,
        lifespan=lifespan,
        description="Local MLOps API. This process is not a production deployment.",
    )

    @application.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Pydantic errors include original input, including credentials.
        return JSONResponse(
            status_code=422,
            content={
                "detail": {"code": "invalid_input", "detail": "check request fields and values"}
            },
        )

    application.state.write_limit = WriteLimit(resolved.writes_per_minute)
    application.state.settings = resolved
    application.state.champion_cache = ChampionCache()
    tracking_uri = resolved.mlflow_tracking_uri or ""
    application.state.registry = registry if registry is not None else MlflowRegistry(tracking_uri)
    application.state.tracking = tracking if tracking is not None else MlflowTracking(tracking_uri)
    if orchestration is not None:
        application.state.orchestration = orchestration
    elif resolved.pipeline_runner == "local":
        application.state.orchestration = LocalProcessOrchestration(resolved)
    else:
        application.state.orchestration = RecordingOrchestration(
            configured=bool(resolved.prefect_api_url)
        )
    url = resolved.resolved_database_url()
    if url:
        engine = make_engine(url)
        sessions = make_sessions(engine)
        application.state.engine = engine
        application.state.sessions = sessions
        application.state.forecast_runner = ForecastRunner(
            sessions,
            resolved,
            application.state.registry,
            application.state.champion_cache,
        )
    application.add_middleware(RequestIdMiddleware)
    application.add_middleware(MetricsMiddleware)
    application.add_middleware(DemoReadOnlyMiddleware)
    application.add_middleware(HttpSecurity, settings=resolved)
    application.include_router(router)
    return application


def _seed_admin(application: FastAPI, settings: Settings) -> None:
    if not settings.admin_username or not settings.admin_password:
        return
    factory = getattr(application.state, "sessions", None)
    if factory is None:
        return
    db = factory()
    try:
        existing = db.scalar(select(UserRow).where(UserRow.username == settings.admin_username))
        if existing is None:
            create_user(db, settings.admin_username, settings.admin_password, "administrator")
            logger.info("seeded_admin username=%s", settings.admin_username)
    finally:
        db.close()


def _seed_visitor(application: FastAPI, settings: Settings) -> None:
    if not settings.demo_mode:
        return
    factory = getattr(application.state, "sessions", None)
    if factory is None:
        return
    db = factory()
    try:
        existing = db.scalar(select(UserRow).where(UserRow.username == VISITOR_USERNAME))
        if existing is None:
            create_user(db, VISITOR_USERNAME, secrets.token_urlsafe(32), "viewer")
            logger.info("seeded_visitor username=%s", VISITOR_USERNAME)
        elif existing.role != "viewer":
            logger.error("visitor_role_conflict username=%s", VISITOR_USERNAME)
    finally:
        db.close()


app = create_app()
