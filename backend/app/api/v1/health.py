"""System and infrastructure health check endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app import __version__
from app.core.config import Settings, get_settings
from app.db.session import DatabaseHealthStatus, inspect_database_health

router = APIRouter(tags=["health"])


class DatabaseDiagnostic(BaseModel):
    """Database connectivity and vector search capability payload."""

    connected: bool
    pgvector_enabled: bool
    pgvector_version: str | None
    latency_ms: float
    error: str | None = None


class HealthResponse(BaseModel):
    """Top-level API health contract."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    database: DatabaseDiagnostic


async def get_db_health() -> DatabaseHealthStatus:
    """Dependency wrapper enabling deterministic overrides in unit tests."""
    return await inspect_database_health()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verify API and PostgreSQL + pgvector readiness",
)
async def health_check(
    response: Response,
    settings: Settings = Depends(get_settings),  # noqa: B008
    db_status: DatabaseHealthStatus = Depends(get_db_health),  # noqa: B008
) -> HealthResponse:
    """Return `200 OK` when PostgreSQL and `pgvector` are operational, else `503`."""
    is_healthy = db_status.connected and db_status.pgvector_enabled
    if not is_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if is_healthy else "degraded",
        service=settings.app_name,
        version=__version__,
        environment=settings.app_env,
        database=DatabaseDiagnostic(
            connected=db_status.connected,
            pgvector_enabled=db_status.pgvector_enabled,
            pgvector_version=db_status.pgvector_version,
            latency_ms=db_status.latency_ms,
            error=db_status.error,
        ),
    )
