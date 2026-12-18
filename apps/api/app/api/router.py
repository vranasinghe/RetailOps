"""Foundation routes, pipeline logs, and the versioned API."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from ml.monitoring.metrics import CONTENT_TYPE, exposition

from app.api.pipelines import router as pipelines_router
from app.api.replenishment import router as replenishment_router
from app.api.v1 import router as v1_router
from app.core.config import Settings
from app.core.health import CheckResult, liveness_payload, readiness

router = APIRouter()
router.include_router(pipelines_router)
router.include_router(v1_router)
router.include_router(replenishment_router)


def _ready_payload(result: CheckResult) -> dict[str, object]:
    return {
        "status": "ready" if result.ready else "not_ready",
        "checks": result.checks,
    }


@router.get("/health/live")
async def live() -> dict[str, str]:
    """Process liveness. Does not check downstream services."""
    return liveness_payload()


@router.get("/health/ready")
def ready(request: Request) -> JSONResponse:
    """Dependency readiness. Failure details never include the database URL."""
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        body = {"status": "not_ready", "checks": {"application": "misconfigured"}}
        return JSONResponse(status_code=503, content=body)
    result = readiness(settings)
    return JSONResponse(status_code=200 if result.ready else 503, content=_ready_payload(result))


@router.get("/metrics")
def metrics(request: Request) -> Response:
    """Prometheus text. Series do not use a product id label."""
    from app.services.telemetry import snapshot

    return Response(content=exposition() + snapshot(request.app.state), media_type=CONTENT_TYPE)
